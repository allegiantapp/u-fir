"""What the assistant can look up: a fixed set of read-only questions over the records.

The assistant never writes its own database query. A question becomes one of these look-ups with
plain filters (a station, a section, a village, a period). Each look-up turns the words into the
records' own names, applies the officer's scope, and reads through the same code as the Reports
screen, so the chat and the screen always give the same figure. The offline rules and an AI model
use the same look-ups: the model only chooses which one and fills in the filters.

When a word does not match the records (a station that is not in the officer's scope, a village
spelt two ways), the look-up says so and lists the choices instead of guessing.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import date, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ufir import datasets, reports
from ufir.auth import case_scope, dataset_of, station_scope
from ufir.db.models import Case, CaseEvent, District, Draft, Mandal, Station, User, Village
from ufir.legal import catalogue, lookup

ACT_WORDS = {"APPA1995": ("prohibition", "appa", "ap prohibition"), "APEA1968": ("excise", "apea", "ap excise"),
             "NDPS1985": ("ndps", "narcotic")}
# Everyday words for the kinds of crime in the department's register.
NATURE_WORDS = [("id liquor", "Illicitly Distilled - Liquor"), ("illicitly distilled", "Illicitly Distilled - Liquor"),
                ("illicit liquor", "Illicitly Distilled - Liquor"), ("arrack", "Illicitly Distilled - Liquor"),
                ("sara", "Illicitly Distilled - Liquor"), ("jaggery wash", "Fermented Jaggery Wash"),
                ("fj wash", "Fermented Jaggery Wash"), ("wash", "Fermented Jaggery Wash"),
                ("public consumption", "Public Consumption"), ("drinking in public", "Public Consumption"),
                ("non-duty paid", "Non-Duty Paid - Liquor"), ("non duty paid", "Non-Duty Paid - Liquor"),
                ("ndpl", "Non-Duty Paid - Liquor"), ("duty paid", "Duty Paid - Liquor"), ("ganja", "Dry Ganja"),
                ("black jaggery", "Black Jaggery")]
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}
MONTHS.update({k[:3]: v for k, v in list(MONTHS.items())})
MONTHS["sept"] = 9
SOURCE = "Counted from the register with the same rule as the Reports screen"


def squash(t: str) -> str:
    return re.sub(r"[\s\-_.,()\[\]]", "", (t or "").lower())


def short_station(name: str) -> str:
    return name.split(", ")[-1]


class NotUnderstood(ValueError):
    """A filter word that does not match the records. Carries the choices to offer."""

    def __init__(self, message: str, choices: list[str] | None = None):
        super().__init__(message)
        self.choices = choices or []


# --- Turning words into the records' names ---------------------------------------------------------


def stations_in_scope(s: Session, user: User) -> list[Station]:
    return list(s.scalars(select(Station).where(station_scope(user, Station.id), Station.dataset == dataset_of(user))
                          .order_by(Station.name)))


def resolve_station(s: Session, user: User, text: str) -> Station:
    sts = stations_in_scope(s, user)
    t = squash(re.sub(r"\b(station|p\s*&\s*e|ps|prohibition|excise)\b", " ", text.lower()))
    exact = [st for st in sts if st.id.lower() == text.lower().strip() or squash(short_station(st.name)) == t]
    hits = exact or [st for st in sts if t and len(t) >= 4 and (t in squash(short_station(st.name))
                                                                  or squash(short_station(st.name)) in t)]
    if len(hits) == 1:
        return hits[0]
    names = [short_station(st.name) for st in (hits or sts)]
    raise NotUnderstood(f"'{text.strip().title()}' matches more than one station" if hits
                        else f"'{text.strip()}' is not a station you can see", names)


def resolve_district(s: Session, user: User, text: str) -> District:
    dids = {st.district_id for st in stations_in_scope(s, user)}
    ds = list(s.scalars(select(District).where(District.id.in_(dids))))
    t = squash(text.replace("district", ""))
    hits = [d for d in ds if squash(d.name_en) == t or d.id.lower() == text.lower().strip()] or \
           [d for d in ds if t and (t in squash(d.name_en) or squash(d.name_en) in t)]
    if len(hits) == 1:
        return hits[0]
    raise NotUnderstood(f"'{text}' is not a district you can see", [d.name_en for d in ds])


def villages_in_scope(s: Session, user: User) -> list[tuple[Village, str]]:
    """Villages that have at least one case the officer may see, with their mandal's name."""
    ids = select(Case.village_id).where(case_scope(user), Case.village_id.is_not(None)).distinct()
    rows = s.execute(select(Village, Mandal.name_en).join(Mandal, Mandal.id == Village.mandal_id)
                     .where(Village.id.in_(ids))).all()
    return [(v, m) for v, m in rows]


