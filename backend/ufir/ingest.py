"""Load the department's handover into the database.

Originals are stored unchanged. The semi-structured case register is parsed with the rule
parsers; narrative documents are stored as-is and processed later by `ufir extract`.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
from datetime import datetime

from sqlalchemy import text as sql
from sqlalchemy.orm import Session

from ufir.config import Settings
from ufir.db import init_db, session_scope
from ufir.db.models import (
    Case,
    CaseSection,
    CaseVehicle,
    DecoyCheck,
    District,
    Document,
    Mandal,
    Outlet,
    PersonMention,
    Seizure,
    Station,
    User,
    Vehicle,
    Village,
)
from ufir.extract import rules
from ufir.geo import Gazetteer
from ufir.nlp import parsers as P

CATEGORY_RULES = [
    ("illicit_distillation", r"distill"),
    ("fermented_wash", r"wash"),
    ("ndpl_transport", r"non-duty|ndpl|non duty"),
    ("belt_shop", r"belt|unlicensed sale"),
    ("ganja", r"ganja|cannabis"),
    ("id_liquor_transport", r"id liquor|arrack|i\.d\."),
]
STATUS = {"UI": "under_investigation", "CS filed": "charge_sheeted", "Closed": "closed"}


def classify_offence(text: str) -> str | None:
    t = text.lower()
    for cat, pat in CATEGORY_RULES:
        if re.search(pat, t):
            return cat
    return None


def load_gazetteer(session: Session, settings: Settings) -> Gazetteer:
    gz = json.loads((settings.reference_dir / "gazetteer.json").read_text(encoding="utf-8"))
    villages, mandal_names = [], {}
    for d in gz["districts"]:
        session.add(District(id=d["district_id"], name_en=d["name_en"], name_te=d.get("name_te"),
                             lat=d.get("lat"), lon=d.get("lon")))
        for m in d["mandals"]:
            mandal_names[m["mandal_id"]] = m["name_en"]
            session.add(Mandal(id=m["mandal_id"], district_id=d["district_id"], name_en=m["name_en"],
                               name_te=m.get("name_te"), lat=m.get("lat"), lon=m.get("lon"),
                               border_state=m.get("border_state")))
            for v in m.get("villages", []):
                session.add(Village(id=v["village_id"], mandal_id=m["mandal_id"], name_en=v["name_en"],
                                    name_te=v.get("name_te"), lat=v.get("lat"), lon=v.get("lon"),
                                    alt_names=v.get("alt_names")))
                villages.append({**v, "mandal_id": m["mandal_id"], "district_id": d["district_id"]})
    session.flush()
    return Gazetteer(villages, mandal_names)


def build_gazetteer(session: Session) -> Gazetteer:
    """Rebuild the matcher from the database (used by later pipeline steps)."""
    from sqlalchemy import select

    mandals = {m.id: m for m in session.scalars(select(Mandal))}
    villages = [
        {"village_id": v.id, "mandal_id": v.mandal_id, "district_id": mandals[v.mandal_id].district_id,
         "name_en": v.name_en, "name_te": v.name_te, "alt_names": v.alt_names, "lat": v.lat, "lon": v.lon}
        for v in session.scalars(select(Village))
    ]
    return Gazetteer(villages, {m.id: m.name_en for m in mandals.values()})


def create_users(session: Session, stations: list[dict]) -> None:
    session.add(User(username="commissioner", full_name="Commissioner's Office (State)", role="state_admin"))
    for d in sorted({s["district_id"] for s in stations}):
        session.add(User(username=f"dpeo_{d.lower()}", full_name=f"District P&E Officer, {d}",
                         role="district_officer", district_id=d))
    for s in stations:
        short = s["station_id"].lower().replace("-ps", "")
        place = s["name"].split(",")[-1].strip()
        session.add(User(username=f"sho_{short}", full_name=f"SHO, {place}", role="station_officer",
                         station_id=s["station_id"], district_id=s["district_id"]))
        session.add(User(username=f"pc_{short}", full_name=f"Constable, {place}", role="constable",
                         station_id=s["station_id"], district_id=s["district_id"]))


def get_vehicle(session: Session, cache: dict[str, Vehicle], reg: str) -> Vehicle:
    v = cache.get(reg)
    if v is None:
        v = Vehicle(reg_norm=reg)
        session.add(v)
        session.flush()
        cache[reg] = v
    return v


def mention_from(x: rules.XPerson, case: Case, gz: Gazetteer, source: str, ref: str,
                 document_id: int | None = None) -> PersonMention:
    vid, _ = gz.match(x.village or "", case.district_id) if x.village else (None, 0.0)
    return PersonMention(
        case_id=case.id, document_id=document_id, external_ref=ref, role=x.role, accused_no=x.accused_no,
        name_raw=x.name[:200], alias_raw=x.alias, father_raw=x.father, age=x.age,
        village_raw=x.village, village_id=vid, phone_norm=x.phone,
        span_start=x.span[0] if x.span else None, span_end=x.span[1] if x.span else None,
        confidence=x.confidence, source=source,
    )


def ingest_register(session: Session, settings: Settings, gz: Gazetteer, stations: dict[str, dict]) -> int:
    vcache: dict[str, Vehicle] = {}
    n = 0
    with open(settings.export_dir / "register.jsonl", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            st = stations[r["station_id"]]
            no, year = r["crime_no"].split("/")
            key = f"{r['station_id']}/{int(no)}/{int(year)}"
            vid, _ = gz.match(r["place_of_occurrence"], st["district_id"])
            vref = gz.refs.get(vid) if vid else None
            case = Case(
                crime_key=key, crime_no=no, year=int(year), station_id=r["station_id"],
                district_id=st["district_id"], registered_on=P.parse_date(r["date_of_registration"]),
                offence_category=classify_offence(r["offence"]), place_text=r["place_of_occurrence"],
                village_id=vid, lat=vref.lat if vref else None, lon=vref.lon if vref else None,
                status=STATUS.get(r["status"], r["status"]), brief=r["offence"],
            )
            session.add(case)
            session.flush()
            for x in rules.parse_accused_field(r["accused"]):
                session.add(mention_from(x, case, gz, "register", f"REG:{key}#A{x.accused_no}"))
            for s in P.find_sections(r["sections"]):
                session.add(CaseSection(case_id=case.id, act_id=s.act_id, section=s.section, raw=s.raw,
                                        source="register"))
            for s in rules.extract_seizures(r["property_seized"]):
                session.add(Seizure(case_id=case.id, item=s.item, quantity=s.quantity, unit=s.unit,
                                    quantity_std=s.quantity_std, std_unit=s.std_unit, raw=s.raw,
                                    source="register"))
            for norm, _, _, raw in P.find_vehicles(r["property_seized"]):
                v = get_vehicle(session, vcache, norm)
                session.add(CaseVehicle(case_id=case.id, vehicle_id=v.id, raw=raw))
            session.execute(
                sql("INSERT INTO documents_fts(kind, ref_id, case_id, body) VALUES ('case', :r, :c, :b)"),
                {"r": case.id, "c": case.id,
                 "b": " | ".join([r["offence"], r["place_of_occurrence"], r["accused"], r["property_seized"],
                                  r["sections"]])},
            )
            n += 1
    return n


def ingest_documents(session: Session, settings: Settings) -> int:
    from sqlalchemy import select

    cases = {c.crime_key: c for c in session.scalars(select(Case))}
    n = 0
    docs_dir = settings.export_dir / "documents"
    with open(docs_dir / "index.jsonl", encoding="utf-8") as f:
        for line in f:
            meta = json.loads(line)
            text = (docs_dir / meta["file"]).read_text(encoding="utf-8")
            no, year = meta["crime_ref"].split("/")
            key = f"{meta['station_id']}/{int(no)}/{int(year)}"
            case = cases.get(key)
            lang = "te" if text.count("క") + sum(1 for c in text if "ఀ" <= c <= "౿") > len(text) * 0.3 \
                else ("mixed" if any("ఀ" <= c <= "౿" for c in text) else "en")
            doc = Document(
                external_id=meta["external_id"], crime_key=key, case_id=case.id if case else None,
                station_id=meta["station_id"], doc_type=meta["doc_type"],
                doc_date=datetime.fromisoformat(meta["doc_date"]).date(), language=lang, text=text,
                sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
            )
            session.add(doc)
            session.flush()
            if case:
                case.has_documents = True
            session.execute(
                sql("INSERT INTO documents_fts(kind, ref_id, case_id, body) VALUES ('doc', :r, :c, :b)"),
                {"r": doc.id, "c": doc.case_id, "b": text},
            )
            n += 1
    return n


def ingest_outlets(session: Session, settings: Settings, gz: Gazetteer, stations: dict[str, dict]) -> tuple[int, int]:
    n_o = n_d = 0
    with open(settings.export_dir / "outlets.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            st = stations[r["station_id"]]
            vid, _ = gz.match(r["village"], st["district_id"])
            session.add(Outlet(id=r["licence_no"], name=r["name"], kind=r["kind"], station_id=r["station_id"],
                               village_id=vid, lat=float(r["lat"]), lon=float(r["lon"])))
            n_o += 1
    session.flush()
    outlet_station = {o: s for o, s in session.execute(sql("SELECT id, station_id FROM outlets"))}
    with open(settings.export_dir / "decoy_checks.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            session.add(DecoyCheck(external_ref=r["check_ref"], outlet_id=r["licence_no"],
                                   check_date=P.parse_date(r["check_date"]), result=r["result"],
                                   violation_type=r["violation"] or None,
                                   station_id=outlet_station[r["licence_no"]]))
            n_d += 1
    return n_o, n_d


def run(settings: Settings) -> dict:
    init_db(drop=True)
    stations_list = json.loads((settings.export_dir / "stations.json").read_text(encoding="utf-8"))
    stations = {s["station_id"]: s for s in stations_list}
    with session_scope() as s:
        gz = load_gazetteer(s, settings)
        for st in stations_list:
            s.add(Station(id=st["station_id"], name=st["name"], district_id=st["district_id"],
                          mandal_id=st["mandal_id"], lat=st["lat"], lon=st["lon"]))
        create_users(s, stations_list)
        s.flush()
        n_cases = ingest_register(s, settings, gz, stations)
        n_docs = ingest_documents(s, settings)
        n_o, n_d = ingest_outlets(s, settings, gz, stations)
        from ufir import audit

        audit.record(s, actor="system", action="ingest", payload={
            "cases": n_cases, "documents": n_docs, "outlets": n_o, "decoy_checks": n_d})
    return {"cases": n_cases, "documents": n_docs, "outlets": n_o, "decoy_checks": n_d}
