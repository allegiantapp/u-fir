"""Registering a case in u-FIR, and what follows it.

The officer enters the case once. u-FIR gives it the next crime number of the station, suggests the
sections that earlier similar cases were charged under, and produces the FIR and the documents that
go with it. The entry stays editable until the officer finalises it; after that the FIR is locked
and the lock is written to the audit trail with a fingerprint of the text.

Later steps (arrests, lab report, charge sheet, confiscation, auction) are recorded as events on
the case, so a review meeting can see what is still pending.

Cases entered here are marked origin = "portal" and are never counted as part of the loaded
register, so register counts keep matching the department's own figures.
"""

from __future__ import annotations

import hashlib
from datetime import date, datetime

from pydantic import BaseModel, Field
from sqlalchemy import Integer, cast, delete, func, select
from sqlalchemy import text as sql
from sqlalchemy.orm import Session

from ufir import audit, casefile, dept, forms
from ufir.auth import can, dataset_of, station_scope
from ufir.casefile import EVENT_KINDS  # noqa: F401 - re-exported for the API and reports
from ufir.db.models import (
    Case,
    CaseEvent,
    CaseSection,
    CaseVehicle,
    District,
    Document,
    Draft,
    Mandal,
    PersonMention,
    Seizure,
    Station,
    Suggestion,
    User,
    Vehicle,
    Village,
)
from ufir.legal import ACT_SHORT, Facts, PracticeIndex, lookup, rank
from ufir.nlp.parsers import normalize_phone, normalize_vehicle

UNITS = {"L": "L", "kg": "kg", "No": None}
ACCUSED_STATUSES = ("arrested", "to_be_arrested", "notice_issued")
ACT_NAMES = {**ACT_SHORT, **dept.ACT_NAMES}


class RegisterError(ValueError):
    """Something in the entry the officer has to correct."""


# --- What the officer sends -------------------------------------------------------------------------


class RelativeIn(BaseModel):
    name: str | None = None
    relation: str | None = None
    phone: str | None = None


class AccusedIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    alias: str | None = None
    father: str | None = None
    age: int | None = Field(default=None, ge=1, le=120)
    gender: str | None = None
    occupation: str | None = None
    address: str | None = None
    village: str | None = None
    mandal: str | None = None
    phone: str | None = None
    status: str = "arrested"
    arrested_on: str | None = None
    arrested_time: str | None = None
    arrested_place: str | None = None
    relative: RelativeIn | None = None
    # Further particulars asked for by the department's FIR form (December 2026). All optional.
    dob: str | None = None
    nationality: str | None = None
    religion: str | None = None
    caste: str | None = None
    qualification: str | None = None
    marks: str | None = None
    door_no: str | None = None
    street: str | None = None
    locality: str | None = None
    district: str | None = None
    state: str | None = None
    pin: str | None = None
    email: str | None = None


class SeizureIn(BaseModel):
    item: str = Field(min_length=1, max_length=80)
    quantity: float = Field(gt=0)
    unit: str = "L"
    container: str | None = Field(default=None, max_length=80)  # "two plastic cans"
    sample_ml: float | None = Field(default=None, gt=0)  # sample drawn for the Chemical Examiner


class VehicleIn(BaseModel):
    registration: str
    kind: str | None = None
    colour: str | None = None
    owner: str | None = None
    owner_address: str | None = None
    value: str | None = None


class WitnessIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    address: str | None = None


class OfficerIn(BaseModel):
    name: str | None = None
    rank: str | None = None
    number: str | None = None
    father: str | None = None
    birth: str | None = None
    nationality: str | None = None
    address: str | None = None
    gender: str | None = None
    religion: str | None = None
    occupation: str | None = None
    mobile: str | None = None


class CaseIn(BaseModel):
    station_id: str | None = None
    registered_on: date | None = None
    nature: str = Field(min_length=1, max_length=80)
    place_text: str = Field(default="", max_length=200)
    village_id: str | None = None
    village_text: str | None = None
    mandal_text: str | None = None
    lat: float | None = None
    lon: float | None = None
    beat_no: str | None = None
    occurrence_date: str | None = None
    occurrence_time: str | None = None
    occurrence_to: str | None = None
    info_time: str | None = None
    gd_entry_no: str | None = None
    gd_time: str | None = None
    info_type: str | None = None
    detected_by: str | None = None
    complainant: OfficerIn | None = None
    io: OfficerIn | None = None
    accused: list[AccusedIn] = []
    seizures: list[SeizureIn] = []
    vehicles: list[VehicleIn] = []
    property_value: str | None = None
    value_liquor: str | None = None
    value_vehicles: str | None = None
    delay_reason: str | None = None
    witnesses: list[WitnessIn] = []
    sections_text: str = Field(default="", max_length=600)
    facts: str = Field(default="", max_length=6000)
    court: str | None = None
    lab: str | None = None  # the Chemical Examiner the samples go to
    sample: bool = False
    scan_id: str | None = None  # a scanned paper this entry was filled from (ufir.scan); attached on save
    scan_ids: list[str] = []  # the other papers of the case uploaded with it (ufir.papers); attached on save


