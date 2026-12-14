"""Rule-based extraction: the free, offline baseline.

Uses patterns for how excise records describe people ("Name S/o Father, aged N, R/o Village"),
quantities, vehicles and sections, plus the department's vocabulary for seized items. It is
deliberately simple. The evaluation page compares it with the language-model extractor.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ufir.nlp import parsers as P

# The department's vocabulary for seized items (English and Telugu).
ITEM_SYNONYMS: list[tuple[str, str]] = [
    ("fermented_wash", r"fermented\s+jaggery\s+wash|jaggery\s+wash|\bFJW\b|\bwash\b|బెల్లం\s*ఊట|ఊట"),
    ("id_liquor", r"I\.?\s?D\.?\s?(?:Liquor|arrack)|illicitly\s+distilled[\s-]+liquor|country\s+made\s+arrack|"
                  r"natu\s+sara|\barrack\b|నాటు\s*సారా|సారా"),
    ("ndpl", r"non[\s-]*duty[\s-]*paid\s+liquor|\bNDPL\b|\bNDP\s+liquor|other\s+state\s+liquor|ఇతర\s*రాష్ట్ర\s*మద్యం"),
    ("ganja", r"ganja|cannabis|గంజాయి"),
    ("imfl", r"\bIMFL\b|Indian\s+Made\s+Foreign\s+Liquor|\bliquor\b|మద్యం"),
]
RE_ITEMS = [(item, re.compile(p, re.I)) for item, p in ITEM_SYNONYMS]
RE_QTY_TE = re.compile(r"(\d+(?:\.\d+)?)\s*(లీటర్ల|కిలోల)|(\d+)\s*[^\d\n]{0,30}?సీసాలు\s*\((\d{2,4})\s*మి\.లీ\.\)")
RE_DESTROYED = re.compile(r"destroy", re.I)

NAME_TOKEN = r"(?:(?:[A-Z]\.){2,3}|[A-Z][A-Za-z']*\.?)"  # joined initials "S.T." or a word
NAME = rf"{NAME_TOKEN}(?:\s+{NAME_TOKEN}){{0,5}}(?:\s*@\s*{NAME_TOKEN}(?:\s+{NAME_TOKEN})?)?"
REL = r"(?:S/o\.?\s*late|S/o|s/o|S/O|son\s+of|D/o|d/o|W/o|w/o)"
RE_PERSON_EN = re.compile(
    rf"(?P<name>{NAME})\s+{REL}\s+(?P<father>{NAME})"
    rf"(?:\s*,\s*(?:aged\s+about|aged|age|Age:?)?\s*\(?(?P<age>\d{{1,2}})\)?\s*(?:yrs|years|Y)?)?"
    rf"(?:\s*,\s*(?:R/o\.?|r/o|resident\s+of|Resident\s+of)\s+(?P<village>[^,;\n]+?(?:,\s*[A-Za-z]+\s*(?:Mandal|\(M\)))?)"
    rf"(?=\s*(?:,|;|\.|\n|$)))?"
)
RE_PERSON_TE = re.compile(
    r"(?P<name>[ఀ-౿][ఀ-౿ .@]*?),\s*తండ్రి\s+(?P<father>[ఀ-౿ ]+?),\s*"
    r"వయస్సు\s+(?P<age>\d{1,2})\s*సం\.?,\s*(?P<village>[ఀ-౿ ]+?గ్రామం)"
)
RE_ACCUSED_NO = re.compile(r"(?:\bA[-\s]?(\d{1,2})\s*[:).]|^\s*(\d{1,2})\)|ఎ(\d{1,2})\))\s*$", re.M)
RE_DIARY_PERSON = re.compile(rf"\bA(?P<no>\d{{1,2}})\s+(?:namely\s+)?(?P<name>{NAME})")
RE_PLACE = re.compile(
    r"(?:Place of Occurrence|POO|సంఘటన స్థలం)\s*:\s*(?P<place>[^\n]+)|"
    r"(?:raid(?:ed)?(?:\s+at)?|patrol\s+near)\s+(?P<place2>[^,.\n]+(?:\(V\)|village)?(?:,\s*[A-Za-z]+\s*(?:\(M\)|Mandal))?)",
    re.I,
)
RE_PRIOR = re.compile(r"Cr\.?\s*No\.?\s*(\d{1,4})/(\d{4})\s+of\s+P&E\s+Station\s+([A-Za-z ]+?)[.,\n]")


@dataclass
class XPerson:
    name: str
    father: str | None = None
    age: int | None = None
    village: str | None = None
    phone: str | None = None
    alias: str | None = None
    accused_no: int | None = None
    role: str = "accused"
    span: tuple[int, int] | None = None
    confidence: float = 0.5


@dataclass
class XSeizure:
    item: str
    quantity: float
    unit: str
    quantity_std: float | None
    std_unit: str | None
    raw: str
    span: tuple[int, int]
    confidence: float = 0.7


@dataclass
class XVehicle:
    reg_norm: str
    raw: str
    span: tuple[int, int]
    confidence: float = 0.95


@dataclass
class XSection:
    act_id: str
    section: str
    raw: str
    span: tuple[int, int]
    confidence: float = 0.9


@dataclass
class Extraction:
    persons: list[XPerson] = field(default_factory=list)
    seizures: list[XSeizure] = field(default_factory=list)
    vehicles: list[XVehicle] = field(default_factory=list)
    sections: list[XSection] = field(default_factory=list)
    place: str | None = None
    crime_no: tuple[str, int] | None = None
    doc_date: str | None = None
    prior_cases: list[str] = field(default_factory=list)
    extractor: str = "rules"
    form: dict | None = None  # labelled fields and blank items, when the text is the official FIR form


def _accused_no_before(text: str, start: int) -> int | None:
    line_start = text.rfind("\n", 0, start) + 1
    prefix = text[line_start:start]
    m = re.search(r"(?:A[-\s]?(\d{1,2})\s*[:).]|^\s*(\d{1,2})\)|ఎ(\d{1,2})\))\s*$", prefix)
    if m:
        return int(next(g for g in m.groups() if g))
    return None


def _split_alias(name: str) -> tuple[str, str | None]:
    if "@" in name:
        a, b = name.split("@", 1)
        return a.strip(), b.strip()
    return name.strip(), None


def extract_persons(text: str) -> list[XPerson]:
    out: list[XPerson] = []
    taken: list[tuple[int, int]] = []
    for m in RE_PERSON_EN.finditer(text):
        name, alias = _split_alias(m.group("name"))
        # Drop leading words that are clearly not names ("The", "On", ...).
        name = re.sub(r"^(?:The|On|And|Accused|Namely|Sri|Smt|Mr)\s+", "", name)
        age = int(m.group("age")) if m.group("age") else None
        village = (m.group("village") or "").strip() or None
        tail = text[m.end(): m.end() + 40]
        phone = P.normalize_phone(tail) if re.match(r"\s*,\s*(?:Cell|Ph|Mobile)", tail) else None
        conf = 0.45 + 0.15 * (age is not None) + 0.2 * (village is not None) + 0.1 * bool(m.group("father"))
        out.append(XPerson(name=name, father=m.group("father").strip(), age=age, village=village, phone=phone,
                           alias=alias, accused_no=_accused_no_before(text, m.start()),
                           span=(m.start(), m.end()), confidence=round(min(conf, 0.95), 2)))
        taken.append((m.start(), m.end()))
    for m in RE_PERSON_TE.finditer(text):
        name, alias = _split_alias(m.group("name").strip())
        out.append(XPerson(name=name, father=m.group("father").strip(), age=int(m.group("age")),
                           village=m.group("village").strip(), alias=alias,
                           accused_no=_accused_no_before(text, m.start()),
                           span=(m.start(), m.end()), confidence=0.85))
        taken.append((m.start(), m.end()))
    # Case diaries often mention an accused by number and name only.
    numbered = {p.accused_no for p in out if p.accused_no}
    for m in RE_DIARY_PERSON.finditer(text):
        if any(a <= m.start("name") < b for a, b in taken) or int(m.group("no")) in numbered:
            continue
        name, alias = _split_alias(m.group("name"))
        name = re.sub(r"\s+(?:at|was|and|on)$", "", name)
        if len(name) < 3:
            continue
        out.append(XPerson(name=name, alias=alias, accused_no=int(m.group("no")),
                           span=(m.start("name"), m.end("name")), confidence=0.5))
    return out


def _nearest_item(text: str, start: int, end: int) -> str | None:
    """The item word closest to a quantity: after it ('20 ltrs of ID liquor') preferred, else
    just before it ('NDPL 96 bottles'). Ties go to the more specific vocabulary (list order)."""
    after = text[end: end + 45]
    best: tuple[int, int, str] | None = None
    for rank, (it, rx) in enumerate(RE_ITEMS):
        m = rx.search(after)
        if m and (best is None or (m.start(), rank) < best[:2]):
            best = (m.start(), rank, it)
    if best and best[0] <= 25:
        return best[2]
    before = text[max(0, start - 30): start]
    near_before: tuple[int, int, str] | None = None
    for rank, (it, rx) in enumerate(RE_ITEMS):
        for m in rx.finditer(before):
            dist = len(before) - m.end()
            if near_before is None or (dist, rank) < near_before[:2]:
                near_before = (dist, rank, it)
    if near_before and near_before[0] <= 5:
        return near_before[2]
    return best[2] if best else (near_before[2] if near_before else None)


def extract_seizures(text: str) -> list[XSeizure]:
    out: list[XSeizure] = []
    for q in P.find_quantities(text):
        item = _nearest_item(text, q.start, q.end)
        if item is None:
            continue
        # "One bottle of 180 ml of ... taken as sample" is part of what was seized, not a second seizure.
        rest = text[q.end: q.end + 90].split("\n")[0]
        if re.search(r"(?:taken|drawn|lifted)\s+as\s+(?:a\s+)?samples?", rest, re.I):
            continue
        out.append(XSeizure(item, q.value, q.unit, q.std_value, q.std_unit, q.raw, (q.start, q.end),
                            0.8 if q.std_value is not None else 0.6))
    for m in RE_QTY_TE.finditer(text):
        window = text[m.start(): m.end() + 30]
        item = next((it for it, rx in RE_ITEMS if rx.search(window)), None)
        if item is None:
            continue
        if m.group(1):
            unit = "L" if m.group(2) == "లీటర్ల" else "kg"
            v = float(m.group(1))
            out.append(XSeizure(item, v, unit, v, unit, m.group(0), (m.start(), m.end()), 0.75))
        else:
            n, ml = float(m.group(3)), int(m.group(4))
            out.append(XSeizure(item, n, "bottles", round(n * ml / 1000, 2), "L", m.group(0),
                                (m.start(), m.end()), 0.75))
    # The same quantity often appears twice (facts + property list): keep one per item/quantity.
    seen, uniq = set(), []
    for s in out:
        k = (s.item, s.quantity_std or s.quantity)
        if k not in seen:
            seen.add(k)
            uniq.append(s)
    return uniq


def extract(text: str) -> Extraction:
    ex = Extraction()
    ex.persons = extract_persons(text)
    ex.seizures = extract_seizures(text)
    seen_v = set()
    for norm, a, b, raw in P.find_vehicles(text):
        if norm not in seen_v:
            seen_v.add(norm)
            ex.vehicles.append(XVehicle(norm, raw, (a, b)))
    seen_s = set()
    for s in P.find_sections(text):
        if (s.act_id, s.section) not in seen_s:
            seen_s.add((s.act_id, s.section))
            ex.sections.append(XSection(s.act_id, s.section, s.raw, (s.start, s.end)))
    m = RE_PLACE.search(text)
    if m:
        ex.place = (m.group("place") or m.group("place2") or "").strip()
    ex.crime_no = P.find_crime_no(text)
    d = P.parse_date(text)
    ex.doc_date = d.isoformat() if d else None
    ex.prior_cases = [f"{a}/{b}@{c.strip()}" for a, b, c in RE_PRIOR.findall(text)]
    _apply_fir_form(text, ex)
    return ex


def _apply_fir_form(text: str, ex: Extraction) -> None:
    """When the text is the department's numbered FIR form, trust its labelled items: the accused
    list (item 7), Act and sections (item 2), place (item 5) and FIR number and date (item 1)."""
    from ufir.extract.fir_form import parse_fir_form

    form = parse_fir_form(text)
    if form is None:
        return
    ex.form = form.as_dict()
    if form.accused:
        ex.persons = form.accused
    if form.layout == "typed":
        # The heading "(Under Section 173 BNSS-2023)" names the law the form is under, not a charge.
        head_end = re.search(r"(?im)^[ \t]*District\b", text)
        if head_end:
            ex.sections = [s for s in ex.sections if not (s.span and s.span[0] < head_end.start())]
    have ={(s.act_id, s.section) for s in ex.sections}
    ex.sections += [s for s in form.sections if (s.act_id, s.section) not in have]
    f = form.fields
    # On the typed form a blank address stays blank: the free-text guess would pick up a label.
    ex.place = f.get("address") or (None if form.layout == "typed" else ex.place)
    m = re.match(r"\s*(\d{1,4})(?:\s*/\s*(\d{4}))?", f.get("fir_no") or "")
    year = (m.group(2) if m else None) or f.get("year")
    if m and year and str(year).isdigit():
        ex.crime_no = (m.group(1), int(year))
    d = P.parse_date(f.get("fir_date") or "")
    if d:
        ex.doc_date = d.isoformat()


def parse_accused_field(text: str) -> list[XPerson]:
    """Register 'accused' field: 'A1: <entry>; A2: <entry>' (separators vary)."""
    parts = re.split(r"(?:^|[;|\n])\s*A(\d{1,2})\s*:\s*", text)
    out = []
    # parts = ['', '1', 'entry', '2', 'entry', ...]
    for i in range(1, len(parts) - 1, 2):
        no, entry = int(parts[i]), parts[i + 1].strip()
        found = extract_persons(entry)
        if found:
            p = found[0]
            p.accused_no = no
            out.append(p)
        else:
            name, alias = _split_alias(re.split(r",", entry)[0])
            out.append(XPerson(name=name, alias=alias, accused_no=no, confidence=0.3))
    return out
