"""Turn stored documents into structured, source-linked records.

engine="rules": free and offline. engine="llm": the active language-model provider (paid Claude calls
are blocked by the spending guard unless the owner approved the run).
"""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ufir import audit
from ufir.config import get_settings
from ufir.db.models import (
    Case,
    CaseSection,
    CaseVehicle,
    Document,
    PersonMention,
    ReviewItem,
    Seizure,
)
from ufir.extract import llm as L
from ufir.extract import rules
from ufir.geo import Gazetteer
from ufir.ingest import build_gazetteer, get_vehicle, mention_from
from ufir.llm import BatchItem, get_provider
from ufir.llm.cost import estimate

REVIEW_THRESHOLD = 0.6
PLAUSIBLE_STD = {"id_liquor": 1000, "fermented_wash": 20000, "ndpl": 2000, "imfl": 2000, "ganja": 1000}


def load_catalogue() -> set[tuple[str, str]]:
    """(act_id, base section number) pairs verified in sections.json."""
    p: Path = get_settings().reference_dir / "sections.json"
    if not p.exists():
        return set()
    data = json.loads(p.read_text(encoding="utf-8"))
    from ufir.nlp.parsers import base_section

    return {(s["act_id"], base_section(str(s["section"]))) for s in data.get("sections", [])}


def clear_document_rows(session: Session, doc_ids: list[int]) -> None:
    for model in (PersonMention, Seizure, CaseSection, CaseVehicle):
        session.execute(delete(model).where(model.document_id.in_(doc_ids)))
    session.execute(delete(ReviewItem).where(ReviewItem.kind == "extraction", ReviewItem.ref_a.in_(doc_ids)))


def store(session: Session, doc: Document, case: Case, ex: rules.Extraction, gz: Gazetteer,
          catalogue: set[tuple[str, str]], vcache: dict) -> dict:
    from ufir.nlp.parsers import base_section

    stats = {"persons": 0, "seizures": 0, "vehicles": 0, "sections": 0, "review": 0}
    for i, x in enumerate(ex.persons):
        ref = f"DOC:{doc.external_id}#A{x.accused_no}" if x.accused_no else f"DOC:{doc.external_id}#P{i}"
        m = mention_from(x, case, gz, ex.extractor, ref, document_id=doc.id)
        session.add(m)
        stats["persons"] += 1
        # A bare "A2 <name>" in a diary is fine: the accused number ties it to the case's accused list.
        if x.role == "accused" and x.confidence < REVIEW_THRESHOLD and x.accused_no is None:
            session.flush()
            session.add(ReviewItem(kind="extraction", station_id=case.station_id, district_id=case.district_id,
                                   ref_a=doc.id, ref_b=m.id, score=x.confidence,
                                   reason="Person details incomplete (father, age or residence missing)",
                                   payload={"name": x.name, "quote": doc.text[x.span[0]:x.span[1]] if x.span else None}))
            stats["review"] += 1
    for s in ex.seizures:
        plausible = s.quantity_std is None or s.quantity_std <= PLAUSIBLE_STD.get(s.item, 10**6)
        session.add(Seizure(case_id=case.id, document_id=doc.id, item=s.item, quantity=s.quantity, unit=s.unit,
                            quantity_std=s.quantity_std, std_unit=s.std_unit, raw=s.raw,
                            span_start=s.span[0], span_end=s.span[1],
                            confidence=s.confidence if plausible else 0.3, source=ex.extractor))
        stats["seizures"] += 1
        if not plausible:
            session.add(ReviewItem(kind="extraction", station_id=case.station_id, district_id=case.district_id,
                                   ref_a=doc.id, score=0.3, reason=f"Implausible quantity for {s.item}",
                                   payload={"raw": s.raw}))
            stats["review"] += 1
    for v in ex.vehicles:
        veh = get_vehicle(session, vcache, v.reg_norm)
        session.add(CaseVehicle(case_id=case.id, vehicle_id=veh.id, document_id=doc.id, raw=v.raw,
                                span_start=v.span[0], span_end=v.span[1], confidence=v.confidence))
        stats["vehicles"] += 1
    for s in ex.sections:
        valid = not catalogue or (s.act_id, base_section(s.section)) in catalogue
        session.add(CaseSection(case_id=case.id, document_id=doc.id, act_id=s.act_id, section=s.section,
                                raw=s.raw, source=ex.extractor, span_start=s.span[0], span_end=s.span[1],
                                valid=valid))
        stats["sections"] += 1
        if not valid:
            session.add(ReviewItem(kind="extraction", station_id=case.station_id, district_id=case.district_id,
                                   ref_a=doc.id, score=0.4,
                                   reason=f"Section {s.section} of {s.act_id} not found in the verified catalogue",
                                   payload={"raw": s.raw}))
            stats["review"] += 1
    doc.extracted_by = ex.extractor
    return stats


def estimate_llm(session: Session, doc_ids: list[int] | None = None) -> str:
    q = select(Document.text)
    if doc_ids:
        q = q.where(Document.id.in_(doc_ids))
    texts = [L.SYSTEM + L.prompt_for(t) for t in session.scalars(q)]
    model = get_settings().model_bulk
    return estimate(model, texts, output_tokens_per_call=1400, batch=True).describe()


def run(session: Session, engine: str = "rules", doc_ids: list[int] | None = None, actor: str = "system") -> dict:
    # Scans attached by an officer are never turned into people records; the officer's entry is the record.
    q = select(Document).where(Document.doc_type != "scan")
    if doc_ids:
        q = q.where(Document.id.in_(doc_ids))
    docs = [d for d in session.scalars(q) if d.case_id is not None]
    cases = {c.id: c for c in session.scalars(select(Case).where(Case.id.in_({d.case_id for d in docs})))}
    gz = build_gazetteer(session)
    catalogue = load_catalogue()

    extractions: dict[int, rules.Extraction] = {}
    model = None
    if engine == "llm":
        provider = get_provider()
        model = provider.model_for("bulk")
        results = provider.structured_batch(
            tier="bulk",
            items=[BatchItem(str(d.id), L.SYSTEM, L.prompt_for(d.text)) for d in docs],
            schema=L.LDocument,
        )
        for d in docs:
            r = results.get(str(d.id))
            extractions[d.id] = L.to_extraction(d.text, r) if r else rules.extract(d.text)
    else:
        for d in docs:
            extractions[d.id] = rules.extract(d.text)

    clear_document_rows(session, [d.id for d in docs])
    session.flush()
    from ufir.db.models import Vehicle

    vcache: dict = {v.reg_norm: v for v in session.scalars(select(Vehicle))}
    totals = {"documents": 0, "persons": 0, "seizures": 0, "vehicles": 0, "sections": 0, "review": 0}
    for d in docs:
        st = store(session, d, cases[d.case_id], extractions[d.id], gz, catalogue, vcache)
        totals["documents"] += 1
        for k, v in st.items():
            totals[k] += v
    audit.record(session, actor=actor, action="extract", entity="documents", model=model,
                 payload={"engine": engine, **totals})
    return totals