class EventIn(BaseModel):
    kind: str
    event_date: date | None = None
    accused_no: int | None = None
    detail: str | None = Field(default=None, max_length=1000)
    amount: float | None = Field(default=None, ge=0)


# --- Choices for the form ---------------------------------------------------------------------------


def allowed_stations(session: Session, user: User) -> list[Station]:
    if not can(user, "register_case"):
        return []
    return list(session.scalars(select(Station).where(station_scope(user, Station.id)).order_by(Station.name)))


def options(session: Session, user: User) -> dict:
    ds = dataset_of(user)
    stations = allowed_stations(session, user)
    dids = {st.district_id for st in stations}
    natures = session.execute(
        select(Case.offence_category, func.count()).where(Case.dataset == ds, Case.offence_category.is_not(None))
        .group_by(Case.offence_category).order_by(func.count().desc())).all()
    items = session.execute(
        select(Seizure.item, func.count()).join(Case, Case.id == Seizure.case_id)
        .where(Case.dataset == ds, Seizure.document_id.is_(None)).group_by(Seizure.item)
        .order_by(func.count().desc()).limit(30)).all()
    detected = session.execute(
        select(Case.detected_by, func.count()).where(Case.dataset == ds, Case.detected_by.is_not(None),
                                                     Case.district_id.in_(dids))
        .group_by(Case.detected_by).order_by(func.count().desc()).limit(40)).all()
    villages = session.execute(
        select(Village.id, Village.name_en, Mandal.name_en, Mandal.district_id)
        .join(Mandal, Mandal.id == Village.mandal_id).where(Mandal.district_id.in_(dids))
        .order_by(Village.name_en)).all()
    return {
        "dataset": ds,
        "stations": [{"id": st.id, "name": st.name, "district_id": st.district_id} for st in stations],
        "natures": [{"id": n, "label": casefile.category_label(n)} for n, _ in natures],
        "items": [{"id": i, "label": casefile.ITEM_LABEL.get(i, i)} for i, _ in items],
        "units": list(UNITS),
        "detected_by": [d for d, _ in detected],
        "villages": [{"id": i, "name": n, "mandal": m, "district_id": d} for i, n, m, d in villages],
        "accused_statuses": [{"id": k, "label": casefile.ACCUSED_STATUS[k]} for k in ACCUSED_STATUSES],
        "event_kinds": [{"id": k, "label": v} for k, v in EVENT_KINDS.items()],
        "today": date.today(),
    }


def next_crime_no(session: Session, station_id: str, year: int) -> int:
    """One more than the highest crime number of the station for the year, register and portal together.

    The station's row is written to first (to itself, so nothing changes). That makes this save hold the
    database's write lock until it is committed, so a second officer saving at the same moment waits for
    it and then reads the number just used. Without it both would read the same highest number and the
    second save would be refused by the unique rule on the crime number."""
    session.execute(sql("UPDATE stations SET id = id WHERE id = :s"), {"s": station_id})
    top = session.scalar(select(func.max(cast(Case.crime_no, Integer))).where(
        Case.station_id == station_id, Case.year == year))
    return int(top or 0) + 1


# --- Section suggestions from earlier practice -------------------------------------------------------


def _section_rows(parsed: dept.Charge) -> list[dict]:
    out = []
    for act, sec, _ in parsed.sections:
        e = lookup(act, sec)
        out.append({"act_id": act, "act": ACT_NAMES.get(act, act), "section": sec, "title": (e or {}).get("title"),
                    "summary": (e or {}).get("summary"), "penalty": (e or {}).get("penalty"),
                    "source_url": (e or {}).get("source_url"), "verified": e is not None})
    return out