def resolve_village(s: Session, user: User, text: str) -> Village:
    t = squash(re.sub(r"\b(village|gramam|the)\b", " ", text.lower()))
    rows = villages_in_scope(s, user)
    exact = [(v, m) for v, m in rows if squash(v.name_en) == t or t in {squash(a) for a in (v.alt_names or [])}
             or (v.name_te and v.name_te in text)]
    hits = exact or [(v, m) for v, m in rows if len(t) >= 5 and t in squash(v.name_en)]
    if len(hits) == 1:
        return hits[0][0]
    if hits:
        raise NotUnderstood(f"More than one village matches '{text}'", [f"{v.name_en} ({m} mandal)" for v, m in hits[:10]])
    raise NotUnderstood(f"No village called '{text}' has a case you can see")


def resolve_mandal(s: Session, user: User, text: str) -> Mandal:
    t = squash(text.replace("mandal", ""))
    mids = {v.mandal_id for v, _ in villages_in_scope(s, user)}
    ms = list(s.scalars(select(Mandal).where(Mandal.id.in_(mids))))
    hits = [m for m in ms if squash(m.name_en) == t] or [m for m in ms if len(t) >= 5 and t in squash(m.name_en)]
    if len(hits) == 1:
        return hits[0]
    raise NotUnderstood(f"'{text}' is not one mandal with cases you can see", sorted(m.name_en for m in (hits or ms))[:20])


def resolve_nature(s: Session, user: User, text: str) -> str:
    natures = [n["id"] for n in reports.options(s, user)["natures"]]
    t = squash(text)
    for n in natures:
        if squash(n) == t:
            return n
    for word, n in NATURE_WORDS:
        if word in text.lower() and n in natures:
            return n
    hits = [n for n in natures if t and t in squash(n)]
    if len(hits) == 1:
        return hits[0]
    raise NotUnderstood(f"'{text}' is not a kind of crime in the register", natures[:12])


def act_of(text: str | None) -> str | None:
    tl = (text or "").lower()
    if tl.upper() in ACT_WORDS:
        return tl.upper()
    return next((a for a, words in ACT_WORDS.items() if any(w in tl for w in words)), None)


def _as_written(hits: list, sec: str, section_of) -> list:
    """'8-B' and '8(b)' squash alike; when the officer's own spelling matches exactly one, that is the one."""
    if len(hits) < 2:
        return hits
    tight = lambda x: re.sub(r"\s+", "", x).lower()  # noqa: E731
    # As the register is read (ufir.dept): a capital letter, '8B' or '8 (B)', is the lettered section 8-B;
    # a small letter in brackets, '8(b)', is a clause of section 8.
    m = re.fullmatch(r"(\d{1,3})\s*(?:\(\s*([A-Z])\s*\)|([A-Z]))", sec.strip())
    want = f"{m.group(1)}-{m.group(2) or m.group(3)}" if m else sec
    exact = [h for h in hits if tight(section_of(h)) == tight(want)]
    return exact if len(exact) == 1 else hits


def _several(sec: str, acts: set) -> str:
    return f"Section {sec} is in more than one Act" if len(acts) > 1 else f"'{sec}' could be more than one section"


