"""Drafts in the department's own formats.

The layouts follow the formats the department supplied (November 2026):

- the First Information Report, with its 15 numbered items
- Form No.1, notice for appearance under section 35(3) of the BNSS
- information of grounds of arrest under section 47(1) of the BNSS
- intimation of arrest to a relative or friend under section 48(1) of the BNSS

and the second set it supplied in December 2026 ("u-FIR Formats"):

- the typed FIR form headed "Under Section 173 BNSS-2023", which replaces the earlier scanned form
- the Case Diary, Part I
- the remand report
- the letter of advice forwarding material objects to an expert (the Chemical Examiner)
- the charge sheet
- the vehicle confiscation proposal, with its report, check list, certificate and covering letter
- the proposal for confiscation and destruction of seized liquor, for all the cases of a period

Each draft keeps the department's wording and is filled from the structured case. Anything the
records do not hold (caste, religion, times, the relative's name, the sample drawn) is left as a
blank for the officer. Nothing is guessed. Words in square brackets are notes to the officer.
"""

from __future__ import annotations

import math
import re
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from ufir.db.models import Case, District, Document, Mandal, Station, Village
from ufir.legal import ACT_SHORT, lookup

BLANK = "____"
BNSS_START = date(2024, 7, 1)

# kind -> (label, one draft per accused?)
FORM_KINDS: dict[str, tuple[str, bool]] = {
    "fir": ("FIR (official format)", False),
    "special_report": ("Special report (u-FIR layout)", False),
    "case_diary": ("Case diary, Part I", False),
    "notice_35_3": ("Notice for appearance, s.35(3) BNSS", True),
    "arrest_grounds": ("Grounds of arrest, s.47(1) BNSS", True),
    "arrest_intimation": ("Intimation of arrest, s.48(1) BNSS", True),
    "arrest_card": ("Arrest card (u-FIR layout)", True),
    "remand_report": ("Remand report", False),
    "lab_letter": ("Letter of advice to the Chemical Examiner", False),
    "vehicle_confiscation": ("Vehicle confiscation proposal", False),
    "chargesheet": ("Charge sheet", False),
}
# The provision under which seized property is produced before the Deputy Commissioner, by Act.
# Both are in the checked list of sections (data/reference/sections.json).
# Named as enclosures in the department's remand report, but no format was sent for them.
OWN_LAYOUT = {"special_report", "arrest_card"}
OWN_LAYOUT_NOTE = ("[Layout by u-FIR. The department's own format for this document has not been received; "
                   "this layout will be replaced when it is.]")
CONFISCATION_PROVISION = {"APPA1995": "13", "APEA1968": "46"}

# What the accused is said to have done, by offence category: (verb for the facts, offence wording).
OFFENCE_WORDING = {
    "illicit_distillation": ("manufacturing", "illegal manufacture and possession"),
    "id_liquor_transport": ("transporting", "illegal possession and transportation"),
    "fermented_wash": ("in possession of", "illegal possession"),
    "ndpl_transport": ("transporting", "illegal possession and transportation"),
    "belt_shop": ("selling", "illegal possession and sale"),
    "ganja": ("in possession of", "illegal possession and transportation"),
}
# The provision of each Act on how an arrest is made, as cited in the department's heading.
ARREST_PROVISION = {"APPA1995": "23 of APP Act-1995", "APEA1968": "59 of APE Act-1968"}
COMPASS = ["North", "North-East", "East", "South-East", "South", "South-West", "West", "North-West"]
RE_COMPLAINANT = re.compile(
    r"undersigned\s+(?:Sri\s+|Smt\.?\s+)?(?P<name>[A-Z][A-Za-z.' ]{2,50}?),\s*"
    r"(?P<rank>(?:Prohibition\s*&\s*Excise\s+)?(?:Sub-?\s?Inspector|Inspector|Head\s+Constable|S\.?I\.?|S\.?H\.?O\.?)"
    r"[A-Za-z&. ]{0,30}?)(?=,|\s+along|\s+while|\.)"
)


def direction_and_distance(lat1: float | None, lon1: float | None, lat2: float | None,
                           lon2: float | None) -> str | None:
    """'about 21 km South-West', from the first point (the station) to the second (the scene)."""
    if None in (lat1, lon1, lat2, lon2):
        return None
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    km = 6371.0 * 2 * math.asin(math.sqrt(a))
    if km < 0.5:
        return "within 1 km"
    bearing = math.degrees(math.atan2(math.sin(dl) * math.cos(p2),
                                      math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)))
    return f"about {km:.0f} km {COMPASS[round(((bearing + 360) % 360) / 45) % 8]}"


def form_context(session: Session, case: Case) -> dict:
    """Facts the forms need beyond the case detail: mandal, direction from the station, the FIR text
    and the complainant named in it."""
    station = session.get(Station, case.station_id)
    village = session.get(Village, case.village_id) if case.village_id else None
    mandal = session.get(Mandal, village.mandal_id) if village else None
    lat, lon = (case.lat, case.lon) if case.lat is not None else ((village.lat, village.lon) if village else (None, None))
    fir = session.scalar(select(Document).where(Document.case_id == case.id, Document.doc_type == "fir")
                         .order_by(Document.doc_date))
    m = RE_COMPLAINANT.search(fir.text) if fir else None
    extra = case.extra or {}
    comp = extra.get("complainant") or {}
    direction = direction_and_distance(station.lat, station.lon, lat, lon) if station else None
    if direction and station.dataset == "dept":
        # Station positions are not in the department's test data; they are estimated from its cases.
        direction += " [estimated - the station's position is not in the data; confirm]"
    district = session.get(District, case.district_id)
    address = None
    if case.place_text and case.origin == "portal":
        address = ", ".join(x for x in (
            case.place_text, f"{village.name_en} (V)" if village else (extra.get("village_text") and f"{extra['village_text']} (V)"),
            f"{mandal.name_en} (M)" if mandal else (extra.get("mandal_text") and f"{extra['mandal_text']} (M)"),
            f"{district.name_en} (D)") if x)
    elif case.place_text and case.dataset == "dept":
        address = f"{case.place_text}, {district.name_en} District"  # the register's place already names village and mandal
    acts = sorted({s.act_id for s in case.sections})
    penalties = []
    for s in case.sections:
        e = lookup(s.act_id, s.section) if s.document_id is None else None
        line = f"{s.section} of {ACT_SHORT.get(s.act_id, s.act_id)}: {e['penalty']}" if e and e.get("penalty") else None
        if line and line not in penalties:
            penalties.append(line)
    return {
        "village": village.name_en if village else extra.get("village_text"),
        "district": district.name_en,
        "witnesses": extra.get("witnesses") or [],
        "delay_reason": extra.get("delay_reason"),
        "value_liquor": extra.get("value_liquor"),
        "value_vehicles": extra.get("value_vehicles"),
        "lab": extra.get("lab"),
        "confiscation_under": " and ".join(
            f"{CONFISCATION_PROVISION[a]} of {ACT_SHORT[a]}" for a in acts if a in CONFISCATION_PROVISION) or None,
        "penalties": penalties,
        "vehicles_count": case.vehicles_count or 0,
        "mandal": mandal.name_en if mandal else extra.get("mandal_text"),
        "direction": direction,
        "fir_text": fir.text.strip() if fir else None,
        "complainant": comp.get("name") or (m.group("name").strip() if m else None),
        "complainant_rank": comp.get("rank") or (m.group("rank").strip() if m else None),
        "complainant_more": comp,
        "acts": acts,
        "address": address,
        "charge": case.charge_text,
        "detected_by": case.detected_by,
        "occurrence": extra.get("occurrence") or {},
        "gd": extra.get("gd") or {},
        "info_type": extra.get("info_type"),
        "beat_no": extra.get("beat_no"),
        "io": extra.get("io") or {},
        "property_value": extra.get("property_value"),
        "dispatch_to_court": extra.get("dispatch_to_court"),
        "court": extra.get("court"),
    }


def _val(v) -> str:
    return str(v) if v not in (None, "") else BLANK


def _station_place(station: str) -> str:
    """'Prohibition & Excise Station, Palasa' -> 'Palasa'."""
    return station.split(",")[-1].strip() if "," in station else station


def sections_text(sections: list[dict]) -> str:
    """'8-B of AP Prohibition Act, 1995 and 34(a) of AP Excise Act, 1968'."""
    by_act: dict[str, list[str]] = {}
    for s in sections:
        by_act.setdefault(s["act"], []).append(s["section"])
    return " and ".join(f"{', '.join(secs)} of {act}" for act, secs in by_act.items()) or f"{BLANK} of the {BLANK} Act"


def _home(a: dict) -> str | None:
    """Where the accused lives: the full address when the record has one, else the village."""
    return a.get("address") or a.get("village")


def _accused_line(a: dict) -> str:
    home = _home(a)
    return (a["display_name"] + (f" @ {a['alias']}" if a.get("alias") else "")
            + (f" S/o {a['father']}" if a["father"] else "")
            + (f", aged {a['age']} yrs" if a["age"] else "")
            + (f", Occ: {a['occupation']}" if a.get("occupation") else "") + (f", R/o {home}" if home else ""))


def charge_text(sections: list[dict], ctx: dict) -> str:
    """The charge as registered, when the register has it; otherwise built from the sections."""
    return ctx.get("charge") or sections_text(sections)