def suggest_charges(session: Session, dataset: str, nature: str, station_id: str | None,
                    before: date | None = None, exclude: int | None = None, k: int = 4) -> list[dict]:
    """The sections earlier similar cases were charged under, most likely first.

    'Similar' means the same kind of crime in the same data set. The officer's own station counts
    for more than the rest, because stations differ in habit; where they differ, the suggestion
    says so. Every section named is looked up in the verified catalogue."""
    base = [Case.dataset == dataset, Case.origin == "register", Case.offence_category == nature,
            Case.charge_text.is_not(None)]
    if before:
        base.append(Case.registered_on < before)
    if exclude:
        base.append(Case.id != exclude)
    everywhere = dict(session.execute(select(Case.charge_text, func.count()).where(*base).group_by(Case.charge_text)).all())
    n_all = sum(everywhere.values())
    if not n_all:
        return _suggest_sections(session, dataset, nature, station_id, before, k)
    here = dict(session.execute(select(Case.charge_text, func.count()).where(*base, Case.station_id == station_id)
                                .group_by(Case.charge_text)).all()) if station_id else {}
    n_here = sum(here.values())
    scores = {}
    for ch, n in everywhere.items():
        share_all = n / n_all
        share_here = here.get(ch, 0) / n_here if n_here >= 5 else share_all
        scores[ch] = 0.6 * share_here + 0.4 * share_all
    ranked = sorted(scores, key=lambda c: (-scores[c], c))[:k]
    top_all = max(everywhere, key=lambda c: (everywhere[c], c))
    top_here = max(here, key=lambda c: (here[c], c)) if n_here >= 5 else None
    out = []
    for i, ch in enumerate(ranked, 1):
        parsed = dept.parse_sections(ch)
        why = []
        if n_here:
            why.append(f"used in {here.get(ch, 0)} of {n_here} earlier cases of this kind at this station "
                       f"({here.get(ch, 0) / n_here:.0%})")
        why.append(f"{everywhere[ch]} of {n_all} across all stations ({everywhere[ch] / n_all:.0%})")
        out.append({
            "rank": i, "kind": "charge", "charge": ch, "score": round(scores[ch], 3),
            "sections": _section_rows(parsed), "rules": parsed.rules,
            "station_cases": n_here, "station_share": round(here.get(ch, 0) / n_here, 3) if n_here else None,
            "all_cases": n_all, "all_share": round(everywhere[ch] / n_all, 3),
            "why": "; ".join(why),
        })
    if out and top_here and top_here != top_all:
        out[0]["consistency_note"] = (f"This station usually charges \"{top_here}\", while most stations charge "
                                      f"\"{top_all}\" for this kind of crime.")
    return out


def _suggest_sections(session: Session, dataset: str, nature: str, station_id: str | None,
                      before: date | None, k: int) -> list[dict]:
    """Where the register holds no combined charge text: single sections, from the verified mapping
    and earlier practice (the same ranking the case file uses)."""
    st = session.get(Station, station_id) if station_id else None
    facts = Facts(0, nature, station_id or "", st.district_id if st else "", before)
    out = []
    for r in rank(facts, PracticeIndex(session, dataset), k=k):
        ev = r["evidence"]
        why = []
        if ev["station_share"] is not None:
            why.append(f"charged in {ev['station_share']:.0%} of {ev['station_cases']} earlier cases of this kind at this station")
        if ev["state_share"] is not None:
            why.append(f"{ev['state_share']:.0%} of {ev['state_cases']} across all stations")
        out.append({
            "rank": r["rank"], "kind": "section", "charge": f"{r['section']} of {r['act']}", "score": r["score"],
            "sections": [{"act_id": r["act_id"], "act": r["act"], "section": r["section"], "title": r["title"],
                          "summary": r["summary"], "penalty": r["penalty"], "source_url": r["source_url"],
                          "verified": True}],
            "rules": [], "station_cases": ev["station_cases"], "station_share": ev["station_share"],
            "all_cases": ev["state_cases"], "all_share": ev["state_share"],
            "why": "; ".join(why + r["notes"]) or "Listed for this offence in the verified mapping.",
            **({"consistency_note": r["consistency_note"]} if r.get("consistency_note") else {}),
        })
    return out


def evaluate_charges(session: Session, dataset: str = "dept", test_months: int = 4) -> dict:
    """Backtest on the register itself: for the last months, would the charge the officer actually
    used have been suggested, using only cases registered before it?"""
    last = session.scalar(select(func.max(Case.registered_on)).where(Case.dataset == dataset, Case.origin == "register"))
    if not last:
        return {"error": "data set not loaded"}
    y, m = last.year, last.month - test_months + 1
    while m < 1:
        y, m = y - 1, m + 12
    start = date(y, m, 1)
    cases = list(session.scalars(select(Case).where(
        Case.dataset == dataset, Case.origin == "register", Case.registered_on >= start,
        Case.charge_text.is_not(None), Case.offence_category.is_not(None))))
    top1 = top3 = none = 0
    by_nature: dict[str, list[int]] = {}
    for c in cases:
        got = [s["charge"] for s in suggest_charges(session, dataset, c.offence_category, c.station_id,
                                                    before=c.registered_on, k=3) if s["kind"] == "charge"]
        if not got:
            none += 1
        hit1, hit3 = int(bool(got) and got[0] == c.charge_text), int(c.charge_text in got)
        top1 += hit1
        top3 += hit3
        b = by_nature.setdefault(c.offence_category, [0, 0, 0])
        b[0] += 1
        b[1] += hit1
        b[2] += hit3
    n = len(cases)
    return {
        "question": "Would the sections the officer actually used have been suggested?",
        "method": "Each test case is given suggestions built only from cases registered before it.",
        "test_period": f"{start:%d %b %Y} to {last:%d %b %Y}", "cases_tested": n,
        "first_suggestion_was_the_charge_used": round(top1 / n, 4) if n else None,
        "charge_used_was_in_top_3": round(top3 / n, 4) if n else None,
        "cases_with_no_earlier_similar_case": none,
        "by_kind_of_crime": [{"nature": k, "cases": v[0], "first": round(v[1] / v[0], 3), "top3": round(v[2] / v[0], 3)}
                             for k, v in sorted(by_nature.items(), key=lambda kv: -kv[1][0])],
        "note": "The answer is what officers charged, in one standard spelling. Stations differ in habit, so a "
                "miss is not always an error; it can be a difference worth reviewing.",
    }