def resolve_section(s: Session, user: User, section: str, act: str | None) -> tuple[str, str]:
    """A section as written ('7B', '8-B', '34 (a)') -> the (act, section) used in the register."""
    sec = re.sub(r"^(section|sec\.?|u/s\.?)\s*", "", section.strip(), flags=re.I)
    act_id = act_of(act) or act_of(section)
    have = reports.options(s, user)["sections"]
    hits = [x for x in have if squash(x["section"]) == squash(sec) and (not act_id or x["act_id"] == act_id)]
    hits = _as_written(hits, sec, lambda x: x["section"])
    if len(hits) == 1:
        return hits[0]["act_id"], hits[0]["section"]
    if len(hits) > 1:
        raise NotUnderstood(_several(sec, {x["act_id"] for x in hits}), [x["label"] for x in hits])
    raise NotUnderstood(f"No case you can see is recorded under section {sec}"
                        + (f" of the {reports.ACT_NAMES.get(act_id, act_id)}" if act_id else ""))


def as_of(s: Session, user: User) -> date:
    """The day after the last register entry: 'this month' means the last month in the records."""
    return datasets.today_for(s, dataset_of(user))


def month_span(y: int, m: int) -> tuple[date, date]:
    nxt = date(y + (m == 12), 1 if m == 12 else m + 1, 1)
    return date(y, m, 1), nxt - timedelta(days=1)


def period(year: int | None = None, month: int | None = None, date_from: str | None = None,
           date_to: str | None = None) -> tuple[date | None, date | None]:
    if date_from or date_to:
        return (date.fromisoformat(date_from) if date_from else None, date.fromisoformat(date_to) if date_to else None)
    if year and month:
        return month_span(year, month)
    if year:
        return date(year, 1, 1), date(year, 12, 31)
    return None, None


def build_filters(s: Session, user: User, a: dict[str, Any]) -> tuple[reports.Filters, list[str]]:
    """Filter words -> the Reports screen's filters, and the same filters in plain words."""
    f, said = reports.Filters(), []
    if a.get("station"):
        st = resolve_station(s, user, a["station"])
        f.station_id = st.id
        said.append(f"{short_station(st.name)} station")
    if a.get("district"):
        d = resolve_district(s, user, a["district"])
        f.district_id = d.id
        said.append(f"{d.name_en} district")
    if a.get("mandal"):
        m = resolve_mandal(s, user, a["mandal"])
        f.mandal_id = m.id
        said.append(f"{m.name_en} mandal")
    if a.get("village"):
        v = resolve_village(s, user, a["village"])
        f.village_id = v.id
        said.append(f"{v.name_en} village")
    if a.get("kind_of_crime"):
        f.nature = resolve_nature(s, user, a["kind_of_crime"])
        said.append(f.nature)
    if a.get("section"):
        f.act_id, f.section = resolve_section(s, user, a["section"], a.get("act"))
        said.append(f"section {f.section} of the {reports.ACT_NAMES.get(f.act_id, f.act_id)}")
    elif a.get("act"):
        f.act_id = act_of(a["act"])
        if not f.act_id:
            raise NotUnderstood(f"'{a['act']}' is not an Act in the register",
                                ["AP Prohibition Act, 1995", "AP Excise Act, 1968", "NDPS Act, 1985"])
        said.append(reports.ACT_NAMES.get(f.act_id, f.act_id))
    f.date_from, f.date_to = period(a.get("year"), a.get("month"), a.get("date_from"), a.get("date_to"))
    if f.date_from or f.date_to:
        said.append(describe_period(f.date_from, f.date_to))
    if a.get("include_entered"):
        f.include_entered = True
        said.append("including cases finalised in u-FIR")
    return f, said


def describe_period(a: date | None, b: date | None) -> str:
    if a and b and a.day == 1 and (b + timedelta(days=1)).day == 1:
        if a.month == 1 and b.month == 12 and a.year == b.year:
            return str(a.year)
        if (a.year, a.month) == (b.year, b.month):
            return f"{a:%B %Y}"
        return f"{a:%B %Y} to {b:%B %Y}"
    return f"from {a:%d %b %Y}" * bool(a) + (" " if a and b else "") + f"to {b:%d %b %Y}" * bool(b)


# --- The look-ups -----------------------------------------------------------------------------------