def charge_by_act(sections: list[dict], ctx: dict) -> list[tuple[str, str]]:
    """[(Act, sections)] for item 2 of the FIR."""
    if ctx.get("charge"):
        out = []
        for part in ctx["charge"].split(" & "):
            secs, _, act = part.rpartition(" of ")
            out.append((act.strip(), secs.strip()) if secs else (BLANK, part.strip()))
        return out
    by_act: dict[str, list[str]] = {}
    for s in sections:
        by_act.setdefault(s["act"], []).append(s["section"])
    return [(act, ", ".join(secs)) for act, secs in by_act.items()]


def _place(detail: dict, ctx: dict) -> str:
    c = detail["case"]
    if ctx.get("address"):
        return ctx["address"]
    village = (c["village"] or {}).get("name") or c["place_text"]
    return f"{_val(village)} (V), {_val(ctx['mandal'])} (M), {c['district']} (D)"


def _property(detail: dict) -> str:
    parts = [s["text"] for s in detail["seizures"]]
    parts += [f"vehicle {v['registration']}" for v in detail["vehicles"]]
    return "; ".join(parts)


def _old_law_note(detail: dict, old_section: str) -> list[str]:
    if detail["case"]["registered_on"] >= BNSS_START:
        return []
    return [f"[Case registered before 1 July 2024. This format cites the BNSS; the officer should confirm "
            f"whether the earlier provision, {old_section}, applies instead.]", ""]


def _roman(n: int) -> str:
    return ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii"][n - 1] if 1 <= n <= 12 else str(n)


def _parse_dmy(text: str | None) -> date | None:
    m = re.match(r"\s*(\d{1,2})[-./](\d{1,2})[-./](\d{4})", text or "")
    if not m:
        return None
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def _when(d: str | None, t: str | None) -> str:
    """'10-12-2026, 06:30 hrs', with a blank for whichever part the record does not hold."""
    return f"{_val(d)}, {_val(t)}" if (d or t) else BLANK


def _row(label: str, value, indent: int = 0) -> str:
    return f"{' ' * indent}{label:<{26 - indent}}: {_val(value)}"


def _pair(l1: str, v1, l2: str, v2) -> str:
    return f"   {l1:<23}: {_val(v1):<26}  {l2:<14}: {_val(v2)}"


ACCUSED_TAG = {"arrested": " (arrested)", "to_be_arrested": " (to be arrested)",
               "notice_issued": " (notice u/s 35(3) BNSS)"}


def _officer(ctx: dict) -> str | None:
    """'Name, Rank' of the complainant (the detecting officer), when the record names one."""
    if not ctx.get("complainant"):
        return None
    return ctx["complainant"] + (f", {ctx['complainant_rank']}" if ctx.get("complainant_rank") else "")


def _sample_lines(detail: dict) -> list[str]:
    """One line per sample drawn. Where the record does not say what was drawn, the line is left
    for the officer, as in the department's form."""
    out = []
    for s in detail["seizures"]:
        if s.get("std_unit") not in ("L", "kg"):
            continue
        if s.get("sample_ml"):
            out.append(f"One bottle of {s['sample_ml']:g} ml of {s['item']} taken as sample from the above")
        else:
            out.append(f"One bottle of {BLANK} ml of {s['item']} taken as sample from {BLANK} "
                       f"[officer to fill, if a sample was drawn]")
    return out


def _vehicle_text(v: dict) -> str:
    """'one red coloured motorcycle with Reg No AP39AB1234'."""
    return (f"one {_val(v.get('colour'))} coloured {v.get('kind') or 'vehicle'} with Reg No {v['registration']}")


def _vehicles(detail: dict, ctx: dict) -> list[dict]:
    """Vehicles of the case. The department's register often gives only a count, so the missing
    ones are returned with a blank number for the officer to fill."""
    out = list(detail["vehicles"])
    for _ in range(max(0, (ctx.get("vehicles_count") or 0) - len(out))):
        out.append({"registration": f"{BLANK} [the register gives the number of vehicles, not the registration]"})
    return out


def _property_lines(detail: dict, ctx: dict) -> list[str]:
    lines = [s["text"] + (f" in {s['container']}" if s.get("container") else "") for s in detail["seizures"]]
    lines += _sample_lines(detail)
    lines += [_vehicle_text(v)[0].upper() + _vehicle_text(v)[1:] for v in _vehicles(detail, ctx)]
    return lines


def draft_fir(detail: dict, sections: list[dict], ctx: dict) -> str:
    """The typed FIR form supplied in December 2026."""
    c = detail["case"]
    reg = c["registered_on"]
    place = _station_place(c["station"])
    law = "Section 173 BNSS-2023" if reg >= BNSS_START else "Section 154 Cr.P.C"
    occ, gd, io, comp = ctx.get("occurrence") or {}, ctx.get("gd") or {}, ctx.get("io") or {}, ctx.get("complainant_more") or {}
    occ_date = occ.get("date") or f"{reg:%d-%m-%Y}"
    day = _parse_dmy(occ_date) or reg
    complainant = ctx.get("complainant") or (
        f"{BLANK} [the register shows the case was detected by: {ctx['detected_by']}]" if ctx.get("detected_by") else BLANK)
    lines = [
        "FIRST INFORMATION REPORT - DRAFT", f"(Under {law})", "",
        _row("District", c["district"]),
        _row("P&E Station", place),
        _row("FIR No & Year", c["crime_no"]),
        _row("Date & Time", _when(f"{reg:%d-%m-%Y}", occ.get("info_time"))),
        _row("Acts & Sections", charge_text(sections, ctx) if (sections or ctx.get("charge")) else None),
        "",
        "a) Occurrence of offence",
        _row("Day", f"{day:%A}", 3),
        _row("Date & Time from", _when(occ_date, occ.get("time")), 3),
        _row("Date & Time to", occ.get("to"), 3),
        "b) Information received at P&E Station",
        _row("Date & Time", _when(f"{reg:%d-%m-%Y}", occ.get("info_time")), 3),
        _row("GD Entry Ref. No", gd.get("entry_no"), 3),
        _row("GD Date & Time", _when(f"{reg:%d-%m-%Y}", gd.get("time")) if gd.get("time") else None, 3),
        "",
        _row("Type of Information", ctx.get("info_type") or "Written / Oral [officer to select]"),
        "Place of occurrence",
        _row("Direction and Distance", f"{_val(ctx['direction'])} from P&E Station", 3),
        _row("Address", _place(detail, ctx), 3),
        f"   In case outside the limit of this Station, then P&E Station Name: {BLANK}    District: {BLANK}",
        "",
        "Complainant / Informant / Detecting Officer",
        _row("Name", complainant, 3),
        _row("Guardian Name", f"S/o {_val(comp.get('father'))}", 3),
        _row("Date of Birth", comp.get("birth"), 3),
        _row("Nationality", comp.get("nationality"), 3),
        _pair("Gender", comp.get("gender"), "Religion", comp.get("religion")),
        f"   Passport No: {BLANK}    Date of issue: {BLANK}    Place of issue: {BLANK}",
        _row("Occupation", comp.get("occupation") or ctx.get("complainant_rank"), 3),
        _row("Address", comp.get("address") or (c["station"] if ctx.get("complainant") else None), 3),
        _pair("Jurisdiction", place if ctx.get("complainant") else None, "Mobile No", comp.get("mobile")),
        "",
        "Details of known / suspected / unknown accused with full particulars (attach separate sheet if necessary):",
    ]
    for a in detail["accused"]:
        other = [x for x in a.get("names_in_records", []) if x != a["display_name"]][:4]
        lines += [
            "",
            _row("Accused S.No", f"A-{a['accused_no'] or '?'}{ACCUSED_TAG.get(a.get('status') or '', '')}", 3),
            _row("Name", a["display_name"], 3),
            _row("Aliases Name", a.get("alias"), 3),
            *([f"   Also recorded as: {'; '.join(other)}"] if other else []),
            _pair("Guardian Name", a.get("father"), "Gender", a.get("gender")),
            _pair("Date of Birth", a.get("dob"), "Age", a.get("age")),
            _pair("Nationality", a.get("nationality"), "Religion", a.get("religion")),
            _pair("Caste", a.get("caste"), "Qualification", a.get("qualification")),
            _row("Occupation", a.get("occupation"), 3),
            _row("Identification Marks", a.get("marks"), 3),
            _row("Address", _home(a), 3),
            _pair("Door / Flat No", a.get("door_no"), "Street Name", a.get("street")),
            _pair("Location", a.get("locality"), "Village", a.get("village")),
            _pair("Mandal", a.get("mandal"), "District", a.get("district")),
            _pair("State", a.get("state"), "PIN Code", a.get("pin")),
            _pair("Phone (Off)", None, "Phone (Res)", None),
            _pair("Mobile", a.get("phone"), "e-Mail ID", a.get("email")),
        ]
    if not detail["accused"]:
        lines += ["", _row("Accused S.No", None, 3), _row("Name", None, 3)]
    props = _property_lines(detail, ctx)
    lines += [
        "",
        _row("Reasons for delay in reporting, if any", ctx.get("delay_reason")),
        "Particulars of properties involved (attach separate sheet, if necessary):",
        *([f"   {i}) {p}" for i, p in enumerate(props, 1)] or [f"   {BLANK}"]),
        _row("Total value of the properties involved", ctx.get("property_value")),
        _row("from Liquor / Substances", ctx.get("value_liquor"), 3),
        _row("from Vehicles", ctx.get("value_vehicles"), 3),
        _row("Inquest Report / U.D. Case No., if any", None),
        "First Information Contents (attach separate sheets, if required):",
        ctx["fir_text"] or f"{c['brief'] or BLANK} [Officer to record the full facts.]",
        "",
        "Action taken: Since the above information reveals commission of offence(s) u/s as mentioned at item No. 2:",
        "   Registered the case and took up the investigation; or",
        f"   Directed (Name of I.O.) {_val(io.get('name'))}, {io.get('rank') or 'Inspector'}, {_val(io.get('number'))} "
        "to take up the investigation; or",
        f"   Refused investigation due to {BLANK}; or",
        f"   Transferred to {BLANK} Station {BLANK} District on point of jurisdiction.",
        "",
        "F.I.R. read over to the complainant / informant, admitted to be correctly recorded and a copy given to the "
        "complainant / informant, free of cost.",
        "",
        "Signature of the Officer in charge,                 Signature / Thumb impression of the complainant / informant",
        f"Proh. & Excise Station - {place}",
        f"Name: {BLANK}    Designation: Inspector",
        _row("Date and time of dispatch to the court", ctx.get("dispatch_to_court")),
    ]
    return "\n".join(lines)