# --- Saving an entry ---------------------------------------------------------------------------------


def _station_for(session: Session, user: User, station_id: str | None) -> Station:
    stations = {st.id: st for st in allowed_stations(session, user)}
    sid = station_id or user.station_id or (next(iter(stations)) if len(stations) == 1 else None)
    if sid not in stations:
        raise RegisterError("Choose a station in your jurisdiction")
    return stations[sid]


def _clean(v: str | None) -> str | None:
    v = (v or "").strip()
    return v or None


def _find_village(session: Session, district_id: str, body: CaseIn) -> Village | None:
    if body.village_id:
        v = session.get(Village, body.village_id)
        m = session.get(Mandal, v.mandal_id) if v else None
        if not v or not m or m.district_id != district_id:
            raise RegisterError("That village is not in the station's district")
        return v
    name = dept.norm_key(body.village_text or "")
    if not name:
        return None
    mandal = dept.norm_key(body.mandal_text or "")
    hits = [(v, m) for v, m in session.execute(
        select(Village, Mandal).join(Mandal, Mandal.id == Village.mandal_id).where(Mandal.district_id == district_id))
        if dept.norm_key(v.name_en) == name and (not mandal or dept.norm_key(m.name_en) == mandal)]
    return hits[0][0] if len(hits) == 1 else None  # an unclear match is kept as text, never guessed