def count_cases(s: Session, user: User, a: dict[str, Any]) -> dict:
    f, said = build_filters(s, user, a)
    t = reports.summary(s, user, f, "station")["totals"]
    return {"cases": t["cases"], "accused": t["accused"], "arrested": t["arrested"],
            "to_be_arrested": t["to_be_arrested"], "litres": t["litres"], "kgs": t["kgs"], "vehicles": t["vehicles"],
            "filters": said or ["all cases you can see"], "as_of": str(as_of(s, user)), "source": SOURCE}


def breakdown(s: Session, user: User, a: dict[str, Any]) -> dict:
    by = a.get("group_by") or "station"
    if by not in reports.GROUPS:
        raise NotUnderstood(f"Cannot count by '{by}'", list(reports.GROUPS))
    f, said = build_filters(s, user, a)
    out = reports.summary(s, user, f, by)
    top = int(a.get("top") or 10)
    rows = out["rows"] if by in ("month", "year") else out["rows"][:top]
    return {"group_by": reports.GROUPS[by], "rows": [{"name": short_station(r["label"]) if by == "station" else r["label"], "cases": r["cases"], "litres": r["litres"],
                                                      "to_be_arrested": r["to_be_arrested"]} for r in rows],
            "groups_in_all": len(out["rows"]), "total_cases": out["totals"]["cases"], "note": out["note"],
            "filters": said or ["all cases you can see"], "source": SOURCE}


def compare_periods(s: Session, user: User, a: dict[str, Any]) -> dict:
    base = {k: v for k, v in a.items() if k not in ("first_from", "first_to", "second_from", "second_to")}
    one = count_cases(s, user, {**base, "date_from": a["first_from"], "date_to": a["first_to"]})
    two = count_cases(s, user, {**base, "date_from": a["second_from"], "date_to": a["second_to"]})
    pa = describe_period(date.fromisoformat(a["first_from"]), date.fromisoformat(a["first_to"]))
    pb = describe_period(date.fromisoformat(a["second_from"]), date.fromisoformat(a["second_to"]))
    change = (None if not two["cases"] else round(100 * (one["cases"] - two["cases"]) / two["cases"]))
    return {"first": {"period": pa, "cases": one["cases"], "litres": one["litres"]},
            "second": {"period": pb, "cases": two["cases"], "litres": two["litres"]},
            "change_percent": change, "filters": [x for x in one["filters"] if x != pa] or ["all cases you can see"],
            "source": SOURCE}


def parse_crime_no(text: str) -> tuple[str, int, str | None] | None:
    """'3374/2025', 'Cr.No. 3374 of 2025', 'EG-PS02/3374/2025' -> ('3374', 2025, station or None)."""
    m = re.search(r"\b([A-Z]{2,4}-PS\d{2})/(\d{1,6})/(20\d\d)\b", text, re.I)
    if m:
        return m.group(2), int(m.group(3)), m.group(1).upper()
    m = re.search(r"(?<![\d/.-])(\d{1,6})\s*(?:/|\bof\b)\s*(20\d\d)(?![\d/])", text, re.I)
    return (m.group(1), int(m.group(2)), None) if m else None


def find_case(s: Session, user: User, a: dict[str, Any]) -> dict:
    p = parse_crime_no(a.get("crime_no") or "")
    if not p:
        raise NotUnderstood("Give the crime number with its year, for example 3374/2025")
    no, year, st_id = p
    q = select(Case).where(case_scope(user), Case.crime_no == no, Case.year == year)
    if st_id:
        q = q.where(Case.station_id == st_id)
    elif a.get("station"):
        q = q.where(Case.station_id == resolve_station(s, user, a["station"]).id)
    found = list(s.scalars(q))
    if not found:
        return {"error": f"No case {no}/{year} among the cases you can see"}
    if len(found) > 1:
        names = dict(s.execute(select(Station.id, Station.name)).all())
        raise NotUnderstood(f"Crime number {no}/{year} is used at more than one station",
                            [short_station(names[c.station_id]) for c in found])
    return case_facts(s, user, found[0])


