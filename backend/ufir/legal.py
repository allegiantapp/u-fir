"""Legal-section suggestions: the verified catalogue, earlier practice, and explicit rules.

Every suggestion cites the verified section text (sections.json, from India Code and the AP
Gazette) and shows its evidence: how often similar earlier cases at this station and across all
stations charged it, and which rule applied. Earlier practice is always taken from the same data
set as the case (department test data and sample data are never mixed). The officer accepts or rejects each one, and the decision is
recorded in the audit trail. With a language model enabled, the model only re-ranks and explains
the same verified candidates; it cannot introduce a section that is not in the catalogue.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from functools import lru_cache

from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ufir import audit
from ufir.config import get_settings
from ufir.db.models import Case, CaseSection, Person, PersonMention, Seizure, Suggestion
from ufir.llm import get_provider
from ufir.nlp.parsers import base_section

CATEGORY_REF = {
    "illicit_distillation": "illicit_distillation",
    "id_liquor_transport": "id_liquor_possession_transport",
    "fermented_wash": "fermented_wash_possession",
    "ndpl_transport": "ndpl_transport_other_states",
    "belt_shop": "belt_shops",
    "ganja": "ganja_cultivation_possession_transport",
}
ENHANCED = {"APEA1968": "44", "APPA1995": "25-A", "NDPS1985": "31"}
CONSPIRACY = {"APEA1968": "50-B", "APPA1995": "8-C", "NDPS1985": "29"}
ACT_SHORT = {"APEA1968": "AP Excise Act, 1968", "APPA1995": "AP Prohibition Act, 1995",
             "NDPS1985": "NDPS Act, 1985", "BNSS2023": "BNSS, 2023", "CRPC1973": "CrPC, 1973"}


@lru_cache(maxsize=1)
def catalogue() -> dict:
    data = json.loads((get_settings().reference_dir / "sections.json").read_text(encoding="utf-8"))
    by_key = {(s["act_id"], s["section"]): s for s in data["sections"]}
    cats = {oc["category_id"]: oc for oc in data["offence_categories"]}
    return {"by_key": by_key, "cats": cats, "ganja": data.get("ganja_quantity_thresholds") or {},
            "acts": {a["act_id"]: a for a in data["acts"]}}


def lookup(act_id: str, section: str) -> dict | None:
    """Exact entry, else the closest verified parent ('34(a)' -> '34', '8(c)' -> '8')."""
    by_key = catalogue()["by_key"]
    if (act_id, section) in by_key:
        return by_key[(act_id, section)]
    s = section
    while "(" in s:
        s = s[: s.rfind("(")]
        if (act_id, s) in by_key:
            return by_key[(act_id, s)]
    return by_key.get((act_id, base_section(section)))


def candidate_sections(category: str) -> list[tuple[str, str]]:
    oc = catalogue()["cats"].get(CATEGORY_REF.get(category, ""))
    if not oc:
        return []
    out = []
    for s in oc["sections"]:
        entry = catalogue()["by_key"].get((s["act_id"], s["section"]))
        if entry and entry["kind"] in ("offence", "penalty"):
            out.append((s["act_id"], s["section"]))
    if category == "ganja":
        out.append(("NDPS1985", "8(c)"))  # clause (c) of s.8, the verified prohibition section
    return out


@dataclass
class Facts:
    case_id: int
    category: str | None
    station_id: str
    district_id: str
    on: date | None
    seizures: list[tuple[str, float | None]] = field(default_factory=list)
    accused: int = 0
    prior_cases_max: int = 0
    in_network: bool = False
    vehicles: int = 0


class PracticeIndex:
    """Sections charged in earlier cases, for 'what did similar cases use' evidence."""

    def __init__(self, session: Session, dataset: str = "sample"):
        self.dataset = dataset
        rows = session.execute(
            select(Case.id, Case.registered_on, Case.station_id, Case.offence_category,
                   CaseSection.act_id, CaseSection.section)
            .join(CaseSection, CaseSection.case_id == Case.id)
            .where(Case.dataset == dataset, Case.origin == "register", CaseSection.document_id.is_(None),
                   CaseSection.source == "register", CaseSection.act_id.not_in(["BNSS2023", "CRPC1973"]))
        ).all()
        cases: dict[int, dict] = {}
        for cid, d, st, cat, act, sec in rows:
            c = cases.setdefault(cid, {"date": d, "station": st, "category": cat, "secs": set()})
            c["secs"].add((act, sec))
        self.by_cat: dict[str, list[dict]] = defaultdict(list)
        for cid, c in cases.items():
            c["id"] = cid
            self.by_cat[c["category"]].append(c)
        self.case_secs = {cid: c["secs"] for cid, c in cases.items()}

    def shares(self, category: str, station: str, before: date | None, exclude: int | None = None):
        state, local = Counter(), Counter()
        n_state = n_local = 0
        for c in self.by_cat.get(category, []):
            if c["id"] == exclude or (before and c["date"] and c["date"] >= before):
                continue
            n_state += 1
            state.update(c["secs"])
            if c["station"] == station:
                n_local += 1
                local.update(c["secs"])
        return state, n_state, local, n_local

    def practice_candidates(self, category: str, before: date | None, exclude: int | None = None,
                            min_share: float = 0.02) -> list[tuple[str, str]]:
        """For kinds of crime the fixed mapping does not cover: sections charged in at least 2% of
        earlier similar cases, kept only if they are in the verified catalogue."""
        state, n_state, _, _ = self.shares(category, "", before, exclude)
        if not n_state:
            return []
        return [c for c, n in state.most_common() if n / n_state >= min_share and lookup(*c)]


def facts_for(session: Session, case: Case) -> Facts:
    f = Facts(case.id, case.offence_category, case.station_id, case.district_id, case.registered_on)
    f.seizures = [(s.item, s.quantity_std) for s in session.scalars(
        select(Seizure).where(Seizure.case_id == case.id, Seizure.document_id.is_(None)))]
    people = list(session.scalars(select(Person).join(PersonMention, PersonMention.person_id == Person.id).where(
        PersonMention.case_id == case.id, PersonMention.role == "accused").distinct()))
    f.accused = len(people) or len(set(session.scalars(select(PersonMention.accused_no).where(
        PersonMention.case_id == case.id, PersonMention.role == "accused", PersonMention.source == "register"))))
    if people and case.registered_on:
        for p in people:
            n_before = session.scalar(
                select(Case.id).join(PersonMention, PersonMention.case_id == Case.id)
                .where(PersonMention.person_id == p.id, Case.registered_on < case.registered_on).limit(1))
            if n_before:
                f.prior_cases_max = max(f.prior_cases_max, p.case_count - 1)
        f.in_network = any(p.network_id for p in people)
    return f


def rank(f: Facts, index: PracticeIndex, k: int = 5) -> list[dict]:
    if not f.category:
        return []
    cands = candidate_sections(f.category) or index.practice_candidates(f.category, f.on, f.case_id)
    state, n_state, local, n_local = index.shares(f.category, f.station_id, f.on, exclude=f.case_id)
    scores: dict[tuple[str, str], float] = {}
    notes: dict[tuple[str, str], list[str]] = defaultdict(list)
    for c in cands:
        s_share = state[c] / n_state if n_state else 0.0
        l_share = local[c] / n_local if n_local else s_share
        scores[c] = 0.6 * l_share + 0.4 * s_share
    # Rule: NDPS cannabis tier is fixed by quantity (S.O. 1055(E): ganja small < 1 kg, commercial > 20 kg).
    if f.category == "ganja":
        kg = max((q or 0) for it, q in f.seizures if it == "ganja") if f.seizures else None
        th = catalogue()["ganja"]
        small, comm = float(th.get("small_kg") or 1), float(th.get("commercial_kg") or 20)
        if kg:
            tier = "A" if kg < small else ("C" if kg > comm else "B")
            for t in "ABC":
                key = ("NDPS1985", f"20(b)(ii)({t})")
                if key in scores:
                    if t == tier:
                        scores[key] = max(scores[key], 0.95)
                        notes[key].append(f"{kg:g} kg of ganja is a "
                                          f"{ {'A': 'small', 'B': 'intermediate', 'C': 'commercial'}[tier]} quantity")
                    else:
                        scores[key] = 0.0
    # Rule: several accused or a known network suggests the conspiracy section.
    acts_in_play = {a for a, _ in sorted(scores, key=lambda c: -scores[c])[:2]}
    if f.in_network or f.accused >= 3:
        for act in acts_in_play:
            key = (act, CONSPIRACY.get(act, ""))
            if key in scores:
                scores[key] = max(scores[key], 0.35)
                notes[key].append("accused belong to a detected network" if f.in_network
                                  else f"{f.accused} accused acting together")
    # Flag: enhanced punishment needs a previous conviction, which records here do not show.
    if f.prior_cases_max:
        for act in acts_in_play:
            key = (act, ENHANCED.get(act, ""))
            if key in scores:
                scores[key] = max(scores[key], 0.2)
                notes[key].append(f"an accused has {f.prior_cases_max} earlier case(s); applies only if "
                                  f"there is a previous conviction - verify")
    ranked = sorted((c for c in scores if scores[c] > 0), key=lambda c: -scores[c])[:k]
    out = []
    # Consistency: does this station's habit differ from the statewide majority?
    top_state = max(cands, key=lambda c: state[c]) if n_state else None
    top_local = max(cands, key=lambda c: local[c]) if n_local else None
    for i, c in enumerate(ranked, 1):
        e = lookup(*c) or {}
        out.append({
            "rank": i, "act_id": c[0], "act": ACT_SHORT.get(c[0], c[0]), "section": c[1],
            "title": e.get("title"), "summary": e.get("summary"), "penalty": e.get("penalty"),
            "source_url": e.get("source_url"), "score": round(scores[c], 3),
            "evidence": {"station_share": round(local[c] / n_local, 3) if n_local else None,
                         "station_cases": n_local, "state_share": round(state[c] / n_state, 3) if n_state else None,
                         "state_cases": n_state},
            "notes": notes.get(c, []),
        })
    if out and top_state and top_local and top_state != top_local:
        out[0]["consistency_note"] = (
            f"This station usually charges {ACT_SHORT[top_local[0]]} s.{top_local[1]}, while most stations "
            f"charge {ACT_SHORT[top_state[0]]} s.{top_state[1]} for this offence.")
    return out


class LRanked(BaseModel):
    act_id: str
    section: str
    rationale: str


class LRanking(BaseModel):
    ranking: list[LRanked]


LLM_SYSTEM = (
    "You assist Andhra Pradesh Prohibition & Excise officers in choosing legal sections. You may only "
    "rank and explain the candidate sections provided, each of which is verified against the official "
    "text. Never add a section that is not in the list. Explain each choice in one or two plain "
    "sentences grounded in the case facts and the section summary. The officer makes the final decision."
)


def explain_with_llm(f: Facts, ranked: list[dict]) -> list[dict]:
    provider = get_provider()
    if provider.is_offline or not ranked:
        return ranked
    facts = {"offence": f.category, "seizures": f.seizures, "accused": f.accused,
             "prior_cases_of_an_accused": f.prior_cases_max, "network": f.in_network}
    cands = [{k: r[k] for k in ("act_id", "section", "title", "summary", "evidence", "notes")} for r in ranked]
    try:
        res = provider.structured(tier="reasoning", system=LLM_SYSTEM, schema=LRanking,
                                  prompt=f"Case facts:\n{json.dumps(facts)}\n\nCandidates:\n{json.dumps(cands)}")
    except Exception:  # noqa: BLE001 - any failure of the model (limit, network, timeout) keeps
        return ranked     # the deterministic rules+practice ranking, which is what the evaluation measures
    if not res:
        return ranked
    allowed = {(r["act_id"], r["section"]): r for r in ranked}
    out = []
    for i, r in enumerate(res.ranking, 1):
        base = allowed.get((r.act_id, r.section))
        if base:  # drop anything the model invented
            out.append({**base, "rank": i, "rationale": r.rationale})
    return out or ranked


def suggest(session: Session, case: Case, actor: str, index: PracticeIndex | None = None) -> list[Suggestion]:
    index = index or PracticeIndex(session, case.dataset or "sample")
    f = facts_for(session, case)
    ranked = explain_with_llm(f, rank(f, index))
    provider = get_provider()
    by = provider.model_for("reasoning") if not provider.is_offline else "rules+practice"
    session.execute(delete(Suggestion).where(Suggestion.case_id == case.id, Suggestion.status == "pending"))
    rows = []
    for r in ranked:
        if not r.get("rationale"):
            ev = r["evidence"]
            parts = []
            if ev["station_share"] is not None:
                parts.append(f"charged in {ev['station_share'] * 100:.0f}% of {ev['station_cases']} similar "
                             f"earlier cases at this station")
            if ev["state_share"] is not None:
                parts.append(f"{ev['state_share'] * 100:.0f}% of {ev['state_cases']} across all stations")
            r["rationale"] = "; ".join(parts + r["notes"]) or "Listed for this offence in the verified mapping."
        rows.append(Suggestion(case_id=case.id, kind="section", act_id=r["act_id"], section=r["section"],
                               rank=r["rank"], score=r["score"], rationale=r["rationale"],
                               evidence={k: r.get(k) for k in ("title", "summary", "penalty", "source_url",
                                                                 "evidence", "notes", "consistency_note", "act")},
                               generated_by=by))
    session.add_all(rows)
    session.flush()
    audit.record(session, actor=actor, action="suggest_sections", entity="case", entity_id=case.id, model=by,
                 payload=[{"act": r.act_id, "section": r.section, "rank": r.rank} for r in rows])
    return rows


def decide(session: Session, suggestion: Suggestion, decision: str, actor: str) -> None:
    suggestion.status = "accepted" if decision == "accept" else "rejected"
    suggestion.decided_by = actor
    suggestion.decided_at = datetime.utcnow()
    if suggestion.status == "accepted":
        exists = session.scalar(select(CaseSection.id).where(
            CaseSection.case_id == suggestion.case_id, CaseSection.act_id == suggestion.act_id,
            CaseSection.section == suggestion.section, CaseSection.source == "officer"))
        if not exists:
            session.add(CaseSection(case_id=suggestion.case_id, act_id=suggestion.act_id,
                                    section=suggestion.section, source="officer", raw="accepted suggestion"))
    audit.record(session, actor=actor, action=f"section_{suggestion.status}", entity="suggestion",
                 entity_id=suggestion.id, model=suggestion.generated_by,
                 payload={"case_id": suggestion.case_id, "act": suggestion.act_id, "section": suggestion.section,
                          "rank": suggestion.rank})