def draft_notice_35_3(detail: dict, a: dict, sections: list[dict], ctx: dict) -> str:
    c = detail["case"]
    place = _station_place(c["station"])
    lines = _old_law_note(detail, "section 41-A Cr.P.C")
    lines += [
        "FORM No.1 - DRAFT",
        "NOTICE FOR APPEARANCE BY THE PROHIBITION & EXCISE",
        "[As per section 35(3) of BNSS, 2023]",
        "",
        f"FIR No: {c['crime_no']}    Dt: {c['registered_on']:%d-%m-%Y}    Prohibition & Excise Station: {place}",
        f"Notice Issued Date: {BLANK}",
        "",
        "To,",
        f"{a['display_name']}, S/o {_val(a['father'])},",
        f"Age: {_val(a['age'])} Years, Caste: {_val(a.get('caste'))},",
        f"Occupation: {_val(a.get('occupation'))}, R/o. {_val(_home(a))}",
        f"Phone/WhatsApp Number: {_val(a.get('phone'))}",
        f"E-mail ID (if any): {_val(a.get('email'))}",
        "",
        "In pursuance of sub-section (3) of section 35 of the Bharatiya Nagarik Suraksha Sanhita, 2023, I hereby "
        f"inform you that during the investigation of FIR / Cr.No. {c['crime_no']}, Dt: {c['registered_on']:%d-%m-%Y}, "
        f"u/s. {charge_text(sections, ctx)}, registered at Prohibition & Excise Station {place}, it is revealed that "
        "there are reasonable grounds to question you to ascertain facts and circumstances from you, in relation to "
        f"the present investigation. Hence you are directed to appear before me at {BLANK} AM/PM on {BLANK} at "
        f"Prohibition & Excise Station {place} with proof of identity & residence.",
        "",
        "You are directed to comply with all of the following directions:-",
        "1. You will not commit any offence in future.",
        "2. You will not tamper with the evidence in the case in any manner whatsoever.",
        "3. You will not make any threat, inducement or promise to any person acquainted with the facts of the case "
        "so as to dissuade him from disclosing such facts to the court or to the Investigating Officer.",
        "4. You will appear before the Hon'ble Court as and when required/directed.",
        "5. You will join the investigation of the case as and when required and will cooperate in the investigation.",
        "6. You will disclose all the facts truthfully without concealing any part relevant for the purpose of the "
        "investigation to reach to the right conclusion of the case as per law.",
        "7. You will produce all relevant documents/material required for the purpose of investigation as per law.",
        "8. You will not allow in any manner the destruction of any evidence relevant for the purpose of "
        "investigation/trial of the case.",
        "",
        "Failure to attend/comply with the terms of this Notice can render you liable for arrest under Section "
        "35(3), (4), (5) and (6) of BNSS, 2023.",
        "",
        "Received Notice                                   Signature of the Investigating Officer",
        "(Sign. of the Noticee with Date)                  (Name & Designation with Seal)",
    ]
    return "\n".join(lines)


def _offence(detail: dict) -> tuple[str, str, str]:
    """(verb, offence wording, what was seized) for the facts paragraph."""
    c = detail["case"]
    verb, wording = OFFENCE_WORDING.get(c["category"], ("in possession of", "illegal possession"))
    if detail["vehicles"] and verb == "in possession of":
        verb = "transporting"
    seized = "; ".join(s["text"] for s in detail["seizures"]) or BLANK
    return verb, wording, seized


def draft_arrest_grounds(detail: dict, a: dict, sections: list[dict], ctx: dict) -> str:
    c = detail["case"]
    reg = c["registered_on"]
    place = _station_place(c["station"])
    verb, wording, seized = _offence(detail)
    provisions = [v for k, v in ARREST_PROVISION.items() if k in ctx["acts"]] or list(ARREST_PROVISION.values())
    officer = (f"{ctx['complainant']}, {ctx['complainant_rank']}," if ctx["complainant"]
               else f"Prohibition & Excise Inspector, {BLANK}")
    vehicle = f" on vehicle {', '.join(v['registration'] for v in detail['vehicles'])}" if detail["vehicles"] else ""
    lines = _old_law_note(detail, "section 50(1) Cr.P.C")
    lines += [
        "INFORMATION OF GROUNDS OF ARREST - DRAFT",
        f"(U/s. {' / '.join(provisions)} r/w. 47(1) of BNSS-2023.)",
        "",
        f"Prohibition & Excise Station: {place},",
        f"District: {c['district']}.                                Date: {_val(a.get('arrested_on'))}",
        "",
        "To,",
        f"{a['display_name']}, S/o. {_val(a['father'])},",
        f"Age: {_val(a['age'])} yrs, Occupation: {_val(a.get('occupation'))},",
        f"R/o: {_val(_home(a))}",
        "",
        "In pursuance of sub-section (1) of section 47 of Bharatiya Nagarik Suraksha Sanhita, 2023, I hereby inform "
        f"you that, on {reg:%d-%m-%Y}, {reg:%A} at {BLANK} AM/PM, {officer} "
        f"along with staff, at {_place(detail, ctx)}, caught you while you were {verb} "
        f"{seized}, in {BLANK} [containers]{vehicle}. You have committed the offence of {wording} of the above, which "
        f"is an offence u/s. {charge_text(sections, ctx)}; as such, you are being arrested without a warrant.",
        "",
        "Signature",
        "(Name of the Arresting Officer)",
        "Prohibition & Excise Inspector",
        f"Prohibition & Excise Station {place}",
        "",
        "The grounds / reasons for my arrest are explained in known/vernacular language to me by the Prohibition & "
        f"Excise Inspector, Prohibition & Excise Station {place}.",
        "",
        "Received copy.",
        "",
        "Signature / Thumb Impression of Arrestee",
    ]
    return "\n".join(lines)


def draft_arrest_intimation(detail: dict, a: dict, sections: list[dict], ctx: dict) -> str:
    c = detail["case"]
    place = _station_place(c["station"])
    _, wording, seized = _offence(detail)
    rel = a.get("relative") or {}
    lines = _old_law_note(detail, "section 50-A Cr.P.C")
    lines += [
        "INTIMATION OF ARREST - DRAFT",
        "[u/s. 48(1) of BNSS, 2023]",
        "",
        f"{place},",
        f"Date: {_val(a.get('arrested_on'))}",
        "",
        "To,",
        f"Sri/Smt. {_val(rel.get('name'))}, S/o. {BLANK},",
        f"Age: {BLANK} Years, Caste: {BLANK},",
        f"Occupation: {BLANK}, R/o. {BLANK}",
        "",
        "In pursuance of sub-section (1) of section 48 of the Bharatiya Nagarik Suraksha Sanhita, 2023, I hereby "
        f"inform you that {a['display_name']}, S/o. {_val(a['father'])}, Age: {_val(a['age'])} Years, Caste: {_val(a.get('caste'))}, "
        f"Occupation: {_val(a.get('occupation'))}, R/o. {_val(_home(a))} has been arrested on "
        f"{_val(a.get('arrested_on'))} at {_val(a.get('arrested_time'))} AM/PM at {_val(a.get('arrested_place'))}, "
        f"at a distance of {BLANK} KMs {BLANK} side of {_place(detail, ctx)} for {wording} of {seized}, in {BLANK} "
        f"[containers], which is an offence u/s. {charge_text(sections, ctx)}.",
        "",
        f"As you are known to be {_val(rel.get('relation'))} of the arrested person, you are hereby immediately "
        f"intimated the information of such arrest by person / over phone by making a call to phone number: "
        f"{_val(rel.get('phone'))}, u/s. 48(1) of Bharatiya "
        "Nagarik Suraksha Sanhita, 2023.",
        "",
        "(Sign. of the Arresting Officer)",
        "(Name & Designation)",
        f"Proh. & Excise Station {place}",
        f"{c['district']} District.",
        "",
        "ACKNOWLEDGMENT",
        "",
        f"I {BLANK}, resident of {BLANK}, {BLANK} District hereby acknowledge receipt of the above intimation "
        f"regarding the arrest of {a['display_name']}, S/o {_val(a['father'])}.",
        "Date:",
    ]
    return "\n".join(lines)


