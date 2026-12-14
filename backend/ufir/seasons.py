"""The season calendar: which month of the year, which kind of crime, which area.

Plain counting of the register the signed-in officer may see. For every row (a kind of crime, a
station or a mandal) the cases are counted by calendar month, one figure for each year, and each
figure is compared with that row's own monthly average in the same year. A month is called
"above usual" only by that comparison; it is called a repeat only when it was above usual in every
year the register covers. With two years of data a repeat has happened twice, no more, and the
screen says so. No model is involved and nothing is forecast here.
"""

from __future__ import annotations

from calendar import monthrange
from collections import Counter, defaultdict
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ufir import datasets, reports
from ufir.auth import dataset_of
from ufir.casefile import category_label
from ufir.db.models import Case, Mandal, Station, User, Village

ROWS = {"nature": "Kind of crime", "station": "Station", "mandal": "Mandal"}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
ABOVE, BELOW = 1.25, 0.75  # a quarter above or below the row's monthly average of that year
MIN_GAP = 3  # and at least this many cases away from it, so small numbers are not called a pattern
MAX_ROWS = 14
MIN_ROW_CASES = 20


def _short(station: str | None) -> str:
    return (station or "").replace("Prohibition & Excise Station, ", "").strip() or reports.NOT_RECORDED


def _whole_months(first: date, last: date) -> list[tuple[int, int]]:
    """Every (year, month) that lies wholly inside first..last."""
    out, y, m = [], first.year, first.month
    while (y, m) <= (last.year, last.month):
        if date(y, m, 1) >= first and date(y, m, monthrange(y, m)[1]) <= last:
            out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _level(n: int, avg: float) -> str:
    if avg > 0 and n >= ABOVE * avg and n - avg >= MIN_GAP:
        return "above"
    if avg > 0 and n <= BELOW * avg and avg - n >= MIN_GAP:
        return "below"
    return "usual"


def _join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _row(key: str, label: str, counts: Counter, covered: list[tuple[int, int]], years: list[int]) -> dict:
    per_year = {y: [m for yy, m in covered if yy == y] for y in years}
    avg = {y: (sum(counts[(y, m)] for m in ms) / len(ms) if ms else 0.0) for y, ms in per_year.items()}
    cells, above_all, below_all = [], [], []
    for m in range(1, 13):
        seen = [y for y in years if m in per_year[y]]
        by_year = {str(y): counts[(y, m)] for y in seen}
        levels = {str(y): _level(counts[(y, m)], avg[y]) for y in seen}
        ratios = [counts[(y, m)] / avg[y] for y in seen if avg[y] > 0]
        index = round(sum(ratios) / len(ratios), 2) if ratios else None
        if len(seen) >= 2 and all(v == "above" for v in levels.values()):
            pattern = "above_every_year"
            above_all.append(m)
        elif len(seen) >= 2 and all(v == "below" for v in levels.values()):
            pattern = "below_every_year"
            below_all.append(m)
        elif len(seen) == 1:
            pattern = "one_year"
        elif not seen:
            pattern = "no_data"
        elif "above" in levels.values() and "below" not in levels.values():
            pattern = "above_some_years"
        elif "below" in levels.values() and "above" not in levels.values():
            pattern = "below_some_years"
        elif "above" in levels.values():
            pattern = "mixed"
        else:
            pattern = "usual"
        cells.append({"month": m, "by_year": by_year, "levels": levels, "index": index, "pattern": pattern})
    total = sum(counts[k] for k in covered)
    every = "both years" if len(years) == 2 else f"all {len(years)} years"
    if len(years) < 2:
        text = "Only one year of data: no month can be compared with the same month of another year."
    elif above_all:
        text = f"Above its usual level in {_join([MONTHS[m - 1] for m in above_all])} in {every}."
    else:
        text = f"No month was above its usual level in {every}."
    return {"key": key, "label": label, "total": total,
            "monthly_average": {str(y): round(avg[y], 1) for y in years},
            "cells": cells, "above_every_year": above_all, "below_every_year": below_all, "text": text}