def _write_children(session: Session, case: Case, body: CaseIn, district_id: str) -> None:
    for model in (PersonMention, Seizure, CaseSection, CaseVehicle):
        session.execute(delete(model).where(model.case_id == case.id))
    session.execute(sql("DELETE FROM documents_fts WHERE kind = 'case' AND case_id = :c"), {"c": case.id})
    for n, a in enumerate(body.accused, 1):
        if a.status not in ACCUSED_STATUSES:
            raise RegisterError(f"Accused {n}: status must be one of {', '.join(ACCUSED_STATUSES)}")
        extra = {"occupation": _clean(a.occupation), "address": _clean(a.address), "mandal": _clean(a.mandal),
                 **{k: _clean(getattr(a, k)) for k in casefile.ACCUSED_MORE if k != "mandal"},
                 "arrested_on": _clean(a.arrested_on), "arrested_time": _clean(a.arrested_time),
                 "arrested_place": _clean(a.arrested_place),
                 "relative": a.relative.model_dump() if a.relative and any(a.relative.model_dump().values()) else None}
        session.add(PersonMention(
            case_id=case.id, external_ref=f"UFIR:{case.crime_key}#A{n}", role="accused", accused_no=n,
            name_raw=a.name.strip(), alias_raw=_clean(a.alias), father_raw=_clean(a.father), age=a.age,
            gender=_clean(a.gender), village_raw=_clean(a.village), phone_norm=normalize_phone(a.phone or ""),
            source="register", status=a.status, extra={k: v for k, v in extra.items() if v}))
    litres = kgs = nos = 0.0
    seizure_more = []
    for s in body.seizures:
        if s.unit not in UNITS:
            raise RegisterError(f"Unit must be one of {', '.join(UNITS)}")
        std = UNITS[s.unit]
        session.add(Seizure(case_id=case.id, item=s.item.strip(), quantity=s.quantity, unit=s.unit,
                            quantity_std=s.quantity if std else None, std_unit=std,
                            raw=f"{s.item.strip()} : {s.quantity:g} {s.unit}", source="register"))
        litres += s.quantity if std == "L" else 0
        kgs += s.quantity if std == "kg" else 0
        nos += s.quantity if std is None else 0
        seizure_more.append({"container": _clean(s.container), "sample_ml": s.sample_ml})
    regs = []
    vehicle_more = {}
    for v in body.vehicles:
        norm = normalize_vehicle(v.registration)
        if not norm:
            raise RegisterError(f"Vehicle number not understood: {v.registration!r} (write it like AP 39 AB 1234)")
        veh = session.scalar(select(Vehicle).where(Vehicle.reg_norm == norm))
        if not veh:
            veh = Vehicle(reg_norm=norm, kind=_clean(v.kind))
            session.add(veh)
            session.flush()
        session.add(CaseVehicle(case_id=case.id, vehicle_id=veh.id, raw=v.registration.strip()[:60]))
        regs.append(norm)
        vehicle_more[norm] = {k: _clean(getattr(v, k)) for k in ("kind", "colour", "owner", "owner_address", "value")}
    charge = dept.parse_sections(body.sections_text or "")
    for act, sec, written in charge.sections:
        session.add(CaseSection(case_id=case.id, act_id=act, section=sec[:24], raw=written[:200], source="register",
                                valid=lookup(act, sec) is not None))
    village = _find_village(session, district_id, body)
    occ = {"date": _clean(body.occurrence_date), "time": _clean(body.occurrence_time), "info_time": _clean(body.info_time),
           "to": _clean(body.occurrence_to)}
    gd = {"entry_no": _clean(body.gd_entry_no), "time": _clean(body.gd_time)}
    case.offence_category = body.nature.strip()
    case.place_text = _clean(body.place_text)
    case.village_id = village.id if village else None
    case.lat, case.lon = body.lat, body.lon
    case.brief = _clean(body.facts)
    case.sections_text = _clean(body.sections_text)
    case.charge_text = charge.text[:240] or None
    case.detected_by = _clean(body.detected_by)
    case.vehicles_count = len(regs)
    # Work added after the entry - the officer's to-do list and feedback - is not part of it: editing the
    # entry keeps it.
    kept = {k: (case.extra or {}).get(k) for k in ("todo", "feedback") if (case.extra or {}).get(k)}
    case.extra = {
        "form": body.model_dump(mode="json"), "sample": bool(body.sample),
        "litres": round(litres, 3), "kgs": round(kgs, 3), "nos": round(nos, 3),
        "occurrence": {k: v for k, v in occ.items() if v}, "gd": {k: v for k, v in gd.items() if v},
        "info_type": _clean(body.info_type), "beat_no": _clean(body.beat_no),
        "complainant": {k: v for k, v in (body.complainant.model_dump() if body.complainant else {}).items() if v},
        "io": {k: v for k, v in (body.io.model_dump() if body.io else {}).items() if v},
        "property_value": _clean(body.property_value), "court": _clean(body.court),
        "value_liquor": _clean(body.value_liquor), "value_vehicles": _clean(body.value_vehicles),
        "delay_reason": _clean(body.delay_reason), "lab": _clean(body.lab),
        "witnesses": [{"name": w.name.strip(), "address": _clean(w.address)} for w in body.witnesses if w.name.strip()],
        "seizure_more": seizure_more, "vehicle_more": vehicle_more,
        "village_text": _clean(body.village_text) if not village else None,
        "mandal_text": _clean(body.mandal_text) if not village else None,
        "rules": charge.rules or None,
    }
    case.extra.update(kept)
    session.flush()
    session.execute(
        sql("INSERT INTO documents_fts(kind, ref_id, case_id, body) VALUES ('case', :r, :c, :b)"),
        {"r": case.id, "c": case.id, "b": " | ".join(x for x in [
            body.nature, body.place_text, body.village_text or (village.name_en if village else ""),
            body.sections_text, charge.text, body.detected_by or "", body.facts,
            " ".join(a.name for a in body.accused), " ".join(regs)] if x)})


def create(session: Session, user: User, body: CaseIn) -> Case:
    if not can(user, "register_case"):
        raise PermissionError("Your role cannot register a case")
    station = _station_for(session, user, body.station_id)
    on = body.registered_on or date.today()
    if on > date.today():
        raise RegisterError("The date of registration cannot be in the future")
    no = next_crime_no(session, station.id, on.year)
    case = Case(crime_key=f"{station.id}/{no}/{on.year}", crime_no=str(no), year=on.year, station_id=station.id,
                district_id=station.district_id, registered_on=on, status="under_investigation",
                dataset=station.dataset, origin="portal", entry_status="draft", created_by=user.username)
    session.add(case)
    session.flush()
    _write_children(session, case, body, station.district_id)
    scanned = attach_scan(session, case, body.scan_id) if body.scan_id else None
    others = [attach_scan(session, case, sid) for sid in dict.fromkeys(body.scan_ids) if sid != body.scan_id]
    audit.record(session, actor=user.username, action="register_case", entity="case", entity_id=case.id,
                 payload={"crime_key": case.crime_key, "nature": case.offence_category, "sample": bool(body.sample),
                          "from_scan": scanned, "papers_attached": others or None})
    return case


def attach_scan(session: Session, case: Case, scan_id: str) -> str:
    """Keep the scanned paper with the case, exactly as read, beside the officer's checked entry."""
    import re as _re

    from ufir import scan

    meta = scan.info(scan_id)
    if meta is None:
        raise RegisterError("The scanned paper was not found; upload it again")
    text = meta["text"]
    te = len(_re.findall(r"[\u0C00-\u0C7F]", text))
    session.add(Document(external_id=f"SCAN:{case.crime_key}:{scan_id[:16]}", crime_key=case.crime_key,
                         case_id=case.id, station_id=case.station_id, doc_type="scan", doc_date=case.registered_on,
                         language="te" if te > len(text) / 3 else ("mixed" if te else "en"), text=text,
                         sha256=scan_id, extracted_by="ocr"))
    return meta["filename"]