STATUS_WORDS = {"arrested": "arrested", "to_be_arrested": "not yet arrested", "notice_issued": "notice u/s 35(3) BNSS issued"}
RULE = "-" * 78


def _facts(detail: dict, ctx: dict) -> str:
    c = detail["case"]
    if ctx.get("narrative"):  # an account drafted by the language model, on the officer's request
        return ctx["narrative"]
    return ctx.get("fir_text") or c.get("brief") or f"{BLANK} [Officer to record the facts.]"


def _numbered_accused(accused: list[dict]) -> list[str]:
    return [f"   A{a['accused_no'] or '?'}) {_accused_line(a)}" for a in accused] or [f"   {BLANK}"]


def _court_accused(accused: list[dict]) -> list[str]:
    """The accused as set out under 'AND' in the remand report and the confiscation proposal."""
    out = []
    for a in accused:
        out += [f"A{a['accused_no'] or '?'}) {a['display_name']}" + (f" @ {a['alias']}" if a.get("alias") else ""),
                f"    S/o: {_val(a.get('father'))}",
                f"    Age: {_val(a.get('age'))} Years, Caste: {_val(a.get('caste'))}",
                f"    R/o: {_val(_home(a))}",
                f"    M/o: {_val(a.get('mandal'))}"]
    return out or [BLANK]


def _names(accused: list[dict]) -> str:
    return ", ".join(f"A{a['accused_no'] or '?'} {a['display_name']}" for a in accused) or BLANK


def _seized(detail: dict) -> str:
    return "; ".join(s["text"] for s in detail["seizures"]) or BLANK


def _containers(detail: dict) -> str:
    return "; ".join(s["container"] for s in detail["seizures"] if s.get("container")) or BLANK


def _event(detail: dict, kind: str) -> dict | None:
    return next((e for e in detail.get("events", []) if e["kind"] == kind), None)


def _event_date(detail: dict, kind: str) -> str | None:
    e = _event(detail, kind)
    return f"{e['date']:%d-%m-%Y}" if e else None


def _witnesses(ctx: dict) -> list[str]:
    return [w["name"] + (f", {w['address']}" if w.get("address") else "") for w in ctx.get("witnesses") or [] if w.get("name")]


def _new_law(detail: dict) -> bool:
    return detail["case"]["registered_on"] >= BNSS_START


def _possession(detail: dict, ctx: dict) -> str:
    """'possession' or 'possession and transportation', as the format words the offence."""
    return "possession and transportation" if _vehicles(detail, ctx) else "possession"


def draft_case_diary(detail: dict, sections: list[dict], ctx: dict) -> str:
    """Case Diary, Part I, in the department's model. Steps recorded later in u-FIR, and what its
    records show about the accused, follow as notes for the officer."""
    c = detail["case"]
    reg = c["registered_on"]
    place = _station_place(c["station"])
    occ = ctx.get("occurrence") or {}
    occ_date = occ.get("date") or f"{reg:%d-%m-%Y}"
    accused = detail["accused"]
    arrested = [a for a in accused if a.get("status") == "arrested"]
    officer = _officer(ctx)
    charge = charge_text(sections, ctx) if (sections or ctx.get("charge")) else BLANK
    _, wording, _ = _offence(detail)
    props = [f"Seized {s['text']}" + (f" in {s['container']}" if s.get("container") else "") for s in detail["seizures"]]
    props += [x.replace("taken as sample from the above", "taken as sample from total property") for x in _sample_lines(detail)]
    props += [f"Seized {_vehicle_text(v)}" for v in _vehicles(detail, ctx)]
    lines = [
        "CASE DIARY PART - I - DRAFT",
        "",
        f"Station : PROHIBITION & EXCISE STATION {place.upper()}              District: {c['district']}",
        f"Cr. No. : {c['crime_no']}              Date / Time: {reg:%d-%m-%Y} at about {_val(occ.get('info_time'))}",
        f"Place of offence : {_place(detail, ctx)}",
        f"Under Section : {charge}",
        "",
        f"1) Date (with time) on which action taken : {occ_date} at about {_val(occ.get('time'))}",
        "2) Complainant :",
        f"   {officer or f'Proh. & Excise {BLANK} Inspector'},",
        f"   Prohibition & Excise Station, {place}",
        "3) Accused :",
        *_numbered_accused(accused),
        "4) Property Seized :",
        *([f"   {i}) {x}" for i, x in enumerate(props, 1)] or [f"   {BLANK}"]),
        f"5) F.I.R Dated : {reg:%d-%m-%Y}",
        "6) Names of witnesses :",
        *([f"   {i}) {w}" for i, w in enumerate(_witnesses(ctx), 1)] or [f"   {BLANK}"]),
        "",
        f"C.D. Dated : {BLANK}",
        "",
        f"This is a case of {wording} of {_seized(detail)} in which the brief facts of the case are as follows:",
        "",
        _facts(detail, ctx),
        "",
    ]
    ml = [s['sample_ml'] for s in detail['seizures'] if s.get('sample_ml')]
    drawn = f"{ml[0]:g} ml" if len(ml) == 1 else BLANK
    if arrested:
        told = "; ".join(f"A{a['accused_no']}: {(a.get('relative') or {}).get('name') or BLANK}" for a in arrested)
        lines.append(
            f"Case was registered against {_names(accused)} and the arrest of the accused is intimated to {told} and "
            f"served the copy of Form 48. Drawn {drawn} in a {BLANK} bottle as sample from the total property for the "
            f"purpose of chemical analysis and duly signed by departmental officials, staff and {BLANK} of the accused "
            "on them. The sample bottle and remaining property sealed with departmental seal and affixed identity "
            f"slips on them. The property under a cover of a {BLANK} report is drafted at the scene of offence.")
    else:
        lines.append(
            f"Case was registered against {_names(accused)}. No accused has been arrested so far. Drawn {drawn} in a "
            f"{BLANK} bottle as sample from the total property for the purpose of chemical analysis and duly signed "
            "by departmental officials and staff. The sample bottle and remaining property sealed with departmental "
            f"seal and affixed identity slips on them. The property under a cover of a {BLANK} report is drafted at "
            "the scene of offence.")
    lines += [
        "",
        f"Then {officer or f'{BLANK}-Inspector'}, Proh. & Excise {place} returned to station along with "
        f"{'the accused, ' if arrested else ''}case papers, seized property and handed over to Sentry. Then {BLANK} "
        f"registered the Report as F.I.R. in Cr.No. {c['crime_no']} U/s {charge}. "
        + (f"The accused and case record is being produced before Hon'ble {ctx.get('court') or f'{BLANK} Court, {BLANK}'}. "
           if arrested else "")
        + "The case is under investigation. Closed the CD for the day, further CD follows.",
        "",
        f"                                                      Proh. & Excise {BLANK},",
        "                                                      Prohibition & Excise Station,",
        f"                                                      {place}.",
    ]
    notes = []
    for a in accused:
        label = f"A{a['accused_no'] or '?'} {a['display_name']}"
        if a.get("status") == "to_be_arrested":
            notes.append(f"{label}: not yet arrested; efforts to apprehend to be recorded.")
        elif a.get("status") == "notice_issued":
            notes.append(f"{label}: notice u/s 35(3) BNSS issued.")
        if (a.get("case_count") or 1) > 1:
            notes.append(f"Verified records: {label} is involved in {a['case_count'] - 1} other case(s) on record.")
    for v in detail["vehicles"]:
        if v.get("cases_with_this_vehicle", 1) > 1:
            notes.append(f"Vehicle {v['registration']} also appears in {v['cases_with_this_vehicle'] - 1} other case(s).")
    for e in detail.get("events", []):
        notes.append(f"{e['date']:%d-%m-%Y}: {e['label']}" + (f" (A{e['accused_no']})" if e["accused_no"] else "")
                     + (f" - {e['detail']}" if e["detail"] else "") + ".")
    notes += [f"Pending: {g}." for g in detail.get("gaps", [])]
    if notes:
        lines += ["", RULE, "[Notes from u-FIR's records, for the further case diaries. Not part of the format.]",
                  *[f"- {n}" for n in notes]]
    return "\n".join(lines)


