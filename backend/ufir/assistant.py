"""Role-aware assistant for officers ("Ask u-FIR").

Every answer comes from a fixed set of read-only look-ups (`ufir.chat_tools` and the sample-data
tools below). Each look-up reads through the officer's data scope, so neither the rules nor a model
ever see records the officer may not see, and counts use the same rule as the Reports screen.

Two ways of choosing the look-up:
- offline (the default, free): fixed rules read the question and pick the look-up and filters;
- with a language model (Claude, or a model on the department's machines): the model reads the
  question, in English or Telugu, chooses the look-ups and writes the reply from their results.

The reply says which of the two answered. Every question, the look-ups used and the answer are
recorded in the audit trail.
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ufir import audit, chat_tools, datasets, reports
from ufir.auth import ROLES, can, case_scope, dataset_of
from ufir.casefile import case_detail, category_label, person_risk
from ufir.chat_tools import MONTHS, NotUnderstood, short_station, squash
from ufir.db.models import Case, Person, PersonMention, RiskScore, Station, User, Village
from ufir.llm import ToolSpec, get_provider
from ufir.search import hotspots, scoped_person_ids, search

TODAY = datasets.SAMPLE_END  # end of the sample data (kept for older imports)


def today_of(s: Session, user: User) -> date:
    return datasets.today_for(s, dataset_of(user))


# --- Tools (all scoped to the user) --------------------------------------------------------------


def _person_profile(s: Session, user: User, person_id: int) -> dict:
    allowed = set(s.scalars(scoped_person_ids(s, user)))
    if person_id not in allowed:
        return {"error": "Person not found in your jurisdiction"}
    p = s.get(Person, person_id)
    cases = s.execute(select(Case.id, Case.crime_key, Case.registered_on, Case.offence_category)
                      .join(PersonMention, PersonMention.case_id == Case.id)
                      .where(PersonMention.person_id == person_id, case_scope(user)).distinct()
                      .order_by(Case.registered_on)).all()
    v = s.get(Village, p.village_id) if p.village_id else None
    return {"person_id": p.id, "name": p.display_name, "father": p.father_name, "birth_year": p.birth_year,
            "village": v.name_en if v else None, "aliases": (p.aliases or [])[:8],
            "cases_visible_to_you": [{"case_id": c[0], "crime_key": c[1], "date": str(c[2]),
                                      "offence": category_label(c[3])} for c in cases],
            "total_cases_on_record": p.case_count, "network_id": p.network_id,
            "risk": person_risk(s, p.id) if can(user, "view_risk") else "not available for your role"}


DATA_TOOLS = {"count_cases": chat_tools.count_cases, "breakdown": chat_tools.breakdown,
              "compare_periods": chat_tools.compare_periods, "find_case": chat_tools.find_case,
              "explain_section": chat_tools.explain_section, "pending_arrests": chat_tools.pending_arrests,
              "village_info": chat_tools.village_info, "recent_cases": chat_tools.recent_cases}


def _checked(name: str, args: dict[str, Any] | None) -> dict[str, Any]:
    """A tool's input as the code expects it. Tools with optional properties are sent without strict mode,
    so the model may leave a filter out, send it as null, or write a number as text ("2026")."""
    props = next((t.input_schema["properties"] for t in TOOLS if t.name == name), {})
    out = {}
    for k, v in (args or {}).items():
        if v in (None, ""):
            continue
        if props.get(k, {}).get("type") == "integer" and isinstance(v, str):
            v = v.strip()
            if not v.lstrip("-").isdigit():
                raise ValueError(f"'{k}' must be a whole number, not '{v}'")
            v = int(v)
        out[k] = v
    return out


def tool_impl(s: Session, user: User, name: str, args: dict[str, Any]) -> Any:
    args = _checked(name, args)
    if name in DATA_TOOLS:
        try:
            return DATA_TOOLS[name](s, user, args)
        except NotUnderstood as e:
            return {"error": str(e), "choices": e.choices}
    if name == "search_records":
        return search(s, user, args["query"])
    if name == "get_case":
        c = s.get(Case, int(args["case_id"]))
        if not c or not s.scalar(select(Case.id).where(Case.id == c.id, case_scope(user))):
            return {"error": "Case not found in your jurisdiction"}
        if c.dataset == "dept":
            return chat_tools.case_facts(s, user, c)
        d = case_detail(s, c, user)
        for doc in d["documents"]:
            doc.pop("highlights", None)
            doc["text"] = doc["text"][:1500]
        return d
    if name == "get_person":
        return _person_profile(s, user, int(args["person_id"]))
    if name == "list_repeat_offenders":
        q = (select(Person.id, Person.display_name, Person.case_count, Person.network_id, Person.village_id)
             .where(Person.id.in_(scoped_person_ids(s, user)), Person.case_count >= int(args.get("min_cases") or 2))
             .order_by(Person.case_count.desc()))
        village = _clean_place(args.get("village") or "")
        if village:
            vids = {v.id for v in s.scalars(select(Village))
                    if village in v.name_en.lower() or (v.name_te and village in v.name_te)}
            q = q.where(Person.village_id.in_(vids))
        rows = s.execute(q.limit(int(args.get("limit") or 10))).all()
        return [{"person_id": r[0], "name": r[1], "cases": r[2], "network_id": r[3]} for r in rows]
    if name == "list_networks":
        rows = s.execute(select(Person.network_id, func.count(), func.sum(Person.case_count))
                         .where(Person.network_id.is_not(None), Person.id.in_(scoped_person_ids(s, user)))
                         .group_by(Person.network_id).order_by(func.count().desc()).limit(15)).all()
        return [{"network_id": r[0], "members_visible": r[1], "cases": r[2]} for r in rows]
    if name == "hotspots":
        months = int(args.get("months") or 6)
        end = today_of(s, user)
        hs = hotspots(s, user, end - timedelta(days=30 * months), end, args.get("category"))[:10]
        return [{k: h[k] for k in ("name", "mandal", "cases", "previous", "emerging")} for h in hs]
    if name == "village_forecast":
        res = reports.villages(s, user, sort="forecast", limit=int(args.get("limit") or 10))
        return {"month": res["forecast_month"], "villages": [
            {k: v[k] for k in ("village_id", "name", "mandal", "forecast", "cases_last_12_months", "expected_kind")}
            for v in res["items"] if v["forecast"] is not None]}
    if name == "high_risk_people":
        if not can(user, "view_risk"):
            return {"error": "Risk scores are not available for your role"}
        allowed = set(s.scalars(scoped_person_ids(s, user)))
        rows = s.execute(select(RiskScore).where(RiskScore.entity_type == "person")
                         .order_by(RiskScore.score.desc()).limit(400)).scalars()
        out = []
        for r in rows:
            if int(r.entity_id) in allowed:
                p = s.get(Person, int(r.entity_id))
                out.append({"person_id": p.id, "name": p.display_name, "score": r.score,
                            "reasons": [x["text"] for x in (r.reasons or [])]})
            if len(out) >= int(args.get("limit") or 10):
                break
        return out
    raise ValueError(f"unknown tool {name}")


def _clean_place(text: str) -> str:
    """'Tarlakota village' or 'తర్లకోట గ్రామంలో' -> the bare place name."""
    t = re.sub(r"\b(village|mandal|area|the)\b", " ", text.lower())
    t = re.sub(r"(గ్రామంలో|గ్రామం|ఊరిలో|ఊరు|లో)(?=\s|$)", " ", t)
    return " ".join(t.split())


# Telugu keywords mapped to the English intents that offline mode understands.
TELUGU_INTENTS = [
    (("పునరావృత", "మళ్లీ మళ్లీ", "పదే పదే"), "repeat offenders"),
    (("నెట్‌వర్క్", "నెట్వర్క్", "ముఠా"), "network"),
    (("హాట్‌స్పాట్", "హాట్స్పాట్", "ఎక్కడ ఎక్కువ"), "hotspot"),
    (("రిస్క్", "ప్రమాద"), "high risk"),
    (("అరెస్టు కాని", "పరారీ"), "to be arrested"),
    (("ఎన్ని కేసులు",), "how many"),
]


def _telugu_to_intent(s: Session, q: str) -> str | None:
    for words, intent in TELUGU_INTENTS:
        if any(w in q for w in words):
            if intent == "repeat offenders":
                place = next((v.name_en for v in s.scalars(select(Village)) if v.name_te and v.name_te in q), None)
                return f"repeat offenders in {place}" if place else intent
            year = re.search(r"20\d\d", q)
            return f"how many cases in {year.group(0)}" if intent == "how many" and year else intent
    return None


# --- Tool descriptions for a language model -------------------------------------------------------


# Optional filters are plain properties left out of "required". The API limits strict tool schemas to 24
# optional and 16 union-typed parameters in all, so a tool with optional properties is sent without strict
# mode (see ClaudeProvider.run_tools), and tool_impl checks what comes in. Tools whose every property is
# required stay strict.
_OPTIONAL = "x-ufir-optional"


def _obj(props: dict) -> dict:
    """Tool schema: properties made with _opt are optional, every other one is required."""
    clean = {k: {kk: vv for kk, vv in v.items() if kk != _OPTIONAL} for k, v in props.items()}
    return {"type": "object", "properties": clean, "required": [k for k, v in props.items() if not v.get(_OPTIONAL)],
            "additionalProperties": False}


def _opt(kind: str, desc: str, **extra) -> dict:
    return {"type": kind, "description": desc, _OPTIONAL: True, **extra}


FILTERS = {
    "station": _opt("string", "Station name as the officer says it, e.g. 'Korukonda'. Null for all stations in scope."),
    "district": _opt("string", "District name, e.g. 'East Godavari'."),
    "mandal": _opt("string", "Mandal name."),
    "village": _opt("string", "Village name."),
    "kind_of_crime": _opt("string", "Kind of crime as in the register, e.g. 'Illicitly Distilled - Liquor', "
                                    "'Fermented Jaggery Wash', 'Duty Paid - Liquor', 'Public Consumption', 'ganja'."),
    "act": _opt("string", "'Prohibition', 'Excise' or 'NDPS'."),
    "section": _opt("string", "Section as written, e.g. '7-B', '8(e)', '34(a)'."),
    "year": _opt("integer", "Calendar year."),
    "month": _opt("integer", "Month number 1-12 (with year)."),
    "date_from": _opt("string", "First day, YYYY-MM-DD."),
    "date_to": _opt("string", "Last day, YYYY-MM-DD."),
}
GROUP_ENUM = ["station", "district", "nature", "act", "section", "charge", "month", "year", "detected_by", "mandal",
              "village"]
CATEGORY_ENUM = ["illicit_distillation", "id_liquor_transport", "fermented_wash", "ndpl_transport", "belt_shop", "ganja"]
TOOLS = [
    ToolSpec("count_cases", "Count cases and their totals (accused, arrested, still to be arrested, litres, kg, "
             "vehicles) for any combination of filters. Same rule as the Reports screen.", _obj(dict(FILTERS))),
    ToolSpec("breakdown", "Cases broken down by station, district, kind of crime ('nature'), Act, section, "
             "sections charged together ('charge'), month, year, detecting officer, mandal or village, largest first "
             "(months and years in order).",
             _obj({"group_by": {"type": "string", "enum": GROUP_ENUM}, "top": _opt("integer", "How many rows, default 10"),
                   **FILTERS})),
    ToolSpec("compare_periods", "Cases in two periods side by side, e.g. a month against the same month last year.",
             _obj({"first_from": {"type": "string"}, "first_to": {"type": "string"}, "second_from": {"type": "string"},
                   "second_to": {"type": "string"},
                   **{k: v for k, v in FILTERS.items() if k not in ("year", "month", "date_from", "date_to")}})),
    ToolSpec("find_case", "One case by its crime number, e.g. '3374/2025' or 'EG-PS02/3374/2025': date, place, "
             "sections, accused, seizure, status, documents prepared.",
             _obj({"crime_no": {"type": "string"}, "station": FILTERS["station"]})),
    ToolSpec("explain_section", "What a section of the AP Prohibition Act, AP Excise Act or NDPS Act covers, its "
             "penalty, its official text, and how often it was charged in the officer's records.",
             _obj({"section": {"type": "string"}, "act": FILTERS["act"]})),
    ToolSpec("pending_arrests", "Accused still to be arrested, oldest first, optionally only those waiting more than "
             "min_days.", _obj({"min_days": _opt("integer", "Only those waiting at least this many days"),
                                "limit": _opt("integer", "How many to list, default 10"),
                                **{k: FILTERS[k] for k in ("station", "district", "village", "kind_of_crime")}})),
    ToolSpec("village_info", "Profile of one village: cases, kinds of crime, sections, detecting officers, busiest "
             "months, last case and next month's forecast.", _obj({"village": {"type": "string"}})),
    ToolSpec("recent_cases", "The most recent cases matching the filters.",
             _obj({"limit": _opt("integer", "Default 10"), **FILTERS})),
    ToolSpec("village_forecast", "Villages most likely to see an excise case next month.",
             _obj({"limit": _opt("integer", "Default 10")})),
    ToolSpec("search_records", "Search cases, people (any spelling, English or Telugu), vehicle numbers and phones.",
             _obj({"query": {"type": "string"}})),
    ToolSpec("get_case", "Full details of one case by its numeric case_id (from a citation).",
             _obj({"case_id": {"type": "integer"}})),
    ToolSpec("get_person", "Profile of a resolved person: aliases, cases, network, risk. Sample data only.",
             _obj({"person_id": {"type": "integer"}})),
    ToolSpec("list_repeat_offenders", "People with several cases, optionally in a village. Sample data only: the "
             "department's test data masks names.",
             _obj({"min_cases": _opt("integer", "Default 2"), "village": _opt("string", "Village name"),
                   "limit": _opt("integer", "Default 10")})),
    ToolSpec("list_networks", "Groups of people linked by shared cases, vehicles or phones. Sample data only.", _obj({})),
    ToolSpec("hotspots", "Villages with the most cases recently, and emerging ones.",
             _obj({"months": _opt("integer", "Default 6"),
                   "category": _opt("string", "Kind of crime", enum=CATEGORY_ENUM)})),
    ToolSpec("high_risk_people", "People most likely to be booked again within 12 months, with reasons. Sample data only.",
             _obj({"limit": _opt("integer", "Default 10")})),
]
TOOL_WORDS = {"count_cases": "counted the cases", "breakdown": "counted by group", "compare_periods": "compared two periods",
              "find_case": "looked up the case", "explain_section": "looked up the section",
              "pending_arrests": "listed accused still to be arrested", "village_info": "read the village profile",
              "recent_cases": "listed recent cases", "village_forecast": "read the forecast",
              "search_records": "searched the records", "get_case": "opened the case", "get_person": "opened the person",
              "list_repeat_offenders": "listed repeat offenders", "list_networks": "listed networks",
              "hotspots": "found hotspots", "high_risk_people": "read the risk list"}


def system_prompt(s: Session, user: User) -> str:
    scope = ("the whole state" if user.role == "state_admin" else
             f"district {user.district_id}" if user.role == "district_officer" else
             s.get(Station, user.station_id).name if user.station_id else "your station")
    ds = datasets.describe(dataset_of(user))
    last = today_of(s, user) - timedelta(days=1)
    return (
        "You are u-FIR, the case assistant of the Andhra Pradesh Prohibition & Excise Department. "
        f"The user is {user.full_name} ({ROLES[user.role]}) and may see the records of {scope}. "
        f"Data: {ds['label']}. {ds['note']} The register runs up to {last:%d %B %Y}; treat 'this month' as "
        f"{last:%B %Y} and 'this year' as {last.year}, and say so in the reply.\n"
        "Rules:\n"
        "1. Every figure, name, date and section in your reply must come from a tool result in this conversation. "
        "Never estimate, never fill a gap from general knowledge. If the tools do not hold the answer, say what the "
        "records do hold.\n"
        "2. When a tool returns an error with choices, ask the user which one they mean; do not pick one yourself.\n"
        "3. After a figure, add one short line starting 'How this was worked out:' that lists the filters the tool "
        "reported. Counts use the same rule as the Reports screen; a case charged under two sections is counted "
        "under each in a breakdown by section.\n"
        "4. Cite cases as [case:<case_id> <crime_no>] and people as [person:<id> <name>], using ids from tool results.\n"
        "5. For a section, give its title, what it covers and the penalty from explain_section, and add that the list "
        "of sections has not yet been reviewed by the department's legal cell. You do not give legal advice.\n"
        "6. Names of accused in the department's test data are masked ('Test Accused-12'); do not treat two masked "
        "labels as the same person, and do not try to work out who they are. Repeat offenders, networks and person "
        "risk exist only in the sample data.\n"
        "7. Forecasts and risk are prompts for planning, never evidence against a person or a village.\n"
        "8. Reply in the language of the question (Telugu or English), briefly, in plain words. Use a short list "
        "when there are several items."
    )


# --- Offline: reading the question with fixed rules ---------------------------------------------


def _last_month(s: Session, user: User) -> tuple[int, int]:
    d = today_of(s, user) - timedelta(days=1)
    return d.year, d.month


def _period_words(s: Session, user: User, ql: str) -> tuple[dict, str | None]:
    """'in March 2026', 'in 2025', 'this month', 'last year', 'last 3 months', 'since June 2026'."""
    y, m = _last_month(s, user)
    names = "|".join(sorted(MONTHS, key=len, reverse=True))
    if "this month" in ql:
        return {"year": y, "month": m}, f"{date(y, m, 1):%B %Y}, the last month in the records"
    if "last month" in ql or "previous month" in ql:
        py, pm = (y, m - 1) if m > 1 else (y - 1, 12)
        return {"year": py, "month": pm}, None
    if "this year" in ql:
        return {"year": y}, f"{y}, the year of the last record"
    if "last year" in ql and "same month" not in ql:
        return {"year": y - 1}, None
    k = re.search(r"last (\d{1,2}) months", ql)
    if k:
        end = today_of(s, user) - timedelta(days=1)
        idx = end.year * 12 + end.month - 1 - (int(k.group(1)) - 1)
        return {"date_from": date(idx // 12, idx % 12 + 1, 1).isoformat(), "date_to": end.isoformat()}, None
    k = re.search(rf"\bsince ({names})\.? (20\d\d)\b", ql)
    if k:
        return {"date_from": date(int(k.group(2)), MONTHS[k.group(1)], 1).isoformat(),
                "date_to": (today_of(s, user) - timedelta(days=1)).isoformat()}, None
    k = re.search(rf"\b({names})\.?,? (20\d\d)\b", ql)
    if k:
        return {"year": int(k.group(2)), "month": MONTHS[k.group(1)]}, None
    k = re.search(r"\b(20\d\d)\b", ql)
    if k:
        return {"year": int(k.group(1))}, None
    return {}, None


def _place_words(s: Session, user: User, ql: str) -> dict:
    out: dict[str, str] = {}
    sts = chat_tools.stations_in_scope(s, user)
    m = re.search(r"([a-z][a-z .]+?)\s+district\b", ql)
    if m:
        try:
            out["district"] = chat_tools.resolve_district(s, user, m.group(1).split(" in ")[-1].split(" at ")[-1]).name_en
        except NotUnderstood:
            pass
    if len(sts) > 1:
        hits = [st for st in sts if squash(short_station(st.name)) in squash(ql)]
        if not hits:  # 'Rajamahendravaram' alone: North or South? Ask, never count both silently.
            core = {re.sub(r"\s*\(.*\)", "", short_station(st.name)).lower() for st in sts}
            word = next((w for w in sorted(core, key=len, reverse=True) if re.search(r"\b" + re.escape(w) + r"\b", ql)), None)
            if word:
                out["station"] = word
        hits = [st for st in hits if not ("district" in out and short_station(st.name).lower() in out["district"].lower()
                                          and not re.search(re.escape(short_station(st.name).lower()) + r"\s+(station|ps)", ql))]
        if hits:
            out["station"] = short_station(max(hits, key=lambda st: len(st.name)).name)
    m = re.search(r"([a-z][a-z .]+?)\s+mandal\b", ql)
    if m:
        try:
            out["mandal"] = chat_tools.resolve_mandal(s, user, m.group(1).split()[-1]).name_en
        except NotUnderstood:
            pass
    m = re.search(r"\b(?:village of|in|at|from)\s+([a-z][a-z]+(?:\s+[a-z]+)?)\s+village\b", ql) or \
        re.search(r"\b([a-z][a-z]+)\s+village\b", ql)
    if m:
        try:
            out["village"] = chat_tools.resolve_village(s, user, m.group(1)).name_en
        except NotUnderstood as e:
            out["unknown"] = f"{m.group(1)} village: {e}"
    # 'in Gadarada', 'at Xyzpuram': a place word that is not a station, district, month or kind of crime.
    known = " ".join(squash(v) for v in out.values())
    for w in re.findall(r"\b(?:in|at|from|of)\s+([a-z][a-z]{3,})\b", ql):
        if w in NOT_PLACES or w in MONTHS or squash(w) in known or any(w in n for n, _ in chat_tools.NATURE_WORDS) \
                or chat_tools.act_of(w) or w in squash(" ".join(short_station(st.name) for st in sts)):
            continue
        if re.search(r"\b" + w + r"\s+(district|mandal)\b", ql):
            continue
        try:
            out.setdefault("village", chat_tools.resolve_village(s, user, w).name_en)
        except NotUnderstood as e:
            out.setdefault("unknown", f"'{w}': {e}" if e.choices else f"I do not recognise '{w}' as a station, "
                           "mandal or village in your records")
    return out


def _crime_words(s: Session, user: User, ql: str, asked: str | None = None) -> dict:
    out: dict[str, str] = {}
    natures = {n["id"] for n in reports.options(s, user)["natures"]}
    hit = next((n for w, n in chat_tools.NATURE_WORDS if w in ql and n in natures), None) or \
        next((n for n in sorted(natures, key=len, reverse=True) if n.lower() in ql), None)
    if not hit and dataset_of(user) == "sample":
        hit = next((c for c in CATEGORY_ENUM if c.split("_")[0] in ql), None)
    if hit:
        out["kind_of_crime"] = hit
    # Read from the question as typed: '8B' (section 8-B) and '8(b)' (a clause of section 8) differ by case.
    pattern = r"(?:sections?|sec\.?|u/s\.?)\s*([0-9]+(?:\s*-\s*[a-z]|[a-z])?(?![a-z])(?:\s*\([0-9a-z]+\))*)"
    sec = re.search(pattern, " ".join((asked or "").split()), flags=re.I) or re.search(pattern, ql)
    act = chat_tools.act_of(ql)
    if sec:
        out["section"] = sec.group(1).strip()
    if act:
        out["act"] = act
    return out


NOT_PLACES = {"the", "this", "that", "these", "last", "total", "each", "every", "jurisdiction", "station", "stations",
              "district", "districts", "mandal", "mandals", "village", "villages", "year", "years", "month", "months",
              "section", "sections", "case", "cases", "under", "prohibition", "excise", "ndps", "liquor", "wash",
              "period", "order", "detail", "details", "english", "telugu", "same", "custody", "court", "arrest",
              "days", "total", "terms", "words", "short", "full", "general", "particular", "addition", "beer",
              "jaggery", "ganja", "accused", "vehicles", "vehicle", "litres", "liters", "seizure", "seizures",
              "records", "register", "data", "u-fir", "ufir", "andhra", "pradesh", "state", "whole", "area",
              "areas", "which", "what", "them", "there", "particular", "kind", "kinds", "type", "types", "crime",
              "crimes", "offence", "offences", "consumption", "public", "duty", "paid", "illicit", "illicitly",
              "distilled", "most", "more", "than", "least", "number", "numbers", "with", "from", "into"}


def _filters_said(res: dict) -> str:
    return ", ".join(res.get("filters") or [])


def _how(res: dict, extra: str = "") -> str:
    return f"\nHow this was worked out: {_filters_said(res)}. {res.get('source', '')}{extra}".rstrip() + "."


def _choices(res: dict) -> str:
    return res["error"] + (". Did you mean: " + "; ".join(res["choices"][:12]) + "?" if res.get("choices") else ".")


def _n(x: float) -> str:
    return f"{x:,.0f}" if x == int(x) else f"{x:,.1f}"


def _d(iso: str | None) -> str:
    """'2025-01-01' -> '01-01-2025', as officers write dates."""
    try:
        return date.fromisoformat(str(iso)[:10]).strftime("%d-%m-%Y")
    except ValueError:
        return str(iso)


def offline_answer(s: Session, user: User, q: str) -> tuple[str, list[dict]]:
    ql = " ".join((_telugu_to_intent(s, q) or q).lower().split())
    calls: list[dict] = []

    def call(name: str, args: dict) -> Any:
        out = tool_impl(s, user, name, args)
        calls.append({"tool": name, "args": {k: v for k, v in args.items() if v not in (None, "")}})
        return out

    dept = dataset_of(user) == "dept"
    when, when_note = _period_words(s, user, ql)
    where = _place_words(s, user, ql)
    what = _crime_words(s, user, ql, q)

    # 1. A crime number: "3374/2025", "Cr.No. 3374 of 2025".
    if chat_tools.parse_crime_no(q):
        res = call("find_case", {"crime_no": q, "station": where.get("station")})
        if "error" in res:
            return _choices(res), calls
        return _render_case(res), calls

    # 2. What a section says.
    if re.search(r"\b(what is|what does|explain|meaning|punishment|penalty|define|describe|tell me about|about)\b", ql) \
            and what.get("section") and not re.search(r"\b(how many|number of|count)\b", ql):
        res = call("explain_section", {"section": what["section"], "act": what.get("act")})
        if "error" in res:
            return _choices(res), calls
        return _render_section(res), calls

    # 3. Accused still to be arrested.
    if re.search(r"to be arrested|pending arrest|arrest pending|absconding|not yet arrested|not arrested|waiting.*arrest|"
                 r"still at large|yet to be arrested", ql):
        k = re.search(r"(?:more than|over|above|longer than|at least)\s+(\d+)\s*(day|month|year)", ql)
        days = int(k.group(1)) * {"day": 1, "month": 30, "year": 365}[k.group(2)] if k else 0
        res = call("pending_arrests", {"min_days": days, "limit": 10, **{k_: v for k_, v in where.items() if k_ != "mandal"},
                                       "kind_of_crime": what.get("kind_of_crime")})
        if "error" in res:
            return _choices(res), calls
        if not res["accused_waiting"]:
            return "No accused " + (f"waiting more than {days} days " if days else "") + \
                "are shown as still to be arrested in your records.", calls
        lines = [f"- [case:{r['case_id']} Cr.No. {r['crime_no']}] {r['station']}, {_d(r['date'])}: {r['accused']}, "
                 f"{r['days']} days" for r in res["oldest"]]
        head = (f"{_n(res['accused_waiting'])} accused have been waiting more than {days} days for arrest "
                f"(of {_n(res['all_waiting'])} still to be arrested)" if days else
                f"{_n(res['all_waiting'])} accused are still to be arrested") + f", as of {_d(res['as_of'])}. The longest waiting:"
        return head + "\n" + "\n".join(lines) + _how(res, " Days are counted from the date of the case"), calls

    # 4. Forecast for next month.
    if ("forecast" in ql or "next month" in ql or "likely to" in ql) and not where.get("village"):
        res = call("village_forecast", {"limit": 10})
        if not res["villages"]:
            return "No village forecast is available for your records.", calls
        lines = [f"- {v['name']} ({v['mandal']}): {v['forecast']:.0%} chance, {v['cases_last_12_months']} case(s) "
                 f"in the last 12 months"
                 + (f"; mostly {v['expected_kind']['kind']} expected ({v['expected_kind']['share']:.0%})"
                    if v.get("expected_kind") else "") for v in res["villages"]]
        return (f"Villages most likely to see a case in {res['month']} (a prompt for patrol planning, not proof):\n"
                + "\n".join(lines) + "\nHow this was worked out: the forecast model on the Villages & forecast "
                "screen, from each village's own history."), calls

    # 5. One village's profile.
    if where.get("village") and re.search(r"\b(tell me about|about|profile|history|what happened|summary|summarise|"
                                          r"expect|what crime|kind of crime|which crime|forecast|next month)\b", ql) \
            and not re.search(r"\b(how many|number of|count)\b", ql):
        res = call("village_info", {"village": where["village"]})
        if "error" in res:
            return _choices(res), calls
        return _render_village(res), calls

    # 6. Sample-data intents.
    if dept and re.search(r"repeat offender|network|high risk|gang", ql):
        return ("The department's test data masks the names of accused (\"Test Accused-12\"), so people cannot be "
                "linked across cases there. Repeat offenders, networks and person risk are shown on the sample "
                "data: sign in with a sample account to see them."), calls
    m = re.search(r"repeat offenders?(?:\s+(?:in|at|from)\s+([a-z ]+))?", ql)
    if m:
        rows = call("list_repeat_offenders", {"min_cases": 2, "village": _clean_place(m.group(1) or "") or None, "limit": 10})
        if not rows:
            return "No repeat offenders found for that filter in your jurisdiction.", calls
        lines = [f"- [person:{r['person_id']} {r['name']}]: {r['cases']} cases" +
                 (f", network {r['network_id']}" if r["network_id"] else "") for r in rows]
        return "Top repeat offenders in your jurisdiction:\n" + "\n".join(lines), calls
    if "network" in ql:
        rows = call("list_networks", {})
        lines = [f"- Network {r['network_id']}: {r['members_visible']} people, {r['cases']} cases" for r in rows]
        return ("Groups of linked people (leads for an officer to check, not proof):\n" + "\n".join(lines)) if rows \
            else "No networks detected in your jurisdiction.", calls
    if "high risk" in ql or re.search(r"\brisk\b", ql):
        rows = call("high_risk_people", {"limit": 10})
        if isinstance(rows, dict):
            return rows["error"], calls
        lines = [f"- [person:{r['person_id']} {r['name']}] ({r['score']:.0%}): {'; '.join(r['reasons'][:2])}" for r in rows]
        return "People most likely to be booked again within 12 months:\n" + "\n".join(lines), calls

    unknown = where.pop("unknown", None)
    filters = {**where, **what, **when}
    if unknown and re.search(r"\b(how many|how much|number of|count|total|by |compare|which|latest|recent|wise)\b", ql):
        return unknown.rstrip(".") + ". Ask again with a station, mandal or village from your records.", calls

    # 7. Two periods side by side.
    if re.search(r"\bcompare|\bversus\b|\bvs\.?\b|same month last year|against last year|than last year", ql):
        res = _compare(s, user, ql, filters, call)
        if res:
            return res, calls

    # 8. Counts broken down by something.
    group = _group_of(ql)
    if group:
        res = call("breakdown", {"group_by": group, "top": 10, **filters})
        if "error" in res:
            return _choices(res), calls
        if not res["rows"]:
            return "No case matches " + _filters_said(res) + ".", calls
        lines = [f"- {r['name']}: {_n(r['cases'])} case(s)" + (f", {_n(r['litres'])} L" if r["litres"] else "")
                 for r in res["rows"]]
        more = f" (top {len(res['rows'])} of {res['groups_in_all']})" if res["groups_in_all"] > len(res["rows"]) else ""
        note = f" {res['note']}" if res.get("note") else ""
        return (f"Cases by {res['group_by'].lower()}{more}, {_n(res['total_cases'])} case(s) in all:\n" + "\n".join(lines)
                + _how(res, note) + (f" ({when_note})" if when_note else "")), calls

    # 9. A count, a total quantity, the latest cases.
    if re.search(r"\b(latest|recent|last \d+ cases|newest)\b", ql) and "case" in ql:
        res = call("recent_cases", {"limit": 10, **filters})
        if "error" in res:
            return _choices(res), calls
        lines = [f"- [case:{c['case_id']} Cr.No. {c['crime_no']}] {_d(c['date'])}, {c['station']}: {c['kind']}" for c in res["cases"]]
        return "The most recent cases (" + _filters_said(res) + "):\n" + "\n".join(lines), calls
    if re.search(r"\b(how many|how much|number of|count|total|litres|liters|kgs?|kilograms?|vehicles)\b", ql):
        res = call("count_cases", filters)
        if "error" in res:
            if what.get("section") and "section" in res["error"]:
                return f"No case in your jurisdiction is recorded under section {what['section']}" + (
                    f" of the {reports.ACT_NAMES.get(what['act'], what['act'])}"
                    if what.get("act") else "") + ". The Reports screen lists every section that is in the register.", calls
            return _choices(res), calls
        said = _filters_said(res)
        if re.search(r"\b(litres|liters|how much)\b", ql) and not re.search(r"\b(kgs?|kilograms?)\b", ql):
            head = f"{_n(res['litres'])} litres were seized in {_n(res['cases'])} case(s) ({said})."
        elif re.search(r"\b(kgs?|kilograms?)\b", ql):
            head = f"{_n(res['kgs'])} kg were seized in {_n(res['cases'])} case(s) ({said})."
        elif "vehicle" in ql:
            head = f"{res['vehicles']} vehicle(s) were seized in {_n(res['cases'])} case(s) ({said})."
        elif re.search(r"\baccused\b", ql):
            head = (f"{res['accused']} accused in {res['cases']} case(s): {res['arrested']} arrested, "
                    f"{res['to_be_arrested']} still to be arrested ({said}).")
        else:
            head = f"{_n(res['cases'])} case(s) match ({said}) in your jurisdiction."
        return head + _how(res) + (f" ({when_note})" if when_note else ""), calls

    # 10. Anything else: a name, a vehicle, a phone, words in a document.
    res = call("search_records", {"query": re.sub(r"^(who is|find|show|search|search for|cases (of|against))\s+", "", q, flags=re.I)})
    parts = []
    for v in res["vehicles"]:
        parts.append(f"Vehicle {v['registration']} appears in {len(v['cases'])} case(s): " +
                     ", ".join(f"[case:{c['case_id']} {c['crime_key']}]" for c in v["cases"][:8]))
    for p in res["people"][:5]:
        parts.append(f"[person:{p['person_id']} {p['name']}] - {p['cases']} case(s)"
                     + (f", recorded as: {', '.join(p['matched_variants'][:3])}" if p["matched_variants"] else ""))
    for c in res["cases"][:5]:
        parts.append(f"[case:{c['case_id']} {c['crime_key']}] {c['snippet']}")
    if not parts:
        return ("I could not answer that with the fixed rules. They understand: a crime number (3374/2025); what a "
                "section says; how many cases, litres, accused or vehicles for a station, village, mandal, kind of "
                "crime, section and period; cases by station, month, village or section; two periods compared; "
                "accused still to be arrested (for more than N days); a village's profile; next month's forecast; "
                "or a name, vehicle or phone number. Free questions in English or Telugu need the AI model."), calls
    return "\n".join(parts), calls


def _group_of(ql: str) -> str | None:
    pairs = [("station", r"\bby station|station[- ]?wise|which station|each station|per station|stations with"),
             ("district", r"\bby district|district[- ]?wise|which district|each district"),
             ("month", r"\bby month|month[- ]?wise|monthly|each month|per month|month by month|trend"),
             ("year", r"\bby year|year[- ]?wise|each year|per year"),
             ("village", r"\bby village|village[- ]?wise|which village|top \d* ?villages|villages with (the )?most|most cases.*village|each village"),
             ("mandal", r"\bby mandal|mandal[- ]?wise|which mandal|each mandal"),
             ("charge", r"sections? charged together|charged together|combination"),
             ("section", r"\bby section|section[- ]?wise|which section|most (common|used) sections?|each section"),
             ("nature", r"\bby kind|kinds? of (crime|cases|offence)|by (type|nature)|which (type|kind)|type[- ]?wise"),
             ("detected_by", r"detected by|which officer|by officer|detecting officer")]
    for g, pat in pairs:
        if re.search(pat, ql):
            return g
    return None


def _compare(s: Session, user: User, ql: str, filters: dict, call) -> str | None:
    names = "|".join(sorted(MONTHS, key=len, reverse=True))
    two = re.findall(rf"\b({names})\.? (20\d\d)\b", ql)
    years = re.findall(r"\b(20\d\d)\b", ql)
    base = {k: v for k, v in filters.items() if k not in ("year", "month", "date_from", "date_to")}
    if len(two) >= 2:
        a = chat_tools.month_span(int(two[0][1]), MONTHS[two[0][0]])
        b = chat_tools.month_span(int(two[1][1]), MONTHS[two[1][0]])
    elif len(two) == 1 or "same month last year" in ql or "this month" in ql:
        y, m = (int(two[0][1]), MONTHS[two[0][0]]) if two else _last_month(s, user)
        a, b = chat_tools.month_span(y, m), chat_tools.month_span(y - 1, m)
    elif len(set(years)) >= 2:
        ya, yb = sorted({int(x) for x in years}, reverse=True)[:2]
        a, b = (date(ya, 1, 1), date(ya, 12, 31)), (date(yb, 1, 1), date(yb, 12, 31))
    else:
        return None
    res = call("compare_periods", {"first_from": a[0].isoformat(), "first_to": a[1].isoformat(),
                                   "second_from": b[0].isoformat(), "second_to": b[1].isoformat(), **base})
    if "error" in res:
        return _choices(res)
    f, g = res["first"], res["second"]
    ch = res["change_percent"]
    trend = ("no change" if ch == 0 else f"{abs(ch)}% {'more' if ch > 0 else 'fewer'}") if ch is not None else "no cases to compare with"
    partial = ""
    last = today_of(s, user) - timedelta(days=1)
    if a[1] > last or b[1] > last:
        partial = f" Note: the records end on {last:%d %B %Y}, so a later period is incomplete."
    return (f"{f['period']}: {_n(f['cases'])} case(s), {_n(f['litres'])} L. {g['period']}: {_n(g['cases'])} case(s), "
            f"{_n(g['litres'])} L. That is {trend} cases in {f['period']}.{partial}"
            + _how(res))


def _render_case(r: dict) -> str:
    acc = "; ".join(f"{a['no']} {a['name']} ({a['status']})" for a in r["accused"]) or \
        ("nobody named" + (f" (register says: {r['accused_note']})" if r.get("accused_note") else ""))
    lines = [f"[case:{r['case_id']} Cr.No. {r['crime_no']}], {r['station']} station, {r['district']}, registered {_d(r['date'])}.",
             f"- Kind of crime: {r['kind_of_crime']}",
             f"- Place: {r['place'] or '(not recorded)'}",
             f"- Sections as charged: {r['sections_as_charged'] or '(not recorded)'}",
             *[f"  - {x}" for x in r["sections"]],
             f"- Accused: {acc}",
             f"- Seized: {'; '.join(r['seized']) or '(nothing recorded)'}" + (f"; {r['vehicles']} vehicle(s)" if r.get("vehicles") else ""),
             f"- Detected by: {r['detected_by'] or '(not recorded)'}",
             f"- Status: {r['status']}"]
    if r.get("description_in_register"):
        lines.append(f"- Description in the register: {r['description_in_register']}")
    if r["recorded_after_registration"]:
        lines.append("- Recorded after registration: " + "; ".join(r["recorded_after_registration"]))
    lines.append("- Documents prepared in u-FIR: " + (", ".join(r["documents_prepared"]) or "none yet"))
    lines.append(f"How this was worked out: the case record. {r['data']}")
    return "\n".join(lines)


def _render_section(r: dict) -> str:
    lines = [f"Section {r['section']} of the {r['act']}: {r['title']}.",
             f"- What it covers: {r['what_it_covers']}",
             f"- Penalty: {r['penalty'] or '(not in the list)'}"]
    if "cases_you_can_see_charged_under_it" in r:
        lines.append(f"- In your records: {r['cases_you_can_see_charged_under_it']} case(s) charged under it"
                     + (", most often as " + "; ".join(r["most_often_charged_as"]) if r.get("most_often_charged_as") else ""))
    if r.get("official_text"):
        lines.append(f"- Official text: {r['official_text']}")
    lines.append(f"Note: {r['caution']}")
    return "\n".join(lines)


def _render_village(r: dict) -> str:
    lines = [f"{r['village']} village, {r['mandal']} mandal, {r['district']}: {r['cases']} case(s), "
             f"{_n(r['litres'])} L seized, {r['accused']} accused ({r['to_be_arrested']} still to be arrested).",
             "- Kinds of crime: " + ", ".join(r["kinds_of_crime"]),
             "- Sections as charged: " + ", ".join(r["sections_as_charged"]),
             "- Detected by: " + ", ".join(r["detected_by"])]
    if r["busiest_months"]:
        lines.append("- Busiest months: " + ", ".join(r["busiest_months"]))
    if r["last_case"]:
        lc = r["last_case"]
        lines.append(f"- Last case: [case:{lc['case_id']} Cr.No. {lc['crime_no']}] on {_d(lc['date'])}, {lc['kind']}")
    if r["forecast_next_month"]:
        f = r["forecast_next_month"]
        lines.append(f"- Forecast for {f['month']}: {f['chance']:.0%} chance of at least one case ({f['band']}); "
                     "a prompt for planning, not proof" + (": " + "; ".join(str(x) for x in f["reasons"]) if f["reasons"] else ""))
    if r.get("kind_to_expect"):
        k = r["kind_to_expect"]
        lines.append(f"- Kind of crime to expect if a case happens in {k['month']}: " + ", ".join(k["kinds"])
                     + f" (from {k['based_on']}; when tested on months it had not seen, the first choice was right in "
                     f"{k['when_tested_first_choice_right']:.0%} of cases)")
    if r.get("season_note"):
        lines.append(f"Note: {r['season_note']}")
    lines.append("How this was worked out: the village profile on the Villages & forecast screen.")
    return "\n".join(lines)


# --- Entry point ------------------------------------------------------------------------------------


def ask(s: Session, user: User, messages: list[dict]) -> dict:
    question = messages[-1]["content"]
    provider = get_provider()
    mode, note = "offline", None
    if not provider.is_offline:
        try:
            res = provider.run_tools(
                tier="chat", system=system_prompt(s, user),
                messages=[{"role": m["role"], "content": m["content"]} for m in messages[-10:]],
                tools=TOOLS,
                execute=lambda n, a: json.dumps(tool_impl(s, user, n, a), default=str, ensure_ascii=False)[:20000],
            )
            answer, calls, mode = res.text, [{"tool": c.name, "args": c.input} for c in res.tool_calls], res.model
            if not answer.strip():
                raise RuntimeError("the model gave no answer")
        except Exception as e:  # noqa: BLE001 - any failure of the model falls back to the fixed rules
            answer, calls = offline_answer(s, user, question)
            mode, note = "offline", (
                "The AI spending limit has been reached, so the AI model was stopped and the fixed rules answered."
                if "spending limit" in str(e) else f"The AI model could not answer ({str(e)[:160]}), so the fixed rules answered.")
    else:
        answer, calls = offline_answer(s, user, question)
    steps = [TOOL_WORDS.get(c["tool"], c["tool"]) for c in calls]
    audit.record(s, actor=user.username, action="assistant_query", model=mode,
                 payload={"question": question, "tools": calls, "answer_chars": len(answer), "fallback": note})
    return {"answer": answer, "tool_calls": calls, "steps": steps, "mode": mode,
            "answered_by": "fixed rules (no AI)" if mode == "offline" else f"AI model {mode}", "note": note}