def _editable(case: Case, user: User) -> None:
    if not can(user, "register_case"):
        raise PermissionError("Your role cannot change a case entry")
    if case.origin != "portal":
        raise RegisterError("Cases loaded from the register are not edited here")
    if case.entry_status != "draft":
        raise RegisterError("This FIR has been finalised and can no longer be changed")


def update(session: Session, user: User, case: Case, body: CaseIn) -> Case:
    _editable(case, user)
    station = session.get(Station, case.station_id)
    _write_children(session, case, body, station.district_id)
    # The FIR draft is rebuilt from the entry the next time documents are generated.
    session.execute(delete(Draft).where(Draft.case_id == case.id, Draft.edited_text.is_(None)))
    audit.record(session, actor=user.username, action="edit_case_entry", entity="case", entity_id=case.id,
                 payload={"crime_key": case.crime_key})
    return case


def remove_draft(session: Session, user: User, case: Case) -> None:
    _editable(case, user)
    for model in (PersonMention, Seizure, CaseSection, CaseVehicle, Draft, Suggestion, CaseEvent):
        session.execute(delete(model).where(model.case_id == case.id))
    session.execute(sql("DELETE FROM documents_fts WHERE kind = 'case' AND case_id = :c"), {"c": case.id})
    audit.record(session, actor=user.username, action="delete_case_draft", entity="case", entity_id=case.id,
                 payload={"crime_key": case.crime_key})
    session.delete(case)


def entry_form(case: Case) -> dict | None:
    """The entry as the officer typed it, to fill the form again for editing."""
    return (case.extra or {}).get("form") if case.origin == "portal" else None


def missing_for_final(case: Case, session: Session) -> list[str]:
    out = []
    if not case.offence_category:
        out.append("kind of crime")
    if not (case.place_text or case.village_id or (case.extra or {}).get("village_text")):
        out.append("place of offence")
    if not case.sections_text:
        out.append("section of law")
    elif not case.charge_text:
        out.append("a section of law that names its Act (for example: 7-B r/w 8-B of AP Prohibition Act, 1995)")
    if not case.brief:
        out.append("facts of the case")
    return out


