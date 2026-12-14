"""The two data sets held side by side, and never mixed.

- ``dept``: the department's own test register (TESTDATA.xlsx). Counts taken from it must match the
  department's figures, so nothing made up is ever added to those rows.
- ``sample``: the made-up world built by ``ufir synth``. It shows the features the department's test
  data cannot (names are masked there), and is labelled as sample data on every screen and draft.

Every officer account belongs to one data set, and ``auth.case_scope`` filters on it.
"""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ufir.db.models import Case

SAMPLE_END = date(2026, 7, 1)  # end of the made-up data

DATASETS: dict[str, dict] = {
    "dept": {
        "label": "Department test data",
        "short": "Test data",
        "note": "The department's own test register. Names of accused are masked by the department.",
    },
    "sample": {
        "label": "Sample data",
        "short": "Sample",
        "note": "Made-up cases and people, used to show features the test data cannot. Not real.",
    },
}

_until: dict[str, date] = {}


def reset_cache() -> None:
    _until.clear()


def today_for(session: Session, dataset: str | None) -> date:
    """The 'as of' date of a data set: the day after its last register entry.

    Windows such as 'last 90 days' are measured from here, so they stay meaningful for data that
    ends in the past. Cases entered through the portal do not move it.
    """
    ds = dataset or "sample"
    if ds == "sample":
        return SAMPLE_END
    if ds not in _until:
        last = session.scalar(select(func.max(Case.registered_on)).where(Case.dataset == ds, Case.origin == "register"))
        _until[ds] = (last + timedelta(days=1)) if last else date.today()
    return _until[ds]


def describe(dataset: str | None) -> dict:
    ds = dataset or "sample"
    return {"id": ds, **DATASETS.get(ds, DATASETS["sample"])}
