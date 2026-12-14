"""Counts for review meetings, the list of accused still to be arrested, and the village profile.

Everything here is plain counting of the records the signed-in officer may see, in their own data
set. No model is involved, so the figures can be checked against the department's own register:
cases by station, district, kind of crime, Act, section, month or village, for any period.

Cases entered through u-FIR are kept apart from the loaded register (they are counted only when the
officer asks for them, and only once finalised), so register counts always match the source.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ufir import datasets
from ufir.auth import can, case_scope, dataset_of, station_scope
from ufir.db.models import (
    Case,
    CaseEvent,
    CaseSection,
    CaseVehicle,
    District,
    Mandal,
    PersonMention,
    RiskScore,
    Seizure,
    Station,
    User,
    Village,
)
from ufir.legal import ACT_SHORT, lookup

GROUPS = {
    "station": "Station", "district": "District", "nature": "Kind of crime", "act": "Act", "section": "Section",
    "charge": "Sections as charged together", "month": "Month", "year": "Year", "detected_by": "Detected by",
    "mandal": "Mandal", "village": "Village",
}
MEASURES = ("cases", "accused", "arrested", "to_be_arrested", "arrested_later", "litres", "kgs", "vehicles")
ACT_NAMES = {**ACT_SHORT, "APILPA1978": "AP Intoxicating Liquors (Prohibition of Advertisements) Act, 1978"}
NOT_RECORDED = "(not recorded)"
PROCEDURE_ACTS = ("BNSS2023", "CRPC1973")


@dataclass
class Filters:
    station_id: str | None = None
    district_id: str | None = None
    nature: str | None = None
    act_id: str | None = None
    section: str | None = None
    charge: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    detected_by: str | None = None
    village_id: str | None = None
    mandal_id: str | None = None
    include_entered: bool = False


def conditions(user: User, f: Filters) -> list:
    cond = [case_scope(user)]
    cond.append(or_(Case.origin == "register", Case.entry_status == "final") if f.include_entered
                else Case.origin == "register")
    if f.station_id:
        cond.append(Case.station_id == f.station_id)
    if f.district_id:
        cond.append(Case.district_id == f.district_id)
    if f.nature:
        cond.append(Case.offence_category == f.nature)
    if f.charge:
        cond.append(Case.charge_text == f.charge)
    if f.date_from:
        cond.append(Case.registered_on >= f.date_from)
    if f.date_to:
        cond.append(Case.registered_on <= f.date_to)
    if f.detected_by:
        cond.append(Case.detected_by == f.detected_by)
    if f.village_id:
        cond.append(Case.village_id == f.village_id)
    if f.mandal_id:
        cond.append(Case.village_id.in_(select(Village.id).where(Village.mandal_id == f.mandal_id)))
    if f.act_id or f.section:
        sub = select(CaseSection.case_id).where(CaseSection.document_id.is_(None))
        if f.act_id:
            sub = sub.where(CaseSection.act_id == f.act_id)
        if f.section:
            sub = sub.where(CaseSection.section == f.section)
        cond.append(Case.id.in_(sub))
    return cond


def _register_status(m_status: str | None, extra: dict | None) -> str | None:
    """The status as it stood in the register, before any update made through u-FIR."""
    return (extra or {}).get("register_status") or m_status


def _measures(session: Session, cond: list) -> dict[int, dict]:
    """Per case: accused counts, litres, kg and vehicles."""
    ids = select(Case.id).where(*cond)
    out: dict[int, dict] = defaultdict(lambda: dict.fromkeys(MEASURES, 0))
    for cid, status, extra in session.execute(
            select(PersonMention.case_id, PersonMention.status, PersonMention.extra).where(
                PersonMention.role == "accused", PersonMention.source == "register", PersonMention.case_id.in_(ids))):
        m = out[cid]
        m["accused"] += 1
        reg = _register_status(status, extra)
        if reg in ("arrested", "to_be_arrested"):
            m[reg] += 1
        if reg == "to_be_arrested" and status == "arrested":
            m["arrested_later"] += 1
    for cid, unit, qty in session.execute(
            select(Seizure.case_id, Seizure.std_unit, func.sum(Seizure.quantity_std)).where(
                Seizure.document_id.is_(None), Seizure.case_id.in_(ids)).group_by(Seizure.case_id, Seizure.std_unit)):
        if unit == "L":
            out[cid]["litres"] += qty or 0
        elif unit == "kg":
            out[cid]["kgs"] += qty or 0
    for cid, n in session.execute(
            select(CaseVehicle.case_id, func.count(func.distinct(CaseVehicle.vehicle_id))).where(
                CaseVehicle.document_id.is_(None), CaseVehicle.case_id.in_(ids)).group_by(CaseVehicle.case_id)):
        out[cid]["vehicles"] = n
    return out


def _sections(session: Session, cond: list) -> dict[int, list[tuple[str, str]]]:
    out: dict[int, list[tuple[str, str]]] = defaultdict(list)
    for cid, act, sec in session.execute(
            select(CaseSection.case_id, CaseSection.act_id, CaseSection.section).where(
                CaseSection.document_id.is_(None), CaseSection.act_id.not_in(PROCEDURE_ACTS),
                CaseSection.case_id.in_(select(Case.id).where(*cond)))):
        if (act, sec) not in out[cid]:
            out[cid].append((act, sec))
    return out


def charge_of(charge_text: str | None, secs: list[tuple[str, str]]) -> str:
    """The charge in one standard spelling; built from the sections when the register has none."""
    if charge_text:
        return charge_text
    if not secs:
        return NOT_RECORDED
    by_act: dict[str, list[str]] = defaultdict(list)
    for act, sec in sorted(secs):
        by_act[act].append(sec)
    return " & ".join(f"{', '.join(v)} of {ACT_NAMES.get(a, a)}" for a, v in by_act.items())


def summary(session: Session, user: User, f: Filters, group_by: str = "station") -> dict:
    if group_by not in GROUPS:
        raise ValueError("group_by must be one of: " + ", ".join(GROUPS))
    from ufir.casefile import category_label

    cond = conditions(user, f)
    cases = session.execute(select(
        Case.id, Case.station_id, Case.district_id, Case.offence_category, Case.registered_on, Case.charge_text,
        Case.detected_by, Case.village_id, Case.vehicles_count, Case.extra, Case.dataset).where(*cond)).all()
    per_case = _measures(session, cond)
    secs = _sections(session, cond) if group_by in ("act", "section", "charge") else {}
    stations = dict(session.execute(select(Station.id, Station.name)).all())
    districts = dict(session.execute(select(District.id, District.name_en)).all())
    villages = {v.id: v for v in session.scalars(select(Village).where(
        Village.id.in_({c.village_id for c in cases if c.village_id})))} if group_by in ("village", "mandal") else {}
    mandals = dict(session.execute(select(Mandal.id, Mandal.name_en)).all()) if villages else {}

    def keys(c) -> list[tuple[str, str]]:
        if group_by == "station":
            return [(c.station_id, stations.get(c.station_id, c.station_id))]
        if group_by == "district":
            return [(c.district_id, districts.get(c.district_id, c.district_id))]
        if group_by == "nature":
            return [(c.offence_category or "", category_label(c.offence_category))]
        if group_by == "month":
            k = f"{c.registered_on:%Y-%m}" if c.registered_on else NOT_RECORDED
            return [(k, f"{c.registered_on:%b %Y}" if c.registered_on else NOT_RECORDED)]
        if group_by == "year":
            k = str(c.registered_on.year) if c.registered_on else NOT_RECORDED
            return [(k, k)]
        if group_by == "detected_by":
            return [(c.detected_by or "", c.detected_by or NOT_RECORDED)]
        if group_by == "village":
            v = villages.get(c.village_id)
            return [(c.village_id or "", f"{v.name_en}, {mandals.get(v.mandal_id, '')}" if v else NOT_RECORDED)]
        if group_by == "mandal":
            v = villages.get(c.village_id)
            return [(v.mandal_id, mandals.get(v.mandal_id, v.mandal_id))] if v else [("", NOT_RECORDED)]
        if group_by == "charge":
            ch = charge_of(c.charge_text, secs.get(c.id, []))
            return [(ch, ch)]
        mine = secs.get(c.id, [])
        if group_by == "act":
            return [(a, ACT_NAMES.get(a, a)) for a in dict.fromkeys(a for a, _ in mine)] or [("", NOT_RECORDED)]
        return [(f"{a}|{s}", f"{s} of {ACT_NAMES.get(a, a)}") for a, s in mine] or [("", NOT_RECORDED)]

    groups: dict[str, dict] = {}
    totals = dict.fromkeys(MEASURES, 0)
    for c in cases:
        m = dict(per_case.get(c.id) or dict.fromkeys(MEASURES, 0))
        m["cases"] = 1
        extra = c.extra or {}
        if "litres" in extra:  # the department's own volume columns, so totals match its sheet
            m["litres"], m["kgs"] = extra.get("litres") or 0, extra.get("kgs") or 0
        if c.dataset == "dept":
            m["vehicles"] = c.vehicles_count or 0
        for k in MEASURES:
            totals[k] += m[k]
        for key, label in keys(c):
            g = groups.setdefault(key, {"key": key, "label": label, **dict.fromkeys(MEASURES, 0)})
            for k in MEASURES:
                g[k] += m[k]
    rows = list(groups.values())
    if group_by in ("month", "year"):
        rows.sort(key=lambda r: r["key"])
    else:
        rows.sort(key=lambda r: (-r["cases"], r["label"]))
    for r in [*rows, totals]:
        r["litres"], r["kgs"] = round(r["litres"], 3), round(r["kgs"], 3)
    scope = case_scope(user)
    entered = dict(session.execute(select(Case.entry_status, func.count()).where(scope, Case.origin == "portal")
                                   .group_by(Case.entry_status)).all())
    note = None
    if group_by in ("act", "section"):
        note = f"A case charged under more than one {GROUPS[group_by].lower()} is counted under each, so the rows " \
               f"can add up to more than the total."
    return {"group_by": group_by, "group_label": GROUPS[group_by], "rows": rows, "totals": totals, "note": note,
            "entered_in_ufir": {"final": entered.get("final", 0), "draft": entered.get("draft", 0)},
            "include_entered": f.include_entered, "dataset": datasets.describe(dataset_of(user))}


def options(session: Session, user: User) -> dict:
    """Values to choose from in the report filters, limited to what the officer may see."""
    scope = [case_scope(user)]
    ids = select(Case.id).where(*scope)
    natures = session.execute(select(Case.offence_category, func.count()).where(*scope)
                              .group_by(Case.offence_category).order_by(func.count().desc())).all()
    from ufir.casefile import category_label

    secs = session.execute(select(CaseSection.act_id, CaseSection.section, func.count(func.distinct(CaseSection.case_id)))
                           .where(CaseSection.document_id.is_(None), CaseSection.act_id.not_in(PROCEDURE_ACTS),
                                  CaseSection.case_id.in_(ids))
                           .group_by(CaseSection.act_id, CaseSection.section)
                           .order_by(func.count(func.distinct(CaseSection.case_id)).desc())).all()
    detected = session.execute(select(Case.detected_by, func.count()).where(*scope, Case.detected_by.is_not(None))
                               .group_by(Case.detected_by).order_by(func.count().desc())).all()
    charges = session.execute(select(Case.charge_text, func.count()).where(*scope, Case.charge_text.is_not(None))
                              .group_by(Case.charge_text).order_by(func.count().desc()).limit(60)).all()
    stations = list(session.scalars(select(Station).where(station_scope(user, Station.id)).order_by(Station.name)))
    dids = {st.district_id for st in stations}
    mandal_rows = session.execute(
        select(Mandal.id, Mandal.name_en, Mandal.district_id).where(Mandal.district_id.in_(dids)).order_by(Mandal.name_en)).all()
    span = session.execute(select(func.min(Case.registered_on), func.max(Case.registered_on)).where(
        *scope, Case.origin == "register")).one()
    return {
        "groups": [{"id": k, "label": v} for k, v in GROUPS.items()],
        "stations": [{"id": st.id, "name": st.name, "district_id": st.district_id} for st in stations],
        "districts": [{"id": d.id, "name": d.name_en} for d in session.scalars(
            select(District).where(District.id.in_(dids)).order_by(District.name_en))],
        "natures": [{"id": n, "label": category_label(n), "cases": k} for n, k in natures if n],
        "acts": [{"id": a, "label": ACT_NAMES.get(a, a)} for a in dict.fromkeys(a for a, _, _ in secs)],
        "sections": [{"act_id": a, "section": s, "label": f"{s} of {ACT_NAMES.get(a, a)}", "cases": n,
                      "title": (lookup(a, s) or {}).get("title")} for a, s, n in secs],
        "charges": [{"id": c, "cases": n} for c, n in charges],
        "detected_by": [{"id": d, "cases": n} for d, n in detected],
        "mandals": [{"id": i, "name": n, "district_id": d} for i, n, d in mandal_rows],
        "period": {"from": span[0], "to": span[1]},
    }


def pending_arrests(session: Session, user: User, f: Filters, limit: int = 300) -> dict:
    """Accused shown as 'to be arrested' and not yet marked arrested."""
    cond = conditions(user, f)
    today = datasets.today_for(session, dataset_of(user))
    q = (select(PersonMention, Case).join(Case, Case.id == PersonMention.case_id)
         .where(*cond, PersonMention.role == "accused", PersonMention.source == "register",
                PersonMention.status == "to_be_arrested").order_by(Case.registered_on, Case.id))
    total = session.scalar(select(func.count()).select_from(q.subquery()))
    stations = dict(session.execute(select(Station.id, Station.name)).all())
    items = []
    for m, c in session.execute(q.limit(limit)):
        items.append({
            "case_id": c.id, "crime_no": f"{c.crime_no}/{c.year}", "station": stations.get(c.station_id),
            "date": c.registered_on, "days_pending": (today - c.registered_on).days if c.registered_on else None,
            "nature": c.offence_category, "accused_no": m.accused_no, "name": m.name_raw,
            "address": (m.extra or {}).get("address") or m.village_raw, "mention_id": m.id})
    return {"total": total, "shown": len(items), "as_of": today, "items": items}


def followup(session: Session, user: User) -> dict:
    """What has been recorded after registration: arrests, charge sheets, confiscation, auction."""
    ids = select(Case.id).where(case_scope(user))
    rows = session.execute(select(CaseEvent.kind, func.count(), func.sum(CaseEvent.amount))
                           .where(CaseEvent.case_id.in_(ids)).group_by(CaseEvent.kind)).all()
    latest = session.execute(select(CaseEvent, Case).join(Case, Case.id == CaseEvent.case_id)
                             .where(CaseEvent.case_id.in_(ids)).order_by(CaseEvent.id.desc()).limit(25)).all()
    from ufir.register import EVENT_KINDS

    return {"by_kind": [{"kind": k, "label": EVENT_KINDS.get(k, k), "count": n, "amount": a} for k, n, a in rows],
            "latest": [{"case_id": c.id, "crime_no": f"{c.crime_no}/{c.year}", "station_id": c.station_id,
                        "date": e.event_date, "kind": e.kind, "label": EVENT_KINDS.get(e.kind, e.kind),
                        "detail": e.detail, "amount": e.amount, "by": e.created_by} for e, c in latest]}


# --- Proposal for confiscation and destruction, for the cases of a period ----------------------------


def destruction(session: Session, user: User, f: Filters, item: str | None = None) -> dict:
    """The cases of one station in a period in which a given material was seized, set out as the
    department's proposal to the Deputy Commissioner for confiscation and destruction.

    The quantity seized comes from the records. The sample drawn is known only for cases entered in
    u-FIR with that detail; elsewhere it is left blank for the officer, never estimated."""
    from ufir import casefile, forms

    scope = conditions(user, Filters(include_entered=f.include_entered))
    materials = session.execute(
        select(Seizure.item, Seizure.std_unit, func.count(func.distinct(Seizure.case_id)))
        .join(Case, Case.id == Seizure.case_id)
        .where(*scope, Seizure.document_id.is_(None), Seizure.std_unit.in_(("L", "kg")))
        .group_by(Seizure.item, Seizure.std_unit).order_by(func.count(func.distinct(Seizure.case_id)).desc())).all()
    label = lambda i: casefile.ITEM_LABEL.get(i, i).replace(" - ", " ")  # noqa: E731
    options_ = [{"id": i, "label": label(i), "unit": u, "cases": n} for i, u, n in materials]
    if not item:
        item = next((i for i, _, _ in materials if "illicit" in i.lower() or i == "id_liquor"),
                    materials[0][0] if materials else None)
    unit = next((u for i, u, _ in materials if i == item), "L")
    stations = list(session.scalars(select(Station).where(station_scope(user, Station.id)).order_by(Station.name)))
    station = next((st for st in stations if st.id == (f.station_id or user.station_id)), None)
    if station is None and len(stations) == 1:
        station = stations[0]
    out = {"materials": options_, "item": item, "item_label": label(item) if item else None, "unit": unit,
           "station": {"id": station.id, "name": station.name} if station else None,
           "date_from": f.date_from, "date_to": f.date_to, "rows": [], "text": None, "sample": False}
    if station is None or item is None:
        out["note"] = "Choose a station: the proposal is sent by one Station House Officer."
        return out
    f = Filters(**{**f.__dict__, "station_id": station.id})
    cases = list(session.scalars(select(Case).where(
        *conditions(user, f), Case.id.in_(select(Seizure.case_id).where(
            Seizure.item == item, Seizure.document_id.is_(None)))).order_by(Case.registered_on, Case.id)))
    rows = []
    for c in cases:
        seized = list(session.scalars(select(Seizure).where(
            Seizure.case_id == c.id, Seizure.document_id.is_(None)).order_by(Seizure.id)))
        more = (c.extra or {}).get("seizure_more") or []
        mine = [(i, s) for i, s in enumerate(seized) if s.item == item]
        samples = [(more[i] or {}).get("sample_ml") if i < len(more) else None for i, _ in mine]
        # What an officer entered on the Destruction proposal screen takes the place of a blank.
        entered = ((c.extra or {}).get("sample_drawn") or {}).get(item)
        ml = entered["ml"] if entered else (sum(samples) if samples and all(x is not None for x in samples) else None)
        rows.append({
            "case_id": c.id, "crime_no": f"{c.crime_no}/{c.year}", "date": c.registered_on, "charge": c.charge_text,
            "seized": "; ".join(casefile.qty_text(s).replace(" - ", " ") for _, s in mine),
            "quantity": round(sum(s.quantity_std or 0 for _, s in mine), 3),
            "sample_ml": ml, "sample_entered_by": entered["by"] if entered else None,
            "sample": casefile.is_sample(c)})
    district = session.get(District, station.district_id)
    # With no period chosen, the letter states the period the listed cases actually cover.
    dates = [r["date"] for r in rows if r["date"]]
    text = forms.destruction_proposal(station.name, district.name_en, label(item), unit, rows,
                                      f.date_from or (min(dates) if dates else None),
                                      f.date_to or (max(dates) if dates else None))
    out["sample"] = any(r["sample"] for r in rows)
    if out["sample"]:
        text = casefile.SAMPLE_MARK + "\n" + text
    out.update(rows=rows, text=text, total=round(sum(r["quantity"] for r in rows), 3),
               can_enter=can(user, "register_case"),
               note="The register does not record the sample drawn. Type it in the table for each case and the "
                    "statement fills in and totals up; anything left empty stays blank on the paper."
               if any(r["sample_ml"] is None for r in rows) else None)
    return out


# --- Villages -------------------------------------------------------------------------------------


def _forecast(session: Session, village_ids) -> dict[str, RiskScore]:
    return {r.entity_id: r for r in session.scalars(select(RiskScore).where(
        RiskScore.entity_type == "village", RiskScore.entity_id.in_(village_ids)))}


def villages(session: Session, user: User, q: str | None = None, mandal_id: str | None = None,
             sort: str = "forecast", limit: int = 100) -> dict:
    today = datasets.today_for(session, dataset_of(user))
    year_ago = date(today.year - 1, today.month, today.day if today.day < 29 else 28)
    scope = [case_scope(user), Case.origin == "register", Case.village_id.is_not(None)]
    total = dict(session.execute(select(Case.village_id, func.count()).where(*scope).group_by(Case.village_id)).all())
    recent = dict(session.execute(select(Case.village_id, func.count()).where(*scope, Case.registered_on >= year_ago)
                                  .group_by(Case.village_id)).all())
    vq = select(Village).where(Village.id.in_(list(total)))
    if mandal_id:
        vq = vq.where(Village.mandal_id == mandal_id)
    if q and q.strip():
        vq = vq.where(Village.name_en.ilike(f"%{q.strip()}%"))
    vs = list(session.scalars(vq))
    mandals = dict(session.execute(select(Mandal.id, Mandal.name_en)).all())
    fc = _forecast(session, [v.id for v in vs])
    from ufir import kinds

    def kind_of(vid: str) -> dict | None:
        k = kinds.expected(vid) if dataset_of(user) == "dept" else None
        return {"kind": k["kinds"][0]["kind"], "share": k["kinds"][0]["share"]} if k else None

    rows = [{"village_id": v.id, "name": v.name_en, "mandal": mandals.get(v.mandal_id), "lat": v.lat, "lon": v.lon,
             "cases": total.get(v.id, 0), "cases_last_12_months": recent.get(v.id, 0),
             "forecast": fc[v.id].score if v.id in fc else None, "band": fc[v.id].band if v.id in fc else None,
             "expected_kind": kind_of(v.id)}
            for v in vs]
    if sort == "cases":
        rows.sort(key=lambda r: (-r["cases"], r["name"]))
    elif sort == "name":
        rows.sort(key=lambda r: r["name"])
    else:
        rows.sort(key=lambda r: (-(r["forecast"] or 0), -r["cases"]))
    one = next(iter(fc.values()), None)
    return {"total": len(rows), "items": rows[:limit],
            "forecast_month": f"{one.as_of:%B %Y}" if one else None, "model": one.model_version if one else None}


def _expected_kinds(village_id: str) -> dict | None:
    from ufir import kinds

    return kinds.expected(village_id)


def village_profile(session: Session, user: User, village_id: str) -> dict | None:
    v = session.get(Village, village_id)
    if not v:
        return None
    mandal = session.get(Mandal, v.mandal_id)
    district = session.get(District, mandal.district_id) if mandal else None
    if not district or district.dataset != dataset_of(user):
        return None
    cond = [case_scope(user), Case.origin == "register", Case.village_id == village_id]
    cases = list(session.scalars(select(Case).where(*cond).order_by(Case.registered_on.desc(), Case.id.desc())))
    per_case = _measures(session, cond)
    totals = dict.fromkeys(MEASURES, 0)
    by_nature: Counter = Counter()
    by_month: Counter = Counter()
    by_moy: Counter = Counter()
    charges: Counter = Counter()
    detected: Counter = Counter()
    secs = _sections(session, cond)
    for c in cases:
        m = dict(per_case.get(c.id) or dict.fromkeys(MEASURES, 0))
        m["cases"] = 1
        extra = c.extra or {}
        if "litres" in extra:
            m["litres"], m["kgs"] = extra.get("litres") or 0, extra.get("kgs") or 0
        if c.dataset == "dept":
            m["vehicles"] = c.vehicles_count or 0
        for k in MEASURES:
            totals[k] += m[k]
        by_nature[c.offence_category or NOT_RECORDED] += 1
        charges[charge_of(c.charge_text, secs.get(c.id, []))] += 1
        if c.detected_by:
            detected[c.detected_by] += 1
        if c.registered_on:
            by_month[f"{c.registered_on:%Y-%m}"] += 1
            by_moy[c.registered_on.month] += 1
    totals["litres"], totals["kgs"] = round(totals["litres"], 3), round(totals["kgs"], 3)

    from ufir.casefile import category_label

    # Every month of the data set's period, so quiet months show as zero.
    ds = dataset_of(user)
    first = session.scalar(select(func.min(Case.registered_on)).where(Case.dataset == ds, Case.origin == "register"))
    last = datasets.today_for(session, ds)
    series = []
    if first:
        y, mth = first.year, first.month
        while (y, mth) < (last.year, last.month) or ((y, mth) == (last.year, last.month) and last.day > 1):
            key = f"{y}-{mth:02d}"
            series.append({"month": key, "cases": by_month.get(key, 0)})
            y, mth = (y + 1, 1) if mth == 12 else (y, mth + 1)
    months_of_data = len(series)
    fc = _forecast(session, [village_id]).get(village_id)
    return {
        "village_id": v.id, "name": v.name_en, "other_spellings": v.alt_names or [], "mandal": mandal.name_en,
        "district": district.name_en, "lat": v.lat, "lon": v.lon,
        "totals": totals,
        "by_nature": [{"nature": k, "label": category_label(k), "cases": n} for k, n in by_nature.most_common()],
        "monthly": series,
        "by_month_of_year": [{"month": i, "cases": by_moy.get(i, 0)} for i in range(1, 13)],
        "months_of_data": months_of_data,
        "season_note": (f"Only {months_of_data} months of data: each calendar month appears at most "
                        f"{-(-months_of_data // 12)} time(s), so a seasonal pattern cannot be confirmed yet."
                        if months_of_data < 36 else None),
        "charges": [{"charge": k, "cases": n} for k, n in charges.most_common(6)],
        "detected_by": [{"name": k, "cases": n} for k, n in detected.most_common(6)],
        "forecast": {"score": fc.score, "band": fc.band, "reasons": fc.reasons, "month": f"{fc.as_of:%B %Y}",
                     "model": fc.model_version} if fc else None,
        "expected_kinds": _expected_kinds(village_id) if ds == "dept" else None,
        "recent_cases": [{"case_id": c.id, "crime_no": f"{c.crime_no}/{c.year}", "date": c.registered_on,
                          "nature": category_label(c.offence_category), "station_id": c.station_id,
                          "place": c.place_text} for c in cases[:15]],
        # 38 cases of the test data share one placeholder point (17.1, 80.0) outside both districts.
        "points": [{"lat": c.lat, "lon": c.lon, "case_id": c.id} for c in cases
                   if c.lat and c.lon and not (abs(c.lat - 17.1) < 1e-9 and abs(c.lon - 80.0) < 1e-9)][:300],
    }