def finalise(session: Session, user: User, case: Case) -> Draft:
    """Lock the entry and the FIR. The FIR text's fingerprint goes into the audit trail."""
    _editable(case, user)
    missing = missing_for_final(case, session)
    if missing:
        raise RegisterError("Before finalising, please enter: " + "; ".join(missing))
    fir = session.scalar(select(Draft).where(Draft.case_id == case.id, Draft.kind == "fir").order_by(Draft.id.desc()))
    if not fir:
        fir = casefile.generate_draft(session, case, "fir", user)
    case.entry_status = "final"
    case.finalised_by = user.username
    case.finalised_at = datetime.utcnow()
    text = fir.edited_text or fir.text
    audit.record(session, actor=user.username, action="finalise_fir", entity="case", entity_id=case.id,
                 payload={"crime_key": case.crime_key, "draft_id": fir.id,
                          "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()})
    return fir


def fir_locked(session: Session, draft: Draft) -> bool:
    case = session.get(Case, draft.case_id)
    return bool(case and draft.kind == "fir" and case.origin == "portal" and case.entry_status == "final")


# --- All the documents of a case, in one go -----------------------------------------------------------


def pack_plan(detail: dict) -> list[tuple[str, int | None, str]]:
    """(kind, accused number, why) for every document this case needs."""
    plan: list[tuple[str, int | None, str]] = [("special_report", None, "every case"), ("fir", None, "every case")]
    for a in detail["accused"]:
        if a.get("status") == "arrested":
            plan.append(("arrest_grounds", a["accused_no"], f"A{a['accused_no']} is arrested"))
            plan.append(("arrest_intimation", a["accused_no"], f"A{a['accused_no']} is arrested"))
            plan.append(("arrest_card", a["accused_no"], f"A{a['accused_no']} is arrested"))
        elif a.get("status") == "notice_issued":
            plan.append(("notice_35_3", a["accused_no"], f"A{a['accused_no']} is to be given notice"))
    if any(a.get("status") == "arrested" for a in detail["accused"]):
        plan.append(("remand_report", None, "an accused is arrested"))
    if any(s.get("std_unit") in ("L", "kg") for s in detail["seizures"]):
        plan.append(("lab_letter", None, "liquor or other material was seized"))
    if detail["vehicles"] or detail["case"].get("vehicles_count"):
        plan.append(("vehicle_confiscation", None, "a vehicle was seized"))
    plan.append(("case_diary", None, "every case"))
    return plan


def generate_pack(session: Session, case: Case, user: User) -> dict:
    """The FIR and every document that goes with it. A draft the officer has already edited is kept
    as it is; an untouched earlier draft of the same document is replaced."""
    detail = casefile.case_detail(session, case, user)
    created, kept = [], []
    for kind, accused_no, why in pack_plan(detail):
        stored = f"{kind}/A{accused_no}" if accused_no and forms.FORM_KINDS.get(kind, ("", False))[1] else kind
        label = casefile.DRAFT_LABELS.get(kind, kind) + (f" - A{accused_no}" if accused_no else "")
        existing = list(session.scalars(select(Draft).where(Draft.case_id == case.id, Draft.kind == stored)))
        locked = kind == "fir" and case.origin == "portal" and case.entry_status == "final"
        if existing and (locked or any(d.edited_text is not None for d in existing)):
            kept.append({"kind": kind, "accused_no": accused_no, "label": label,
                         "reason": "finalised" if locked else "already edited by an officer"})
            continue
        for d in existing:
            session.delete(d)
        session.flush()
        d = casefile.generate_draft(session, case, kind, user, accused_no)
        created.append({**casefile.draft_json(d), "label": label, "why": why})
    audit.record(session, actor=user.username, action="generate_documents", entity="case", entity_id=case.id,
                 payload={"created": [c["label"] for c in created], "kept": [k["label"] for k in kept]})
    return {"created": created, "kept": kept}


# --- After registration --------------------------------------------------------------------------------


class SampleDrawnIn(BaseModel):
    item: str = Field(min_length=1, max_length=80)
    sample_ml: float | None = Field(default=None, gt=0, le=100000)  # None clears the entry


def record_sample_drawn(session: Session, user: User, case: Case, body: SampleDrawnIn) -> dict:
    """The sample an officer says was drawn in a case, for the destruction statement. The department's
    register has no such column, so this is the officer's own entry: kept apart from the register's
    values, with who entered it, and written to the audit trail."""
    if not can(user, "register_case"):
        raise PermissionError("Your role cannot record the sample drawn")
    if not session.scalar(select(func.count()).select_from(Seizure).where(
            Seizure.case_id == case.id, Seizure.item == body.item, Seizure.document_id.is_(None))):
        raise RegisterError("This case has no seizure of that material")
    extra = dict(case.extra or {})
    drawn = dict(extra.get("sample_drawn") or {})
    before = (drawn.get(body.item) or {}).get("ml")
    if body.sample_ml is None:
        drawn.pop(body.item, None)
    else:
        drawn[body.item] = {"ml": body.sample_ml, "by": user.username, "on": date.today().isoformat()}
    extra["sample_drawn"] = drawn
    case.extra = extra
    audit.record(session, actor=user.username, action="record_sample_drawn", entity="case", entity_id=case.id,
                 payload={"crime_key": case.crime_key, "item": body.item, "before_ml": before, "after_ml": body.sample_ml})
    return drawn


def add_event(session: Session, user: User, case: Case, body: EventIn) -> CaseEvent:
    if not can(user, "register_case"):
        raise PermissionError("Your role cannot record follow-up on a case")
    if body.kind not in EVENT_KINDS:
        raise RegisterError("kind must be one of: " + ", ".join(EVENT_KINDS))
    if case.origin == "portal" and case.entry_status != "final":
        raise RegisterError("Finalise the FIR before recording what happened next")
    on = body.event_date or date.today()
    if on > date.today():
        raise RegisterError("The date cannot be in the future")
    if case.registered_on and on < case.registered_on:
        raise RegisterError("The date cannot be before the case was registered")
    mention = None
    if body.kind in ("arrest", "notice_served", "remand", "bail"):
        if not body.accused_no:
            raise RegisterError("Say which accused this is about")
        mention = session.scalar(select(PersonMention).where(
            PersonMention.case_id == case.id, PersonMention.role == "accused",
            PersonMention.source == "register", PersonMention.accused_no == body.accused_no))
        if not mention:
            raise RegisterError(f"No accused A{body.accused_no} on this case")
    if mention is not None and body.kind in ("arrest", "notice_served"):
        extra = dict(mention.extra or {})
        # What the register said is kept, so register counts can still be reproduced.
        extra.setdefault("register_status", mention.status)
        if body.kind == "arrest":
            if mention.status == "arrested":
                raise RegisterError(f"A{body.accused_no} is already shown as arrested")
            mention.status = "arrested"
            extra["arrested_on"] = f"{on:%d-%m-%Y}"
            if body.detail:
                extra["arrested_place"] = body.detail
        elif mention.status != "arrested":
            mention.status = "notice_issued"
        mention.extra = extra
    if body.kind == "charge_sheet":
        case.status = "charge_sheeted"
    elif body.kind == "disposal":
        case.status = "closed"
    e = CaseEvent(case_id=case.id, event_date=on, kind=body.kind, accused_no=body.accused_no,
                  detail=(body.detail or "").strip() or None, amount=body.amount, created_by=user.username)
    session.add(e)
    session.flush()
    audit.record(session, actor=user.username, action=f"case_event_{body.kind}", entity="case", entity_id=case.id,
                 payload={"event_id": e.id, "date": str(on), "accused_no": body.accused_no, "amount": body.amount})
    return e


# --- A made-up entry, to show the form quickly ---------------------------------------------------------


def sample_entry(session: Session, user: User) -> dict:
    """A filled form with made-up values. It is marked as sample and stays marked on every document."""
    stations = allowed_stations(session, user)
    if not stations:
        raise PermissionError("Your role cannot register a case")
    st = next((s for s in stations if s.id == user.station_id), stations[0])
    ds = st.dataset
    nature = session.scalar(select(Case.offence_category).where(Case.dataset == ds, Case.station_id == st.id)
                            .group_by(Case.offence_category).order_by(func.count().desc()))
    village = session.execute(
        select(Village, Mandal).join(Mandal, Mandal.id == Village.mandal_id)
        .join(Case, Case.village_id == Village.id).where(Case.station_id == st.id)
        .group_by(Village.id).order_by(func.count().desc())).first()
    item = session.scalar(select(Seizure.item).join(Case, Case.id == Seizure.case_id).where(
        Case.dataset == ds, Case.offence_category == nature, Seizure.document_id.is_(None))
        .group_by(Seizure.item).order_by(func.count().desc()))
    charges = suggest_charges(session, ds, nature, st.id, k=1) if nature else []
    today = date.today()
    place = forms._station_place(st.name)
    home = f"{village[0].name_en} (V), {village[1].name_en} (M)" if village else None
    district = session.get(District, st.district_id)
    return CaseIn(
        station_id=st.id, registered_on=today, nature=nature or "", sample=True,
        place_text="Sample locality, near the canal bund", village_id=village[0].id if village else None,
        beat_no="2", occurrence_date=f"{today:%d-%m-%Y}", occurrence_time="06:30 hrs", info_time="08:00 hrs",
        gd_entry_no="12", gd_time="08:10 hrs", info_type="Written", detected_by=f"SHO, {place.upper()}",
        complainant=OfficerIn(name="Sample Officer One", rank="Prohibition & Excise Sub-Inspector",
                              nationality="Indian", address=st.name),
        io=OfficerIn(name="Sample Officer Two", rank="Prohibition & Excise Inspector", number="0000"),
        accused=[
            AccusedIn(name="Sample Accused One", father="Sample Father One", age=34, gender="Male", occupation="Coolie",
                      address=home, village=village[0].name_en if village else None,
                      mandal=village[1].name_en if village else None, district=district.name_en if district else None,
                      state="Andhra Pradesh", nationality="Indian", status="arrested",
                      arrested_on=f"{today:%d-%m-%Y}", arrested_time="07:00", arrested_place="at the place of offence",
                      relative=RelativeIn(name="Sample Relative", relation="brother", phone="9000000000")),
            AccusedIn(name="Sample Accused Two", father="Sample Father Two", age=41, gender="Male", address=home,
                      village=village[0].name_en if village else None,
                      mandal=village[1].name_en if village else None, district=district.name_en if district else None,
                      state="Andhra Pradesh", nationality="Indian", status="to_be_arrested"),
        ],
        seizures=[SeizureIn(item=item or "Liquor", quantity=10, unit="L", container="two plastic cans", sample_ml=180)],
        vehicles=[VehicleIn(registration="AP 05 ZZ 0000", kind="motorcycle", colour="black",
                            owner="Sample Owner", owner_address=home, value="Rs. 30,000")],
        property_value="Rs. 32,000", value_liquor="Rs. 2,000", value_vehicles="Rs. 30,000",
        witnesses=[WitnessIn(name="Sample Witness One", address=home), WitnessIn(name="Sample Witness Two", address=home)],
        lab=f"Regional Prohibition & Excise Laboratory, {district.name_en if district else ''}".strip(", "),
        sections_text=charges[0]["charge"] if charges else "",
        facts=(f"[Sample entry - made-up facts] On {today:%d-%m-%Y} at 06:30 hrs, on reliable information, the complainant "
               f"along with staff raided the place of offence and found the accused in possession of 10 litres of "
               f"{casefile.ITEM_LABEL.get(item or '', item or 'liquor')} in two plastic cans, carried on a black "
               f"motorcycle, without any licence or permit. A1 was apprehended at the spot; A2 escaped. The property "
               f"and the vehicle were seized under a mediators' report."),
        court=f"Judicial Magistrate of First Class, {district.name_en if district else ''}".strip(", "),
    ).model_dump(mode="json")