def calendar(session: Session, user: User, f: reports.Filters, rows: str = "nature") -> dict:
    if rows not in ROWS:
        raise ValueError("rows must be one of: " + ", ".join(ROWS))
    ds = dataset_of(user)
    first = session.scalar(select(func.min(Case.registered_on)).where(Case.dataset == ds, Case.origin == "register"))
    as_of = datasets.today_for(session, ds)
    last = as_of - timedelta(days=1)
    # The calendar always covers the whole register; a date range would break the year-on-year comparison.
    f = reports.Filters(station_id=f.station_id, district_id=f.district_id, nature=f.nature, mandal_id=f.mandal_id)
    cond = [*reports.conditions(user, f), Case.registered_on.is_not(None)]
    cases = session.execute(select(Case.registered_on, Case.offence_category, Case.station_id, Case.village_id)
                            .where(*cond)).all()
    covered = _whole_months(first, last) if first else []
    years = sorted({y for y, _ in covered})
    whole = set(covered)

    stations = {s.id: _short(s.name) for s in session.scalars(select(Station))} if rows == "station" else {}
    village_ids = {c.village_id for c in cases if c.village_id}
    villages = {v.id: v for v in session.scalars(select(Village).where(Village.id.in_(village_ids)))} if village_ids else {}
    mandals = {m.id: m.name_en for m in session.scalars(select(Mandal))} if rows == "mandal" else {}

    def key_of(c) -> tuple[str, str]:
        if rows == "station":
            return c.station_id or "", stations.get(c.station_id, reports.NOT_RECORDED)
        if rows == "mandal":
            v = villages.get(c.village_id)
            return (v.mandal_id, mandals.get(v.mandal_id, v.mandal_id)) if v else ("", "(no village recorded)")
        return c.offence_category or "", category_label(c.offence_category) if c.offence_category else reports.NOT_RECORDED

    all_counts: Counter = Counter()
    by_row: dict[str, Counter] = defaultdict(Counter)
    labels: dict[str, str] = {}
    outside = 0
    for c in cases:
        ym = (c.registered_on.year, c.registered_on.month)
        if ym not in whole:
            outside += 1
            continue
        k, label = key_of(c)
        labels[k] = label
        by_row[k][ym] += 1
        all_counts[ym] += 1

    ranked = sorted(by_row, key=lambda k: -sum(by_row[k].values()))
    shown = [k for k in ranked if sum(by_row[k].values()) >= MIN_ROW_CASES][:MAX_ROWS]
    out_rows = [_row(k, labels[k], by_row[k], covered, years) for k in shown]
    left_out = [k for k in ranked if k not in shown]

    # The coming month, as it was in the earlier years of the register.
    cm = as_of.month
    coming_years = []
    for y in years:
        if (y, cm) not in whole:
            continue
        then = [c for c in cases if (c.registered_on.year, c.registered_on.month) == (y, cm)]
        kinds = Counter(category_label(c.offence_category) if c.offence_category else reports.NOT_RECORDED for c in then)
        st = Counter(c.station_id for c in then if c.station_id)
        vil = Counter(c.village_id for c in then if c.village_id)
        names = {s.id: _short(s.name) for s in session.scalars(select(Station).where(Station.id.in_(list(st))))} if st else {}
        coming_years.append({
            "year": y, "cases": len(then),
            "kinds": [{"label": k, "cases": n} for k, n in kinds.most_common(4)],
            "stations": [{"station_id": k, "name": names.get(k, k), "cases": n} for k, n in st.most_common(3)] if len(st) > 1 else [],
            "villages": [{"village_id": k, "name": villages[k].name_en, "cases": n} for k, n in vil.most_common(5) if k in villages],
        })

    n_years = len(years)
    seen_twice = sorted({m for y, m in covered if sum(1 for yy, mm in covered if mm == m) >= 2})
    caution = None
    if n_years < 2:
        caution = "The register covers one year only, so no month can be compared with the same month of another year."
    elif n_years < 4:
        once = [MONTHS[m - 1] for m in range(1, 13) if m not in seen_twice and any(mm == m for _, mm in covered)]
        caution = (f"The register covers {len(covered)} months, so each calendar month is seen at most {n_years} times"
                   + (f" ({_join(once)} only once)" if once else "")
                   + ". A month that was high in both years is worth watching; it is not yet a proven season.")
    return {
        "rows_by": rows, "rows_label": ROWS[rows],
        "period": {"from": covered and date(*covered[0], 1) or None, "to": last if covered else None,
                   "months": len(covered)},
        "years": years,
        "months": [{"month": m, "label": MONTHS[m - 1][:3], "name": MONTHS[m - 1],
                    "years": [y for y in years if (y, m) in whole]} for m in range(1, 13)],
        "all": _row("", "All cases", all_counts, covered, years) if covered else None,
        "rows": out_rows,
        "left_out": {"rows": len(left_out), "cases": sum(sum(by_row[k].values()) for k in left_out),
                     "reason": f"fewer than {MIN_ROW_CASES} cases, or beyond the {MAX_ROWS} largest"} if left_out else None,
        "outside_whole_months": outside,
        "coming": {"month": cm, "name": MONTHS[cm - 1], "year": as_of.year, "years": coming_years},
        "rule": (f"Each figure is compared with the same row's monthly average in the same year. "
                 f"'Above usual' means at least a quarter above that average and at least {MIN_GAP} cases more; "
                 f"'below usual' the reverse."),
        "caution": caution,
        "answered_by": "rules",
    }