def case_facts(s: Session, user: User, c: Case) -> dict:
    from ufir.casefile import case_detail

    d = case_detail(s, c, user)
    k = d["case"]
    from ufir.forms import FORM_KINDS

    kinds = {x.kind.split("/")[0] for x in s.scalars(select(Draft).where(Draft.case_id == c.id))} - {"summary"}
    drafts = [label for k, (label, _) in FORM_KINDS.items() if k in kinds]
    return {
        "case_id": c.id, "crime_no": k["crime_no"], "crime_key": c.crime_key, "station": short_station(k["station"]),
        "district": k["district"], "date": k["registered_on"], "kind_of_crime": k["category_label"],
        "place": k["place_text"], "village": (k.get("village") or {}).get("name"),
        "sections_as_charged": k.get("charge_text") or k.get("sections_text"),
        "sections": [f"{x['section']} of {x['act']}: {x['title']}" for x in d["sections"] if x.get("title")],
        "accused": [{"no": f"A{x['accused_no']}" if x.get("accused_no") else None, "name": x.get("display_name"),
                     "status": x.get("status")} for x in d["accused"]],
        "accused_note": k.get("accused_note"),
        "seized": [x["text"] for x in d["seizures"]], "volumes": k.get("volumes"), "vehicles": k.get("vehicles_count"),
        "detected_by": k.get("detected_by"), "status": k.get("status"), "description_in_register": k.get("brief"),
        "recorded_after_registration": [f"{e.get('date')}: {e.get('label') or e.get('kind')}" for e in d["events"]],
        "documents_prepared": drafts, "entered_in_ufir": k["origin"] == "portal", "sample": k.get("sample"),
        "data": k["dataset"]["note"],
    }


def explain_section(s: Session, user: User, a: dict[str, Any]) -> dict:
    sec = re.sub(r"^(section|sec\.?|u/s\.?)\s*", "", (a.get("section") or "").strip(), flags=re.I)
    act_id = act_of(a.get("act")) or act_of(a.get("section"))
    by_key = catalogue()["by_key"]
    hits = [k for k in by_key if squash(k[1]) == squash(sec) and (not act_id or k[0] == act_id)]
    if not hits:  # a clause of a listed section, e.g. 34(1)(i) -> 34
        e = lookup(act_id, sec) if act_id else None
        hits = [(e["act_id"], e["section"])] if e else []
    if not hits:
        return {"error": f"Section {sec} is not in u-FIR's checked list of sections" +
                (f" of the {reports.ACT_NAMES.get(act_id, act_id)}" if act_id else "")}
    hits = _as_written(hits, sec, lambda k: k[1])
    if len(hits) > 1:
        raise NotUnderstood(_several(sec, {a_ for a_, _ in hits}),
                            [f"{s_} of {reports.ACT_NAMES.get(a_, a_)}" for a_, s_ in hits])
    e = by_key[hits[0]]
    out = {"section": e["section"], "act": catalogue()["acts"].get(e["act_id"], {}).get("name", e["act_id"]),
           "title": e.get("title"), "what_it_covers": e.get("summary"), "penalty": e.get("penalty"),
           "official_text": e.get("source_url"), "checked_against_official_text": str(e.get("verified")) == "True",
           "notes": (e.get("notes") or "")[:400] or None,
           "caution": "From u-FIR's list of sections, which the department's legal cell has not yet reviewed."}
    try:
        c = count_cases(s, user, {"section": e["section"], "act": e["act_id"]})
        out["cases_you_can_see_charged_under_it"] = c["cases"]
        b = breakdown(s, user, {"section": e["section"], "act": e["act_id"], "group_by": "charge", "top": 3})
        out["most_often_charged_as"] = [f"{r['name']} ({r['cases']} cases)" for r in b["rows"]]
    except NotUnderstood:
        out["cases_you_can_see_charged_under_it"] = 0
    return out