def draft_remand_report(detail: dict, sections: list[dict], ctx: dict) -> str:
    """Remand report to the Magistrate, in the department's format."""
    c = detail["case"]
    reg = c["registered_on"]
    place = _station_place(c["station"])
    accused = detail["accused"]
    arrested = [a for a in accused if a.get("status") == "arrested"]
    produced = arrested or ([] if any(a.get("status") for a in accused) else accused)
    occ = ctx.get("occurrence") or {}
    occ_date = occ.get("date") or f"{reg:%d-%m-%Y}"
    charge = charge_text(sections, ctx) if (sections or ctx.get("charge")) else BLANK
    village = _val(ctx.get("village") or (c["village"] or {}).get("name"))
    spot = c.get("place_text") or BLANK
    one = len(produced) == 1
    acc, his = ("accused", "his") if one else ("accused", "their")
    homes = "; ".join(dict.fromkeys(_home(a) for a in produced if _home(a))) or BLANK
    samples = [s for s in detail["seizures"] if s.get("std_unit") in ("L", "kg")]
    drawn = ", ".join(f"{s['sample_ml']:g} ml of {s['item']}" for s in samples if s.get("sample_ml")) or BLANK
    prior = [lc for lc in detail.get("linked_cases", []) if any(v["type"] == "person" for v in lc["via"])][:6]
    intimation = ("Intimation of the arrest u/s 48(1) of BNSS, 2023 [the format supplied cites 50(A) of Cr.PC]"
                  if _new_law(detail) else "Intimation of the Accused U/s 50(A) of Cr.PC")
    lines = [
        "REMAND REPORT - DRAFT",
        "",
        "IN THE COURT OF THE HON'BLE " + (ctx.get("court") or f"JUDICIAL FIRST CLASS MAGISTRATE, {BLANK}").upper(),
        "",
        f"Crime No: {c['crime_no']}                                        Dt. {reg:%d-%m-%Y}",
        "",
        "Between:",
        f"{_officer(ctx) or f'{BLANK}, Prohibition & Excise Inspector'},",
        f"Prohibition & Excise Station, {place}.                              ... Complainant",
        "",
        "AND",
        "",
        *_court_accused(produced),
        "                                                                    ... Accused",
        "",
        f"REMAND REPORT FILED IN Cr.No. {c['crime_no']} UNDER SECTION {charge} OF P&E STATION {place.upper()}.",
        "",
        f"The Complainant humbly submits that above noted {acc} {'is the resident' if one else 'are the residents'} of "
        f"{homes}. The scene of offence is situated at {spot}, {village} village of {_val(ctx.get('mandal'))} Mandal, "
        f"which lies within the limits of the P & E Station {place}, within the jurisdiction of this Hon'ble Court.",
        "",
        f"On {occ_date} at about {_val(occ.get('time'))} I along with my staff proceeded to {village} village; when "
        f"reached {spot} of {village} village of {_val(ctx.get('mandal'))} Mandal, found the {acc} in "
        f"{_possession(detail, ctx)} of {_seized(detail)}, which are kept in {_containers(detail)}. I arrested the above "
        f"{acc} by seizing the above from {his} possession under the cover of {BLANK} report drafted at the scene of "
        f"offence. I got lifted {drawn} from the above seized contraband as sample for chemical examination purpose "
        "and sealed and affixed identity slips to the entire contraband with sample bottles. I returned to the "
        f"Station, {place} along with the seized contraband and the {acc} and registered the {BLANK} Report as FIR in "
        f"Cr. No {c['crime_no']} under Sec. {charge}.",
        "",
        f"Before the {acc} {'was' if one else 'were'} arrested, the grounds for {his} arrest have been explained; the "
        f"relatives of the {acc} were also informed of the arrest and the seizure of contraband from the {acc}. The "
        f"{acc} did not complain of any ill treatment in the hands of the staff in the P&E Station, {place}.",
    ]
    if not arrested and produced:
        lines += ["", "[The record does not say who has been arrested. Officer to keep only the accused produced.]"]
    if not produced:
        lines += ["", "[No accused is recorded as arrested in this case. A remand report is filed only for an arrested "
                  "accused.]"]
    lines += ["", "Previous History of accused:"]
    lines += ([f"   - {lc['crime_key']} ({lc['date']}) via {', '.join(v['label'] for v in lc['via'])}" for lc in prior]
              + ["   [From u-FIR's records. Verify before filing.]"]) if prior else [f"   {BLANK}"]
    lines += [
        "",
        f"The arrested {acc} {'was' if one else 'were'} produced before the Medical Officer, Government Hospital "
        f"{BLANK}, and the Medical Officer conducted {BLANK} tests and medical examination and a certificate was "
        f"obtained in which it is stated that {'he was' if one else 'they were'} in normal condition. The arrested "
        f"{acc} {'is' if one else 'are'} being produced before the Honourable Court along with this Remand Report with "
        f"a request to grant judicial remand for a period of {BLANK} days.",
        "",
        "Recently the Government of Andhra Pradesh made Amendments to the Andhra Pradesh Prohibition Act & Excise "
        f"Act and the imprisonment is said to be {BLANK} and with fine Rs. {BLANK} as per the punishment contemplated "
        "in the Section.",
    ]
    if ctx.get("penalties"):
        lines += ["[From u-FIR's checked list of sections, for the officer to confirm before filling the line above:",
                  *[f"   {p}" for p in ctx["penalties"]], "]"]
    lines += [
        "",
        f"Therefore, the complainant prays the Hon'ble Court to remand the {acc} to judicial custody for a period of "
        f"( {BLANK} ) days to allow and enable us to complete the investigation and file the charge-sheet against the "
        f"{acc}.",
        "",
        "                                        Be pleased to consider.",
        "",
        "                                                            Inspector of",
        "                                                            Prohibition & Excise Station,",
        f"                                                            {place}.",
        "Enclosures:",
        "1. Special Report",
        "2. FIR",
        "3. Arrest Card",
        "4. Intimation",
        "5. Case Diary Part-1",
        f"6. {intimation}",
        "7. Medical Certificate",
        "8. Check List",
        "9. Aadhar Card copy",
    ]
    return "\n".join(_old_law_note(detail, "section 167 Cr.P.C") + lines)


# What the laboratory is asked, by words found in the item seized.
ANALYSIS_QUESTIONS = [
    (("ganja", "narcotic", "ndps"), "Whether the sample is ganja (cannabis) or any other narcotic drug or psychotropic substance."),
    (("wash",), "Whether the sample is fermented wash, and the percentage of alcohol in it."),
    (("jaggery",), "The nature of the sample and whether it is fit for human consumption."),
    (("liquor", "beer", "spirit", "toddy", "imfl", "ndpl"),
     "Whether the sample contains alcohol and its percentage, and whether it is fit for human consumption."),
]


def draft_lab_letter(detail: dict, sections: list[dict], ctx: dict) -> str:
    """Letter of advice forwarding material objects to an expert, in the department's nine items."""
    c = detail["case"]
    place = _station_place(c["station"])
    charge = charge_text(sections, ctx) if (sections or ctx.get("charge")) else BLANK
    samples = [s for s in detail["seizures"] if s.get("std_unit") in ("L", "kg")] or detail["seizures"]
    asked = []
    for words, q in ANALYSIS_QUESTIONS:
        if any(w in (s["item"] or "").lower() for s in samples for w in words) and q not in asked:
            asked.append(q)
    village = _val(ctx.get("village") or (c["village"] or {}).get("name"))
    took = " and ".join(f"{_val(s.get('sample_ml') and format(s['sample_ml'], 'g'))} ml of {s['item']}" for s in samples) \
        or f"{BLANK} ml of {BLANK}"
    lines = [
        "LETTER OF ADVICE - DRAFT",
        "FORWARDING MATERIAL OBJECT TO AN EXPERT",
        "",
        "1. Station name, Cr.No. and section of law under which the case was charged:",
        f"   P&E Station, {place}",
        f"   CR.No: {c['crime_no']}",
        f"   U/s. {charge}",
        "",
        "2. Name of the person (or) animal affected:",
        f"   {BLANK}",
        "",
        "3. Number of deaths, if any:",
        f"   {BLANK}",
        "",
        "4. A brief history of the case with details as to the motivation of the offence, when, where and how the "
        "offence was committed and other relevant particulars connected to the crime:",
        f"   {_facts(detail, ctx)}",
        f"   Seized {_seized(detail)} in {village} Village. Took {took} as samples for chemical analysis purpose. "
        "Sealed and labelled the same.",
        "",
        "5. A list of articles forwarded for examination with a brief description of each article and from where and "
        "in what condition it was recovered (the description must correspond with those on the labels affixed to the "
        "respective articles):",
    ]
    for i, s in enumerate(samples, 1):
        ml = format(s["sample_ml"], "g") if s.get("sample_ml") else BLANK
        lines.append(f"   {i}) {BLANK} sample bottle(s) each with {ml} ml of {s['item']} (seized: {s['text']})")
    if not samples:
        lines.append(f"   {BLANK}")
    lines += [
        "",
        "6. The exact nature of examination required to be made on each of the articles sent:",
        *[f"   {chr(96 + i)}) {q}" for i, q in enumerate(asked or [BLANK], 1)],
        "   [Suggested from the kind of material seized. Officer to add or remove.]",
        "",
        "7. Whether any of the articles are to be returned after examination:",
        f"   {BLANK}",
        "",
        "8. A brief description of the mode of packing and through whom and how the parcel is sent. (It should be "
        "stated whether the articles are being sent through a messenger or by rail or by post. If the messenger is "
        "an E.C., his name and number should be stated and the constable directed to appear in uniform while "
        "presenting the article.):",
        f"   Sample bottle sealed and labelled, sent through Sri. {BLANK},",
        f"   P&E Station, {place}.",
        "",
        "9. A sample seal used in sealing the material objects and the outermost articles:",
        f"   {BLANK}",
        "",
        f"Station: {place}                                              Inspector,",
        f"Date: {_val(_event_date(detail, 'lab_sent'))}                                              P & E Station, {place}",
        "",
        "Seal",
    ]
    return "\n".join(lines)


