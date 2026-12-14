"""What kind of crime to expect in each village next month, on the department's test register only.

The forecast (ufir.forecast) answers "will this village see a case next month?". This answers the
department's second question, "what crime to expect in which area": if a case happens in the village,
which kind is it likely to be?

Method, kept plain on purpose: the share of each kind of crime among the village's cases in the last
12 months. A village with no case in that time uses all its earlier cases; a village with none at all
uses its mandal's last 12 months.

Checked the honest way, like the forecast: for every case in the last four complete months, the
expectation is worked out only from the months before that case's month, and compared with what was
actually booked. It is compared with the simple rule "expect the most common kind in the whole data
set". The result and each village's expectation are written to data/eval/dept_kinds.json.

Nothing made up is added. With 22 months of data, kinds that change with the season cannot be learned
and are not claimed.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import date
from functools import lru_cache
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from ufir import audit
from ufir.config import Settings, get_settings
from ufir.db.models import Case, District, Mandal, Village
from ufir.forecast import DATASET, TEST_MONTHS, month_index
from ufir.risk import add_months

WINDOW = 12
FILE = "dept_kinds.json"


def _expect(t: int, vk: dict, mk: dict, mandal: str | None, earliest: int = 0) -> tuple[Counter, str]:
    """Kinds expected in month t, from the months before t only."""
    def window(series: dict) -> Counter:
        c: Counter = Counter()
        for m in range(max(earliest, t - WINDOW), t):
            c.update(series.get(m, {}))
        return c

    own = window(vk)
    if own:
        return own, "village_12_months"
    older: Counter = Counter()
    for m, c in vk.items():
        if m < t:
            older.update(c)
    if older:
        return older, "village_earlier"
    if mandal:
        md = window(mk.get(mandal, {}))
        if md:
            return md, "mandal_12_months"
    return Counter(), "none"


def run(session: Session, settings: Settings, actor: str = "system") -> dict:
    rows = session.execute(select(Case.village_id, Case.registered_on, Case.offence_category).where(
        Case.dataset == DATASET, Case.origin == "register", Case.registered_on.is_not(None),
        Case.offence_category.is_not(None))).all()
    if not rows:
        return {"error": "The department data set is not loaded. Run `ufir dept` first."}
    first = min(r[1] for r in rows)
    last = max(r[1] for r in rows)
    start = date(first.year, first.month, 1)
    n = month_index(last, start) + 1
    if add_months(date(last.year, last.month, 1), 1).toordinal() - last.toordinal() > 4:
        n -= 1  # an incomplete last month is not used as an answer
    vm = dict(session.execute(
        select(Village.id, Village.mandal_id).join(Mandal, Mandal.id == Village.mandal_id)
        .join(District, District.id == Mandal.district_id).where(District.dataset == DATASET)).all())
    by_village: dict[str, dict[int, Counter]] = defaultdict(lambda: defaultdict(Counter))
    by_mandal: dict[str, dict[int, Counter]] = defaultdict(lambda: defaultdict(Counter))
    overall: dict[int, Counter] = defaultdict(Counter)
    test_cases = []
    for vid, d, kind in rows:
        m = month_index(d, start)
        if m >= n:
            continue
        overall[m][kind] += 1
        if vid in vm:
            by_village[vid][m][kind] += 1
            by_mandal[vm[vid]][m][kind] += 1
            if m >= n - TEST_MONTHS:
                test_cases.append((vid, m, kind))

    # The test: each case of the last four months against what was expected from the months before it.
    hits = {"model": [0, 0], "simple": [0, 0]}
    sources: Counter = Counter()
    by_kind: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    no_basis = 0
    for vid, m, kind in test_cases:
        exp, source = _expect(m, by_village[vid], by_mandal, vm.get(vid))
        if not exp:
            no_basis += 1
            continue
        sources[source] += 1
        top = [k for k, _ in exp.most_common(2)]
        common = Counter()
        for mm in range(max(0, m - WINDOW), m):
            common.update(overall[mm])
        simple = [k for k, _ in common.most_common(2)]
        hits["model"][0] += top[0] == kind
        hits["model"][1] += kind in top
        hits["simple"][0] += simple[0] == kind
        hits["simple"][1] += kind in simple
        by_kind[kind][0] += 1
        by_kind[kind][1] += top[0] == kind
    tested = len(test_cases) - no_basis

    def rate(h: list[int]) -> dict:
        return {"first_choice_right": round(h[0] / tested, 4) if tested else None,
                "within_two": round(h[1] / tested, 4) if tested else None}

    model, simple = rate(hits["model"]), rate(hits["simple"])
    better = (model["first_choice_right"] or 0) > (simple["first_choice_right"] or 0)

    # The expectation for the month after the register ends, for every village with a basis.
    target = add_months(start, n)
    villages = {}
    for vid in vm:
        exp, source = _expect(n, by_village.get(vid, {}), by_mandal, vm.get(vid))
        if not exp:
            continue
        total = sum(exp.values())
        villages[vid] = {
            "kinds": [{"kind": k, "share": round(c / total, 3), "cases": c} for k, c in exp.most_common(3)],
            "based_on_cases": total,
            "based_on": {"village_12_months": "this village's cases in the last 12 months",
                         "village_earlier": "this village's earlier cases (none in the last 12 months)",
                         "mandal_12_months": "the mandal's cases in the last 12 months (none in this village)"}[source],
        }

    def ym(t: int) -> str:
        return f"{add_months(start, t):%b %Y}"

    test_from, test_to = ym(n - TEST_MONTHS), ym(n - 1)
    report = {
        "question": "If a case happens in this village, what kind of crime is it likely to be?",
        "data": "Department test register only. No sample data, no outside data.",
        "method": ("The share of each kind of crime among the village's cases in the 12 months before. A village "
                   "with no case in that time uses its earlier cases; a village with none uses its mandal."),
        "tested_on": f"{test_from} to {test_to}: {tested} cases, each judged only from the months before it",
        "model_result": model,
        "simple_rule": "Expect the most common kind of crime in the whole data set over the 12 months before.",
        "simple_rule_result": simple,
        "village_history_better_than_simple_rule": better,
        "verdict": (f"The village's own history names the kind of crime correctly as its first choice in "
                    f"{round((model['first_choice_right'] or 0) * 100, 1)}% of cases, against "
                    f"{round((simple['first_choice_right'] or 0) * 100, 1)}% for the simple rule."),
        "judged_from": {"the village's last 12 months": sources["village_12_months"],
                        "the village's earlier cases": sources["village_earlier"],
                        "the mandal": sources["mandal_12_months"]},
        "cases_with_no_basis": no_basis,
        "by_kind": [{"kind": k, "cases": v[0], "first_choice_right": round(v[1] / v[0], 4)}
                    for k, v in sorted(by_kind.items(), key=lambda kv: -kv[1][0]) if v[0] >= 10],
        "expected_month": f"{target:%B %Y}",
        "villages": villages,
        "limits": [
            f"Only {n} months of history: kinds of crime that change with the season cannot be learned.",
            "It shows what has been booked in the village, which also depends on where raids are carried out.",
            "It is a guide for planning, not proof against anyone.",
        ],
    }
    settings.eval_dir.mkdir(parents=True, exist_ok=True)
    (settings.eval_dir / FILE).write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    audit.record(session, actor=actor, action="build_kind_of_crime_expectation",
                 payload={"tested_cases": tested, "first_choice_right": model["first_choice_right"],
                          "simple_rule": simple["first_choice_right"], "month": report["expected_month"]})
    _cached.cache_clear()
    return {k: v for k, v in report.items() if k != "villages"}


@lru_cache(maxsize=2)
def _cached(path: str, mtime: float) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def expected(village_id: str) -> dict | None:
    """The kinds of crime to expect in a village next month, from the last run, or None."""
    p = get_settings().eval_dir / FILE
    if not p.exists():
        return None
    data = _cached(str(p), p.stat().st_mtime)
    v = data["villages"].get(village_id)
    return {**v, "month": data["expected_month"],
            "tested_first_choice_right": data["model_result"]["first_choice_right"]} if v else None
