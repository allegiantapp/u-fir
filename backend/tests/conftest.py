"""Tests run against a throwaway data directory and database, never the real one."""

import os
import shutil
import tempfile
from datetime import date
from pathlib import Path

import pytest

_TMP = Path(tempfile.mkdtemp(prefix="ufir-test-"))
REPO = Path(__file__).resolve().parents[2]
shutil.copytree(REPO / "data" / "reference", _TMP / "reference")
os.environ["UFIR_DATA_DIR"] = str(_TMP)
os.environ["UFIR_DB_PATH"] = str(_TMP / "test.db")
os.environ["UFIR_LLM_PROVIDER"] = "offline"
os.environ["UFIR_PAID_API_APPROVED"] = "false"


@pytest.fixture(scope="session")
def world():
    """Two stations in two districts, a person booked three times under different spellings,
    and an unrelated namesake."""
    from ufir.db import init_db, session_scope
    from ufir.db.models import Case, District, Mandal, PersonMention, Station, User, Village

    init_db(drop=True)
    with session_scope() as s:
        s.add_all([
            District(id="SKL", name_en="Srikakulam"), District(id="NTR", name_en="NTR"),
            Mandal(id="SKL-07", district_id="SKL", name_en="Palasa"),
            Mandal(id="NTR-05", district_id="NTR", name_en="Nandigama"),
            Village(id="SKL-07-01", mandal_id="SKL-07", name_en="Garudabhadra", lat=18.76, lon=84.46),
            Village(id="NTR-05-01", mandal_id="NTR-05", name_en="Ambarupeta", lat=16.7, lon=80.3),
            Station(id="SKL-PS01", name="Prohibition & Excise Station, Palasa", district_id="SKL"),
            Station(id="NTR-PS01", name="Prohibition & Excise Station, Nandigama", district_id="NTR"),
            User(username="pc_skl01", full_name="Constable, Palasa", role="constable", station_id="SKL-PS01", district_id="SKL"),
            User(username="sho_skl01", full_name="SHO, Palasa", role="station_officer", station_id="SKL-PS01", district_id="SKL"),
            User(username="commissioner", full_name="Commissioner", role="state_admin"),
        ])
        s.flush()
        spellings = [("Kolla Venkata Ramana", 35, date(2023, 1, 5)), ("K. V. Ramana", 36, date(2024, 2, 9)),
                     ("Venkataramana Kolla", 37, date(2025, 3, 1))]
        for i, (name, age, d) in enumerate(spellings, 1):
            c = Case(crime_key=f"SKL-PS01/{i}/{d.year}", crime_no=str(i), year=d.year, station_id="SKL-PS01",
                     district_id="SKL", registered_on=d, offence_category="id_liquor_transport", village_id="SKL-07-01")
            s.add(c)
            s.flush()
            s.add(PersonMention(case_id=c.id, role="accused", accused_no=1, name_raw=name, father_raw="Appa Rao",
                                age=age, village_id="SKL-07-01", source="register", external_ref=f"REG:{c.crime_key}#A1"))
        # Same name, different father and age, other district: must stay a different person.
        c = Case(crime_key="NTR-PS01/1/2024", crime_no="1", year=2024, station_id="NTR-PS01", district_id="NTR",
                 registered_on=date(2024, 6, 1), offence_category="ganja", village_id="NTR-05-01")
        s.add(c)
        s.flush()
        s.add(PersonMention(case_id=c.id, role="accused", accused_no=1, name_raw="Kolla Venkata Ramana",
                            father_raw="Suresh", age=62, village_id="NTR-05-01", source="register",
                            external_ref="REG:NTR#A1"))
    return True