def draft_chargesheet(detail: dict, sections: list[dict], ctx: dict) -> str:
    """Charge sheet in the department's format: the narrative, then the list of witnesses with the
    memo of evidence, the documents and the material objects."""
    c = detail["case"]
    reg = c["registered_on"]
    place = _station_place(c["station"])
    accused = detail["accused"]
    charge = charge_text(sections, ctx) if (sections or ctx.get("charge")) else BLANK
    officer = _officer(ctx)
    io = ctx.get("io") or {}
    filer = ", ".join(x for x in (io.get("name"), io.get("rank")) if x) or None
    arrested = [a for a in accused if a.get("status") == "arrested"]
    noticed = [a for a in accused if a.get("status") == "notice_issued"]
    wanted = [a for a in accused if a.get("status") == "to_be_arrested"]
    samples = [s for s in detail["seizures"] if s.get("std_unit") in ("L", "kg")]
    n_samples = f"{len(samples):02d}" if samples else BLANK
    lab_sent = _event(detail, "lab_sent")
    notice_law = "35(3) BNSS [the format supplied cites 41(A) Cr.P.C]" if _new_law(detail) else "41(A) Cr.P.C"
    wit = _witnesses(ctx)
    lines = [
        "CHARGE SHEET - DRAFT",
        "",
        "IN THE COURT OF " + (ctx.get("court") or f"SPECIAL JUDICIAL FIRST CLASS MAGISTRATE FOR PROHIBITION & EXCISE "
                              f"OFFENCES : {BLANK}").upper(),
        "",
        f"CC NO: {BLANK}                                                    Cr.NO: {c['crime_no']}",
        "",
        "Between:",
        "State represented by the",
        f"{ctx.get('complainant_rank') or f'{BLANK}-Inspector'},",
        f"P&E Station, {place}.                                               ... Complainant",
        "",
        "AND",
        "",
        *([f"A{a['accused_no'] or '?'}) {_accused_line(a)}" for a in accused] or [BLANK]),
        "                                                                    ... Accused",
        "",
        f"CHARGE SHEET FILED IN Cr.NO. {c['crime_no']} U/S {charge} OF PROHIBITION & EXCISE STATION, {place.upper()}",
        "",
        f"The accused {'is' if len(accused) == 1 else 'are'} {_names(accused)}. The place of offence is {_place(detail, ctx)}, which is in the limits of "
        f"Prohibition and Excise Station, {place} and which comes under the territorial jurisdiction of this Hon'ble "
        "Court.",
        "",
        _facts(detail, ctx),
        "",
        f"Then (L.W.1) {officer or f'the {BLANK}-Inspector'} of {place} Station returned to Prohibition and Excise "
        f"Station {place} along with {'the arrested person, ' if arrested else ''}case record and case property and "
        f"registered the Special Report as F.I.R. in Cr.No. {c['crime_no']} U/s {charge}."
        + (f" Then the case record was produced before the Hon'ble {ctx.get('court') or f'J.F.C.M, Excise Court, {BLANK}'} "
           "for judicial remand." if arrested else ""),
    ]
    if noticed:
        lines += ["", f"{_names(noticed)} {'was' if len(noticed) == 1 else 'were'} served notice u/s {notice_law}."]
    if wanted:
        lines += ["", f"[{_names(wanted)} {'is' if len(wanted) == 1 else 'are'} shown in u-FIR as not yet arrested. "
                  "Officer to state the position before filing.]"]
    lines += [
        "",
        f"Then L.W.1 sent {n_samples} sample bottle to the Chemical Examiner, {_val(ctx.get('lab'))}, for chemical "
        f"analysis along with a letter of advice through the {BLANK} Officer, {BLANK}"
        + (f" on {lab_sent['date']:%d-%m-%Y}" if lab_sent else "") + ". The Chemical Examiner who analyzed the contents "
        f"of the sample opined in his letter that the sample in S.L.NO: {BLANK} is \"{BLANK}\" and issued a copy of "
        f"laboratory analysis report in his C.E. No: {BLANK}, dated: "
        f"{_val(_event_date(detail, 'lab_report'))}. Later L.W.1 completed further investigation in "
        "this case.",
        "",
        f"L.W.1 ({officer or 'Name & Designation'}) gave the case records to L.W.4 ({filer or 'Name & Designation'}) "
        "to file the Charge Sheet.",
        "",
        "The remaining property excluding sample was produced before the Deputy Commissioner of Proh. & Excise, "
        f"{ctx['district']} for destruction. Later the remaining property was destroyed on dt: "
        f"{_val(_event_date(detail, 'confiscation'))} as per the orders vide RC.No {BLANK} dated {BLANK} "
        f"of the Deputy Commissioner of P & E, {ctx['district']}.",
        "",
        f"Therefore the accused {'is' if len(accused) <= 1 else 'are'} liable for punishment u/s {charge}, for illegal "
        f"{_possession(detail, ctx)} of {_seized(detail)}.",
        "",
        f"                                                            {io.get('rank') or 'Sub-Inspector'},",
        f"                                                            P&E Station, {place}",
        "",
        "LIST OF WITNESSES AND MEMO OF EVIDENCE:",
        f"L.W.1  {officer or BLANK}",
        "       To speak about the arrest of the accused"
        + (f", release on notice u/s {notice_law}" if noticed else "")
        + ", seizure of the property, drawing of sample, registration of FIR, sending sample to chemical analysis, "
          "submission of destruction proposals, destruction of property etc.",
        f"L.W.2  {wit[0] if wit else BLANK}",
        "       To speak about the facts of the case etc.",
        f"L.W.3  {wit[1] if len(wit) > 1 else BLANK}",
        "       To speak about the facts of the case etc.",
        f"L.W.4  {filer or BLANK}",
        "       To speak about filing of the Charge Sheet etc.",
        *[x for i, w in enumerate(wit[2:], 5) for x in (f"L.W.{i}  {w}", "       To speak about the facts of the case etc.")],
        "",
        "LIST OF DOCUMENTS:",
        "1. Special Report.",
        "2. F.I.R.",
        "3. Letter of advice.",
        "4. Chemical Examiner Report.",
        "5. Copy of Destruction Orders.",
        "",
        "LIST OF MATERIAL OBJECTS:",
        f"{n_samples} sample bottle with unexpended portion received back from the Chemical Examiner, "
        f"{_val(ctx.get('lab'))}, will be produced at the time of trial.",
        "",
        f"                                                            {BLANK} Inspector,",
        f"                                                            P&E Station, {place}",
    ]
    prior = [lc for lc in detail.get("linked_cases", []) if any(v["type"] == "person" for v in lc["via"])][:5]
    steps = [f"{e['date']:%d-%m-%Y}: {e['label']}" + (f" (A{e['accused_no']})" if e["accused_no"] else "")
             + (f" - {e['detail']}" if e["detail"] else "") for e in detail.get("events", [])]
    if prior or steps:
        lines += ["", RULE, "[Notes from u-FIR's records, for the officer. Not part of the format.]"]
        lines += [f"- Step recorded: {s}" for s in steps]
        if prior:
            lines.append("- Previous involvement of accused (verify convictions before citing enhanced punishment):")
            lines += [f"    {lc['crime_key']} ({lc['date']}) via {', '.join(v['label'] for v in lc['via'])}" for lc in prior]
    return "\n".join(lines)