def pending_arrests(s: Session, user: User, a: dict[str, Any]) -> dict:
    f, said = build_filters(s, user, a)
    res = reports.pending_arrests(s, user, f, limit=5000)
    min_days = int(a.get("min_days") or 0)
    items = [i for i in res["items"] if (i["days_pending"] or 0) >= min_days]
    return {"accused_waiting": len(items), "all_waiting": res["total"], "min_days": min_days, "as_of": str(res["as_of"]),
            "filters": said or ["all cases you can see"],
            "oldest": [{"case_id": i["case_id"], "crime_no": i["crime_no"], "station": short_station(i["station"]),
                        "date": str(i["date"]), "days": i["days_pending"], "accused": f"A{i['accused_no']} {i['name']}"}
                       for i in items[: int(a.get("limit") or 10)]]}


def village_info(s: Session, user: User, a: dict[str, Any]) -> dict:
    v = resolve_village(s, user, a.get("village") or "")
    p = reports.village_profile(s, user, v.id)
    if not p:
        return {"error": f"{v.name_en} is not in your records"}
    last = p["recent_cases"][0] if p["recent_cases"] else None
    busy = sorted(p["monthly"], key=lambda m: -m["cases"])[:3]
    return {"village": p["name"], "mandal": p["mandal"], "district": p["district"], "cases": p["totals"]["cases"],
            "litres": p["totals"]["litres"], "accused": p["totals"]["accused"],
            "to_be_arrested": p["totals"]["to_be_arrested"],
            "kinds_of_crime": [f"{x['label']} ({x['cases']})" for x in p["by_nature"][:4]],
            "sections_as_charged": [f"{x['charge']} ({x['cases']})" for x in p["charges"][:3]],
            "detected_by": [f"{x['name']} ({x['cases']})" for x in p["detected_by"][:3]],
            "busiest_months": [f"{date.fromisoformat(m['month'] + '-01'):%b %Y} ({m['cases']})" for m in busy if m["cases"]],
            "last_case": {"case_id": last["case_id"], "crime_no": last["crime_no"], "date": str(last["date"]),
                          "kind": last["nature"]} if last else None,
            "forecast_next_month": ({"month": p["forecast"]["month"], "chance": p["forecast"]["score"],
                                     "band": p["forecast"]["band"],
                                     "reasons": [r.get("text", r) if isinstance(r, dict) else r
                                                 for r in (p["forecast"]["reasons"] or [])][:3]}
                                    if p["forecast"] else None),
            "kind_to_expect": ({"month": p["expected_kinds"]["month"],
                                "kinds": [f"{k['kind']} ({k['share']:.0%})" for k in p["expected_kinds"]["kinds"]],
                                "based_on": p["expected_kinds"]["based_on"],
                                "when_tested_first_choice_right": p["expected_kinds"]["tested_first_choice_right"]}
                               if p.get("expected_kinds") else None),
            "season_note": p["season_note"], "village_id": p["village_id"]}


def recent_cases(s: Session, user: User, a: dict[str, Any]) -> dict:
    f, said = build_filters(s, user, a)
    rows = s.execute(select(Case.id, Case.crime_key, Case.crime_no, Case.year, Case.registered_on,
                            Case.offence_category, Case.charge_text, Case.station_id)
                     .where(*reports.conditions(user, f)).order_by(Case.registered_on.desc(), Case.id.desc())
                     .limit(int(a.get("limit") or 10))).all()
    names = dict(s.execute(select(Station.id, Station.name)).all())
    return {"filters": said or ["all cases you can see"], "cases": [
        {"case_id": r.id, "crime_key": r.crime_key, "crime_no": f"{r.crime_no}/{r.year}", "date": str(r.registered_on),
         "kind": r.offence_category, "charge": r.charge_text, "station": short_station(names.get(r.station_id, ""))}
        for r in rows]}


def followup_counts(s: Session, user: User) -> dict:
    """What has been recorded after registration (arrests, charge sheets, lab reports...)."""
    rows = s.execute(select(CaseEvent.kind, func.count()).join(Case, Case.id == CaseEvent.case_id)
                     .where(case_scope(user)).group_by(CaseEvent.kind)).all()
    return {"recorded_after_registration": dict(Counter({k: n for k, n in rows})),
            "note": "The department's register has no history after the FIR; only what officers record in u-FIR is here."}
