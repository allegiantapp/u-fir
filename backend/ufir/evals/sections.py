"""Section-suggestion backtest: for held-out cases, would the officer's charged sections have
been in our suggestions, using only earlier cases as practice evidence?"""

from __future__ import annotations

import random

from sqlalchemy import select
from sqlalchemy.orm import Session

from ufir.db.models import Case
from ufir.legal import PracticeIndex, facts_for, rank
from ufir.risk import TEST_START


def evaluate(session: Session, n: int = 500) -> dict:
    index = PracticeIndex(session)
    cases = [c for c in session.scalars(select(Case).where(Case.registered_on >= TEST_START,
                                                           Case.dataset == "sample"))
             if c.id in index.case_secs]
    random.Random(7).shuffle(cases)
    cases = cases[:n]
    top1 = top3_all = 0
    covered = total = 0
    for c in cases:
        truth = index.case_secs[c.id]
        ranked = rank(facts_for(session, c), index, k=5)
        got = [(r["act_id"], r["section"]) for r in ranked]
        if got and got[0] in truth:
            top1 += 1
        if truth <= set(got[:3]):
            top3_all += 1
        covered += len(truth & set(got[:3]))
        total += len(truth)
    m = len(cases)
    return {
        "cases": m,
        "top1_in_charged_sections": round(top1 / m, 4) if m else None,
        "all_charged_sections_in_top3": round(top3_all / m, 4) if m else None,
        "section_recall_at3": round(covered / total, 4) if total else None,
        "note": "Ground truth is what officers actually charged; stations differ in habit "
                "(Prohibition Act vs Excise Act for arrack).",
    }