def draft_vehicle_confiscation(detail: dict, sections: list[dict], ctx: dict) -> str:
    """Vehicle confiscation proposal to the Deputy Commissioner: the proposal, the report, the check
    list, the investigating officer's certificate and the covering letter."""
    c = detail["case"]
    reg = c["registered_on"]
    place = _station_place(c["station"])
    vehicles = _vehicles(detail, ctx)
    if not vehicles:
        raise ValueError("No vehicle is recorded as seized in this case")
    accused = detail["accused"]
    occ, io = ctx.get("occurrence") or {}, ctx.get("io") or {}
    occ_date = occ.get("date") or f"{reg:%d-%m-%Y}"
    charge = charge_text(sections, ctx) if (sections or ctx.get("charge")) else BLANK
    under = (f"{ctx['confiscation_under']} [from u-FIR's checked list of sections; confirm]"
             if ctx.get("confiscation_under") else BLANK)
    under_short = ctx.get("confiscation_under") or BLANK
    officer = _officer(ctx)
    who = "one person" if len(accused) == 1 else (f"{len(accused)} persons" if accused else f"{BLANK} person(s)")
    vtext = " and ".join(_vehicle_text(v) for v in vehicles)
    wit = _witnesses(ctx)
    investigator = ", ".join(x for x in (io.get("name"), io.get("rank")) if x) or BLANK
    lab_sent = _event_date(detail, "lab_sent")
    sho = ["                                                            Yours faithfully,", "",
           "                                                            Station House Officer,",
           f"                                                            Proh. & Excise Station, {place}."]
    lines = [
        "VEHICLE CONFISCATION PROPOSAL - DRAFT",
        "",
        f"IN THE HON'BLE COURT OF Dy. COMMISSIONER OF PROHIBITION AND EXCISE, {ctx['district'].upper()} DISTRICT",
        f"(UNDER SECTION {under})",
        "",
        "Between:",
        "State represented by the",
        "Prohibition & Excise Inspector,",
        f"{place}.                                                            ... Complainant",
        "",
        "AND",
        "",
        *_court_accused(accused),
        "                                                                    ... Accused",
        "",
        f"CONFISCATION PROPOSALS IN CR.NO. {c['crime_no']} OF PROHIBITION & EXCISE STATION {place.upper()} U/S. {charge}",
        "",
        f"It is respectfully submitted that on {occ_date} at {_val(occ.get('time'))}, {officer or f'the {BLANK} Inspector'} "
        f"along with staff raided and found {who} in possession of {_seized(detail)}, along with {vtext}. Seized the "
        "contraband and the vehicle. The sample in this case is "
        + (f"sent for chemical analysis on {lab_sent}." if lab_sent else "to be sent for chemical analysis."),
        "",
        "As the vehicle is involved in this case, the confiscation proposals in respect of the above vehicle are being "
        f"submitted in the Hon'ble Court of the Dy. Commissioner of Prohibition and Excise, {ctx['district']} District "
        "as required under rules.",
        "",
        "In view of the above it is prayed that the confiscation proposals may kindly be accepted and the contraband "
        "and vehicle may be confiscated to the State.",
        "",
        "                                        Be pleased to consider,",
        *sho,
        "",
        RULE,
        f"REPORT UNDER SECTION {under_short}",
        "",
        f"1. Reference No. & Section of law          : Cr.No. {c['crime_no']} U/s {charge}",
        f"2. Date of detection of the case           : {occ_date}",
        f"3. Date of submission of report            : {BLANK}",
        f"4. Details of the detecting Officer        : {officer or (ctx.get('detected_by') or BLANK)}",
        f"   Investigation Officer                   : {investigator}",
        "5. Name of the accused and address         :",
        *_numbered_accused(accused),
        f"6. Property seized with approximate value  : {_seized(detail)}; value: {_val(ctx.get('value_liquor') or ctx.get('property_value'))}",
        "   Vehicle seized                          :",
        *[f"      {_vehicle_text(v)}" + (f"; value: {v['value']}" if v.get("value") else "") for v in vehicles],
        f"7. Whether the seized property is kept in the contraband room : {BLANK}",
        f"8. Records seized / Documents seized       : {BLANK}",
        "9. Name of the witness and address         :",
        *([f"      {i}) {w}" for i, w in enumerate(wit, 1)] or [f"      {BLANK}"]),
        "10. Brief facts of the case:",
        f"    {_facts(detail, ctx)}",
        "",
        *sho,
        "",
        RULE,
        "CHECK LIST",
        "",
        f"1. Date and place of occurrence            : {occ_date}, {_place(detail, ctx)}",
        f"2. Crime No., Sec. of law and name         : Cr.No. {c['crime_no']}, U/s {charge}, {_names(accused)}",
        f"3. Property seized (Details)               : {_seized(detail)}",
        "   Details of vehicle:",
    ]
    for v in vehicles:
        owner = ", ".join(x for x in (v.get("owner"), v.get("owner_address")) if x)
        lines += [
            f"      {_vehicle_text(v)}",
            f"      a) Owner of the vehicle & address       : {_val(owner)}",
            f"      b) Copy of \"C\" book certificate          : {BLANK}",
            f"      c) Copy of Driving License              : {BLANK}",
            f"      d) Identification of the driver with Photo : {BLANK}",
        ]
    lines += [
        "4. Name of the accused and address         :",
        *_numbered_accused(accused),
        f"5. Name of the detecting Officer           : {officer or (ctx.get('detected_by') or BLANK)}",
        f"   Investigation Officer                   : {investigator}",
        "6. Date of samples sent to Chemical Examiner for analysis : "
        + (lab_sent or f"Samples to be sent to Chemical Examiner, {_val(ctx.get('lab'))}."),
        f"7. Date of receipt of Analysis report from C.E. : {_val(_event_date(detail, 'lab_report'))}",
        f"8. Result of samples                       : {BLANK}",
        "9. Submission of records / Documents       : 1) Special report, 2) F.I.R., 3) Case Diary, 4) Property form, "
        "5) Certificate.",
        "10. Name of the witness and address        :",
        *([f"      {i}) {w}" for i, w in enumerate(wit, 1)] or [f"      {BLANK}"]),
        f"11. Date of filing of charge sheet, C.C.No. & Name of the court : {_val(_event_date(detail, 'charge_sheet'))}",
        "",
        *sho,
        "",
        RULE,
        "CERTIFICATE",
        "(Certificate to be issued by the Investigating Officer)",
        "",
        f"The case property listed below involved in the case i.e. Crime No. {c['crime_no']} of P&E Station, {place} is "
        "not produced before any other Court.",
        "",
        "Particulars of Property:",
        *[f"   {i}) {x}" for i, x in enumerate([s["text"] for s in detail["seizures"]]
                                              + [_vehicle_text(v) for v in vehicles], 1)],
        "",
        "The above property is now being produced herewith before the Dy. Commissioner of Prohibition & Excise, "
        f"{ctx['district']} District, as required under Section {under_short}.",
        "",
        *sho,
        "",
        RULE,
        "From                                                        To",
        "Station House Officer,                                      The Deputy Commissioner,",
        "Prohibition & Excise Station,                               Prohibition & Excise,",
        f"{place + '.':<60}{ctx['district']} District.",
        "",
        "Sir,",
        "",
        f"Sub:- Prohibition & Excise Station - {place} - Seized {_seized(detail)} - along with {vtext} in Cr.No. "
        f"{c['crime_no']}, Dated: {reg:%d-%m-%Y} - certain confiscation Proposals - Submitted - Regarding.",
        "",
        "                                        * * *",
        "",
        "I invite kind attention to the subject and reference cited and submit herewith the confiscation Proposals of "
        f"{vtext} pertaining to Cr.No: {c['crime_no']} for taking further action.",
        "",
        *sho,
        "",
        "Encl: Confiscation Proposals",
    ]
    return "\n".join(lines)


def destruction_proposal(station: str, district: str, material: str, unit: str, rows: list[dict],
                         date_from: date | None, date_to: date | None) -> str:
    """Proposal to the Deputy Commissioner to confiscate and destroy what was seized in the cases of a
    period, with the statement of cases, the certificate and the order, in the department's format.

    Each row: crime_no, date, charge, seized (text), quantity, sample_ml (None when not recorded)."""
    place = _station_place(station)
    period = (date_from.strftime("%d-%m-%Y") if date_from else BLANK) + " to " + (
        date_to.strftime("%d-%m-%Y") if date_to else BLANK)
    n = len(rows)
    total = sum(r["quantity"] or 0 for r in rows)
    known = all(r.get("sample_ml") is not None for r in rows) and bool(rows)
    samples_l = sum((r.get("sample_ml") or 0) for r in rows) / 1000 if known else None
    u = "Ltrs" if unit == "L" else "Kgs"
    fmt = lambda x: f"{x:,.3f}".rstrip("0").rstrip(".")  # noqa: E731
    sho = ["                                                            Station House Officer",
           "                                                            Prohibition & Excise",
           f"                                                            {place} Station"]
    lines = [
        "PROHIBITION AND EXCISE DEPARTMENT",
        "",
        "From                                                        To",
        "Station House Officer                                       The Deputy Commissioner",
        "Prohibition & Excise                                        Prohibition & Excise",
        f"{place + ' Station':<60}{district}",
        "",
        "Sir,",
        "",
        f"Sub: PROHIBITION & EXCISE - {district.upper()} DISTRICT - {place} Station - {material} Cases - Confiscation "
        f"Proposals of {material} in ({n}) Cases for the period from {period} - Certain Proposals submitted - Request "
        "for issue of Confiscation and Destruction Orders - Reg.",
        "",
        f"Ref: {BLANK}",
        "",
        "                                        ***",
        "",
        f"I invite kind attention to the subject and references cited. I submit that ({n}) {material} Cases were booked "
        f"in this Station limits for the period from {period}. I submit herewith the Confiscation Proposals for the "
        f"above said {material} Cases along with connected Case files. In this connection, I herewith submit a "
        f"separate statement regarding the particulars of case wise contraband ({material}) seized in chargeable "
        f"cases involved in ({n}) Cases and the total seized contraband is ({fmt(total)} {u}) of {material}.",
        "",
        f"Hence, I request the Deputy Commissioner, Prohibition & Excise, {district}, to confiscate the above seized "
        "property and destruction orders may please be issued.",
        "",
        "Encl: 1. FIR Copy                                           Yours faithfully",
        "      2. Spl Report",
        "      3. C.D",
        "      4. Chemical Analysis Report",
        *sho,
        f"Copy submitted to the DPEO, {district} for information.",
        "",
        RULE,
        f"Statement Showing the Particulars of {material} seized in PROHIBITION & EXCISE Station {place} for the "
        f"Period from {period}",
        "",
        f"Sl.No. | Cr.No. & Date | Section of Law | Quantity of seized {material} in {u} | Samples drawn in ml | "
        f"Remaining Quantity of {material} in {u}",
    ]
    for i, r in enumerate(rows, 1):
        ml = r.get("sample_ml")
        remaining = fmt(r["quantity"] - ml / 1000) if (ml is not None and unit == "L") else BLANK
        lines.append(f"{i} | {r['crime_no']} Dt: {r['date']:%d.%m.%Y} | {r['charge'] or BLANK} | {r['seized']} | "
                     f"{fmt(ml) + ' ml' if ml is not None else BLANK} | {remaining}")
    if not rows:
        lines.append("[No case of this kind in the period.]")
    lines += [
        f"Total | | | {fmt(total)} {u} | {fmt(samples_l) + ' Ltrs' if known else BLANK} | "
        f"{fmt(total - samples_l) + ' ' + u if (known and unit == 'L') else BLANK}",
        "",
        f"Total {material} Seized   : {fmt(total)} {u}",
        f"Samples drawn            : {fmt(samples_l) + ' Ltrs' if known else BLANK}",
        f"Remaining {material}      : {fmt(total - samples_l) + ' ' + u if (known and unit == 'L') else BLANK}",
    ]
    if rows and not known:
        lines.append("[The sample drawn is not recorded for every case, so those columns are left for the officer.]")
    lines += [
        "",
        RULE,
        "CERTIFICATE",
        "",
        "Certified that the Property in the above cases have not been produced before any Court by me earlier, and "
        f"now produced before the Deputy Commissioner of Prohibition & Excise, {district}.",
        "",
        *sho,
        "",
        RULE,
        "ORDER",
        "",
        f"The Property / Contraband produced before me for Confiscation is herewith returned to the SHO, {place} P&E "
        "Station for safe custody till final disposal of the same.",
        "",
        f"Station: {BLANK}                                             Dy. Commr. of Prohibition & Excise,",
        f"Dt: {BLANK}                                                  {district} Dist.",
    ]
    return "\n".join(lines)


