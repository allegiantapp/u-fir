"""Entity-resolution accuracy: are mentions grouped into the right real people?"""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ufir.db.models import Document, PersonMention
from ufir.evals.common import load_key
from ufir.nlp.names import name_similarity


def _truth_for_mentions(session: Session) -> dict[int, tuple[str, int]]:
    """mention id -> (true person id, resolved person id)."""
    key: dict[str, str] = load_key("mentions.json")
    docs_truth = {d["external_id"]: d for d in load_key("documents.json")}
    ext = {d.id: d.external_id for d in session.scalars(select(Document))}
    out = {}
    for m in session.scalars(select(PersonMention).where(PersonMention.role == "accused")):
        if m.person_id is None:
            continue
        tp = key.get(m.external_ref or "")
        if tp is None and m.document_id:  # narrative documents: match by name within the document
            t = docs_truth.get(ext.get(m.document_id, ""))
            if t:
                best = max(t["persons"], key=lambda p: name_similarity(p["name"], m.name_raw), default=None)
                if best and name_similarity(best["name"], m.name_raw) >= 0.75:
                    tp = best["person_id"]
        if tp:
            out[m.id] = (tp, m.person_id)
    return out


def evaluate(session: Session) -> dict:
    pairs = _truth_for_mentions(session)
    by_true: dict[str, list[int]] = defaultdict(list)
    by_pred: dict[int, list[int]] = defaultdict(list)
    for mid, (t, p) in pairs.items():
        by_true[t].append(mid)
        by_pred[p].append(mid)

    # Pairwise precision / recall (counted per cluster to avoid materialising all pairs).
    def n2(k: int) -> int:
        return k * (k - 1) // 2

    tp_pairs = sum(n2(c) for p in by_pred.values() for c in Counter(pairs[m][0] for m in p).values())
    pred_pairs = sum(n2(len(v)) for v in by_pred.values())
    true_pairs = sum(n2(len(v)) for v in by_true.values())
    precision = tp_pairs / pred_pairs if pred_pairs else 1.0
    recall = tp_pairs / true_pairs if true_pairs else 1.0

    # B-cubed: per mention, how pure is its cluster and how complete.
    bp = br = 0.0
    for mid, (t, p) in pairs.items():
        same_pred = by_pred[p]
        same_true = by_true[t]
        correct = sum(1 for m in same_pred if pairs[m][0] == t)
        bp += correct / len(same_pred)
        br += correct / len(same_true)
    n = len(pairs)

    # Repeat-offender detection: people with 2+ cases.
    cases_true: dict[str, set] = defaultdict(set)
    cases_pred: dict[int, set] = defaultdict(set)
    mention_case = {m.id: m.case_id for m in session.scalars(select(PersonMention))}
    for mid, (t, p) in pairs.items():
        cases_true[t].add(mention_case[mid])
        cases_pred[p].add(mention_case[mid])
    true_rep = {t for t, cs in cases_true.items() if len(cs) >= 2}
    pred_rep = {p for p, cs in cases_pred.items() if len(cs) >= 2}
    # A predicted repeat offender is correct if its majority true identity really has 2+ cases.
    majority = {p: Counter(pairs[m][0] for m in ms).most_common(1)[0][0] for p, ms in by_pred.items()}
    rep_tp = sum(1 for p in pred_rep if majority[p] in true_rep)
    # A true repeat offender is found if some predicted person links at least 2 of their cases.
    found = set()
    for p, ms in by_pred.items():
        cnt = defaultdict(set)
        for m in ms:
            cnt[pairs[m][0]].add(mention_case[m])
        for t, cs in cnt.items():
            if len(cs) >= 2:
                found.add(t)
    return {
        "mentions_evaluated": n,
        "true_people": len(by_true),
        "predicted_people": len(by_pred),
        "pairwise": {"precision": round(precision, 4), "recall": round(recall, 4),
                     "f1": round(2 * precision * recall / (precision + recall), 4) if precision + recall else 0},
        "bcubed": {"precision": round(bp / n, 4), "recall": round(br / n, 4)},
        "repeat_offenders": {
            "true": len(true_rep), "flagged": len(pred_rep),
            "precision": round(rep_tp / len(pred_rep), 4) if pred_rep else 0,
            "recall": round(len(found & true_rep) / len(true_rep), 4) if true_rep else 0,
        },
    }
