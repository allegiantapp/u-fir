"""Extraction accuracy against the synthetic answer key, per field and per language."""

from __future__ import annotations

from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from ufir.db.models import CaseSection, CaseVehicle, Document, PersonMention, Seizure, Vehicle
from ufir.evals.common import PRF, load_key
from ufir.nlp.names import name_similarity


def evaluate(session: Session) -> dict:
    truth_docs = {d["external_id"]: d for d in load_key("documents.json")}
    docs = {d.id: d for d in session.scalars(select(Document).where(Document.extracted_by.is_not(None)))}
    if not docs:
        return {"note": "no extracted documents"}
    by_doc: dict[int, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for m in session.scalars(select(PersonMention).where(PersonMention.document_id.in_(docs))):
        if m.role == "accused":
            by_doc[m.document_id]["persons"].append(m)
    for s in session.scalars(select(Seizure).where(Seizure.document_id.in_(docs))):
        by_doc[s.document_id]["seizures"].append(s)
    for cv, reg in session.execute(
        select(CaseVehicle, Vehicle.reg_norm).join(Vehicle).where(CaseVehicle.document_id.in_(docs))
    ):
        by_doc[cv.document_id]["vehicles"].append(reg)
    for cs in session.scalars(select(CaseSection).where(CaseSection.document_id.in_(docs))):
        if cs.act_id not in ("BNSS2023", "CRPC1973"):  # procedural citations in charge-sheet headers
            by_doc[cs.document_id]["sections"].append((cs.act_id, cs.section))

    metrics: dict[str, dict[str, PRF]] = defaultdict(lambda: defaultdict(PRF))
    field_ok: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for did, doc in docs.items():
        t = truth_docs.get(doc.external_id)
        if not t:
            continue
        for lang in ("all", t["language"]):
            m = metrics[lang]
            # Persons: greedy match by name similarity.
            got = list(by_doc[did]["persons"])
            used: set[int] = set()
            for tp in t["persons"]:
                best, best_i = 0.0, -1
                for i, g in enumerate(got):
                    if i in used:
                        continue
                    sim = name_similarity(tp["name"], g.name_raw)
                    if sim > best:
                        best, best_i = sim, i
                if best >= 0.75:
                    used.add(best_i)
                    m["persons"].tp += 1
                    g = got[best_i]
                    f = field_ok[lang]
                    if tp["father"]:
                        f["father"][1] += 1
                        f["father"][0] += int(bool(g.father_raw) and name_similarity(tp["father"], g.father_raw) >= 0.75)
                    if tp["age"] is not None:
                        f["age"][1] += 1
                        f["age"][0] += int(g.age == tp["age"])
                    if t["doc_type"] != "case_diary":
                        f["residence"][1] += 1
                        f["residence"][0] += int(g.village_id == tp["village_id"])
                else:
                    m["persons"].fn += 1
            m["persons"].fp += len(got) - len(used)
            # Seizures: same item and standardised quantity within 2%.
            got_s = [(s.item, s.quantity_std or s.quantity) for s in by_doc[did]["seizures"]]
            for ts in t["seizures"]:
                q = ts["std_quantity"] or ts["quantity"]
                hit = next((g for g in got_s if g[0] == ts["item"] and abs((g[1] or 0) - q) <= 0.02 * q + 0.01), None)
                if hit:
                    got_s.remove(hit)
                    m["seizures"].tp += 1
                else:
                    m["seizures"].fn += 1
            m["seizures"].fp += len(got_s)
            m["vehicles"].add_sets(set(by_doc[did]["vehicles"]), set(t["vehicles"]))
            m["sections"].add_sets(set(by_doc[did]["sections"]), {tuple(s) for s in t["sections"]})

    out: dict = {}
    for lang, fields in metrics.items():
        out[lang] = {k: v.as_dict() for k, v in fields.items()}
        out[lang]["field_accuracy"] = {k: round(a / n, 3) if n else None for k, (a, n) in field_ok[lang].items()}
    out["engine"] = sorted({d.extracted_by for d in docs.values()})
    return out