def draft_special_report(detail: dict, sections: list[dict], ctx: dict) -> str:
    """The detecting officer's report of the detection, which the station registers as the FIR.
    The department's remand report and charge sheet both name it; its format was not supplied."""
    c = detail["case"]
    place = _station_place(c["station"])
    occ = ctx.get("occurrence") or {}
    reg = c["registered_on"]
    occ_date = occ.get("date") or f"{reg:%d-%m-%Y}"
    accused = detail["accused"]
    arrested = [a for a in accused if a.get("status") == "arrested"]
    props = _property_lines(detail, ctx)
    officer = _officer(ctx)
    lines = [
        OWN_LAYOUT_NOTE,
        "SPECIAL REPORT - DRAFT",
        "",
        "From                                                        To",
        f"{_val(ctx.get('complainant')):<60}The Station House Officer,",
        f"{_val(ctx.get('complainant_rank')):<60}Prohibition & Excise Station,",
        f"{'Prohibition & Excise Station, ' + place + '.':<60}{place}.",
        "",
        "Sir,",
        "",
        f"Sub:- Prohibition & Excise - {place} Station - Detection of a case of {_offence(detail)[1]} of "
        f"{_seized(detail)} on {occ_date} - Special Report submitted - Regarding.",
        "",
        "                                        * * *",
        "",
        _row("1. Date and time", _when(occ_date, occ.get("time"))),
        _row("2. Place of offence", _place(detail, ctx)),
        _row("3. Direction, distance", f"{_val(ctx.get('direction'))} from the P&E Station"),
        _row("4. Sections of law", charge_text(sections, ctx)),
        _row("5. Detected by", officer or ctx.get("detected_by")),
        "6. Accused:",
        *([f"   A{a['accused_no']}) {_accused_line(a)}{ACCUSED_TAG.get(a.get('status') or '', '')}" for a in accused]
          or [f"   {BLANK} [no accused is named in the record]"]),
        "7. Property seized:",
        *([f"   {i}) {x}" for i, x in enumerate(props, 1)] or [f"   {BLANK}"]),
        _row("8. Value of property", ctx.get("property_value")),
        "9. Mediators / witnesses present:",
        *([f"   {i}) {w}" for i, w in enumerate(_witnesses(ctx), 1)] or [f"   {BLANK}"]),
        "",
        "10. Facts of the detection:",
        _facts(detail, ctx),
        "",
        "The property was seized under the cover of a mediators' report drafted at the scene of offence, and the "
        f"sample bottle(s) and the remaining property were sealed and labelled. "
        + (f"The accused {_names(arrested)} {'was' if len(arrested) == 1 else 'were'} arrested after the grounds of "
           f"arrest were explained, and the arrest was intimated to the person named by the accused. "
           if arrested else "No accused could be arrested at the spot. ")
        + "I submit this report along with the mediators' report, the seized property"
        + (" and the arrested accused" if arrested else "") + " for registration of a case and further action.",
        "",
        "                                                            Yours faithfully,",
        "",
        f"                                                            {_val(ctx.get('complainant'))}",
        f"                                                            {_val(ctx.get('complainant_rank'))}",
        f"                                                            Prohibition & Excise Station, {place}.",
        "",
        "Encl: 1. Mediators' report",
        "      2. Seized property with sample bottle(s)",
        "",
        RULE,
        "ENDORSEMENT OF THE STATION HOUSE OFFICER",
        "",
        f"Received on {reg:%d-%m-%Y} at {_val(occ.get('info_time'))} and registered as a case in Cr.No. {c['crime_no']} "
        f"U/s {charge_text(sections, ctx)} of this Station. General Diary entry No. {_val((ctx.get('gd') or {}).get('entry_no'))}.",
        "",
        "                                                            Station House Officer,",
        f"                                                            Proh. & Excise Station, {place}.",
    ]
    return "\n".join(lines)


def draft_arrest_card(detail: dict, a: dict, sections: list[dict], ctx: dict) -> str:
    """Particulars of one arrest on a single sheet. The department's remand report lists an
    "Arrest Card" as an enclosure; its format was not supplied. Only what the record holds is
    filled, and no provision of law is cited beyond those on the department's own arrest forms."""
    c = detail["case"]
    place = _station_place(c["station"])
    rel = a.get("relative") or {}
    io = ctx.get("io") or {}
    if a.get("status") != "arrested":
        raise ValueError(f"A{a['accused_no']} is not recorded as arrested, so there is no arrest card to prepare")
    prior = [lc for lc in detail.get("linked_cases", [])
             if a.get("person_id") and any(v.get("person_id") == a["person_id"] for v in lc["via"])][:10]
    lines = _old_law_note(detail, "sections 50 and 50-A Cr.P.C")
    lines += [
        OWN_LAYOUT_NOTE,
        "ARREST CARD - DRAFT",
        "",
        f"{'P&E Station: ' + place:<60}District: {c['district']}",
        f"{'Cr. No.: ' + str(c['crime_no']):<60}Date of registration: {c['registered_on']:%d-%m-%Y}",
        _row("Sections of law", charge_text(sections, ctx)),
        "",
        "A. THE ARRESTED PERSON",
        _row("   Accused S.No", f"A-{a['accused_no']}"),
        _row("   Name", a["display_name"] + (f" @ {a['alias']}" if a.get("alias") else "")),
        _pair("Father / Husband", a.get("father"), "Gender", a.get("gender")),
        _pair("Age", a.get("age"), "Date of Birth", a.get("dob")),
        _pair("Occupation", a.get("occupation"), "Nationality", a.get("nationality")),
        _pair("Religion", a.get("religion"), "Caste", a.get("caste")),
        _row("   Identification Marks", a.get("marks")),
        _row("   Address", _home(a)),
        _pair("Mobile", a.get("phone"), "Aadhaar No", None),
        "",
        "B. THE ARREST",
        _row("   Date and time of arrest", _when(a.get("arrested_on"), a.get("arrested_time"))),
        _row("   Place of arrest", a.get("arrested_place")),
        _row("   Arrested by", _officer(ctx)),
        _row("   Investigating Officer", ", ".join(x for x in (io.get("name"), io.get("rank")) if x) or None),
        _row("   Offence, in brief", f"{_offence(detail)[1]} of {_seized(detail)}"),
        "",
        "C. SAFEGUARDS",
        _row("   Grounds informed", f"{BLANK} (Yes / No), in {BLANK} language  [s.47(1) BNSS form]"),
        _row("   Person informed", ", ".join(x for x in (rel.get("name"), rel.get("relation") and f"({rel['relation']})") if x) or None),
        _row("   Their phone", rel.get("phone")),
        _row("   Informed on", f"{BLANK}  [s.48(1) BNSS form]"),
        _row("   Injuries / condition", None),
        _row("   Medical examination", f"by Dr. {BLANK}, {BLANK} Hospital, on {BLANK} at {BLANK}"),
        _row("   Articles on person", None),
        "",
        "D. PRODUCTION",
        _row("   Produced before", ctx.get("court")),
        _row("   Produced on", _when(_event_date(detail, "remand"), None)),
        _row("   Result", f"{BLANK}  (remanded till {BLANK} / released on bail / other)"),
        "",
        "E. PREVIOUS CASES KNOWN TO u-FIR",
        *([f"   {lc['crime_key']} ({lc['date']})" for lc in prior] + ["   [From u-FIR's records. Verify before use.]"]
          if prior else [f"   {BLANK}  [none found in the records, or the name is masked in the data]"]),
        "",
        "Signature / thumb impression of the arrested person          Signature of the witness",
        "",
        "",
        "                                                            Signature of the Arresting Officer",
        "                                                            (Name & Designation)",
        f"                                                            Proh. & Excise Station, {place}.",
    ]
    return "\n".join(lines)


CASE_FORMS = {"fir": draft_fir, "case_diary": draft_case_diary, "remand_report": draft_remand_report,
              "lab_letter": draft_lab_letter, "chargesheet": draft_chargesheet,
              "vehicle_confiscation": draft_vehicle_confiscation, "special_report": draft_special_report}


def build(kind: str, detail: dict, sections: list[dict], ctx: dict, accused_no: int | None = None) -> str:
    """Text of one official-format draft. Per-accused forms need an accused on the case."""
    if kind in CASE_FORMS:
        return CASE_FORMS[kind](detail, sections, ctx)
    accused = detail["accused"]
    if not accused:
        raise ValueError("This case has no accused on record")
    a = next((x for x in accused if x["accused_no"] == accused_no), None) if accused_no else accused[0]
    if a is None:
        raise ValueError(f"No accused A{accused_no} on this case")
    return {"notice_35_3": draft_notice_35_3, "arrest_grounds": draft_arrest_grounds,
            "arrest_intimation": draft_arrest_intimation, "arrest_card": draft_arrest_card}[kind](detail, a, sections, ctx)
