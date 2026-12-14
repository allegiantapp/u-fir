"""Deterministic parsers and validators for values found in excise records."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

# --- Vehicle registration numbers -------------------------------------------------------------

STATE_CODES = {"AP", "TS", "TG", "KA", "TN", "OD", "OR", "CG", "MH"}
RE_VEHICLE = re.compile(
    r"\b(AP|TS|TG|KA|TN|OD|OR|CG|MH)[\s.\-]{0,2}(\d{1,2})[\s.\-]{0,2}([A-Z]{1,3})?[\s.\-]{0,2}(\d{1,4})\b",
    re.I,
)


def normalize_vehicle(raw: str) -> str | None:
    m = RE_VEHICLE.search(raw.upper())
    if not m:
        return None
    state, rto, series, num = m.groups()
    return f"{state.upper()}{int(rto):02d}{(series or '').upper()}{int(num):04d}"


def find_vehicles(text: str) -> list[tuple[str, int, int, str]]:
    """[(normalised, start, end, raw)]"""
    out = []
    for m in RE_VEHICLE.finditer(text):
        # Without series letters the pattern is only a state code and digits, which ordinary words
        # also produce ("or 14."). Accept that short form only when written like a number plate:
        # the state code in capitals and a four-digit number.
        if m.group(3) is None and not (m.group(1).isupper() and len(m.group(4)) == 4):
            continue
        norm = normalize_vehicle(m.group(0))
        if norm:
            out.append((norm, m.start(), m.end(), m.group(0)))
    return out


# --- Phones -----------------------------------------------------------------------------------

RE_PHONE = re.compile(r"(?<!\d)(?:\+?91[\s\-]?)?([6-9]\d{4})[\s\-]?(\d{5})(?!\d)")


def normalize_phone(raw: str) -> str | None:
    m = RE_PHONE.search(raw)
    return m.group(1) + m.group(2) if m else None


def find_phones(text: str) -> list[tuple[str, int, int]]:
    return [(m.group(1) + m.group(2), m.start(), m.end()) for m in RE_PHONE.finditer(text)]


# --- Quantities -------------------------------------------------------------------------------

UNIT_ALIASES = {
    "l": "L", "lt": "L", "lts": "L", "ltr": "L", "ltrs": "L", "litre": "L", "litres": "L",
    "liter": "L", "liters": "L",
    "ml": "ml",
    "kg": "kg", "kgs": "kg", "kilogram": "kg", "kilograms": "kg",
    "g": "g", "gm": "g", "gms": "g", "gram": "g", "grams": "g",
    "bottle": "bottles", "bottles": "bottles", "btl": "bottles", "btls": "bottles",
}
RE_QTY = re.compile(
    r"(\d+(?:\.\d+)?)\s*(litres?|liters?|ltrs?|lts|lt|l|ml|kgs?|kilograms?|grams?|gms?|gm|g|bottles?|btls?)\b"
    r"(?:\s*(?:of|x|×)\s*(\d{2,4})\s*ml)?",
    re.I,
)


@dataclass
class Quantity:
    value: float
    unit: str
    std_value: float | None
    std_unit: str | None
    start: int
    end: int
    raw: str


def to_standard(value: float, unit: str, bottle_ml: int | None = None) -> tuple[float | None, str | None]:
    if unit == "L":
        return value, "L"
    if unit == "ml":
        return value / 1000, "L"
    if unit == "kg":
        return value, "kg"
    if unit == "g":
        return value / 1000, "kg"
    if unit == "bottles":
        return (value * bottle_ml / 1000, "L") if bottle_ml else (None, None)
    return None, None


def find_quantities(text: str) -> list[Quantity]:
    out = []
    for m in RE_QTY.finditer(text):
        value = float(m.group(1))
        unit = UNIT_ALIASES.get(m.group(2).lower())
        if unit is None:
            continue
        bottle_ml = int(m.group(3)) if m.group(3) else None
        sv, su = to_standard(value, unit, bottle_ml)
        out.append(Quantity(value, unit, sv, su, m.start(), m.end(), m.group(0)))
    return out


# --- Legal sections ---------------------------------------------------------------------------

ACT_ALIASES = [
    ("NDPS1985", r"N\.?\s?D\.?\s?P\.?\s?S\.?(?:\s*Act)?(?:,?\s*1985)?"),
    ("BNSS2023", r"B\.?\s?N\.?\s?S\.?\s?S\.?(?:,?\s*2023)?|Bharatiya\s+Nagarik\s+Suraksha\s+Sanhita"),
    ("CRPC1973", r"Cr\.?\s?P\.?\s?C\.?"),
    ("APPA1995", r"(?:A\.?\s?P\.?|Andhra\s+Pradesh)\s*Prohibition\s*Act(?:,?\s*1995)?|APP\s*Act"),
    ("APEA1968", r"(?:A\.?\s?P\.?|Andhra\s+Pradesh)\s*(?:Excise|E\.)\s*Act(?:,?\s*1968)?|APE\s*Act"),
]
RE_ACTS = [(aid, re.compile(p, re.I)) for aid, p in ACT_ALIASES]
_SEC = r"\d{1,3}(?:-?[A-Z](?![a-z]))?"  # 34, 27A, 8-A, 50-B
RE_SECTION_REF = re.compile(rf"({_SEC})((?:\s*\([0-9a-zA-Z]{{1,4}}\))*)")
RE_SECTION_CLAUSE = re.compile(
    r"(?:u/s|u/sec\.?|under\s+sections?|sec(?:tions?|s?\.)?|ss\.)\s*"
    rf"((?:{_SEC}(?:\s*\([0-9a-zA-Z]{{1,4}}\))*(?:\s*(?:,|&|and|r/w|read\s+with|/)\s*)?)+)"
    r"(?:\s*(?:of|of\s+the)?\s*)?",
    re.I,
)


@dataclass
class SectionRef:
    act_id: str
    section: str  # e.g. "34(a)" or "20(b)(ii)(A)"
    start: int
    end: int
    raw: str


def find_sections(text: str) -> list[SectionRef]:
    """Find section citations and attach each to the next act named within 60 characters."""
    out: list[SectionRef] = []
    for m in RE_SECTION_CLAUSE.finditer(text):
        tail = text[m.end(): m.end() + 60]
        act_id, act_end = None, m.end()
        best_pos = 10**9
        for aid, rx in RE_ACTS:
            am = rx.search(tail)
            if am and am.start() < best_pos:
                best_pos, act_id, act_end = am.start(), aid, m.end() + am.end()
        if act_id is None:
            continue
        for sm in RE_SECTION_REF.finditer(m.group(1)):
            sec = sm.group(1) + re.sub(r"\s+", "", sm.group(2) or "")
            out.append(SectionRef(act_id, sec, m.start(), act_end, text[m.start():act_end]))
    return out


def base_section(section: str) -> str:
    """'34(a)' -> '34', '8-A' -> '8-A', '20(b)(ii)(B)' -> '20'."""
    m = re.match(r"\d{1,3}(?:-?[A-Z])?", section)
    return m.group(0) if m else section


# --- Dates and crime numbers ------------------------------------------------------------------

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
RE_DATE_NUM = re.compile(r"\b(\d{1,2})[./\-](\d{1,2})[./\-](\d{2,4})\b")
RE_DATE_TXT = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\.?,?\s+(\d{4})\b")


def parse_date(text: str) -> date | None:
    m = RE_DATE_NUM.search(text)
    if m:
        d, mo, y = (int(x) for x in m.groups())
        y = y + 2000 if y < 100 else y
        try:
            return date(y, mo, d)
        except ValueError:
            return None
    m = RE_DATE_TXT.search(text)
    if m:
        mo = MONTHS.get(m.group(2)[:3].lower())
        if mo:
            try:
                return date(int(m.group(3)), mo, int(m.group(1)))
            except ValueError:
                return None
    return None


RE_CRIME_NO = re.compile(
    r"(?:Cr\.?\s*No\.?|Crime\s*No\.?|C\.?\s?R\.?\s*No\.?|క్రైమ్\s*నెం\.?)\s*:?\s*(\d{1,4})\s*(?:/|of)\s*(\d{4})",
    re.I,
)


def find_crime_no(text: str) -> tuple[str, int] | None:
    m = RE_CRIME_NO.search(text)
    return (m.group(1), int(m.group(2))) if m else None
