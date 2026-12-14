"""Reader for the department's official FIR forms.

Two layouts were supplied. The first (November 2026) is the standard form of 15 numbered items:
item 1 holds the district, station, year, FIR number and date; item 2 the Act and sections; item 7
the accused; item 12 the narrative. The second (December 2026), headed "Under Section 173
BNSS-2023", carries the same information as labelled lines without numbers. Both are read into the
same fields, and what was left blank is reported under the same 15 item names.

Free-text FIRs are handled by ufir.extract.rules; this module only recognises the two forms.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ufir.extract.rules import XPerson, XSection, extract_persons
from ufir.nlp import parsers as P

RE_TITLE = re.compile(r"FIRST\s+INFORMATION\s+REPORT", re.I)
RE_ITEM = re.compile(r"^[ \t]*(\d{1,2})\.[ \t]*", re.M)
# Blanks are printed as underscores, which count as word characters, so labels are not closed with \b.
RE_SIGNATURE = re.compile(r"\b1\.\s*District.{0,200}?(?:Police\s+Station|P\.\s?S\.)", re.I | re.S)
RE_ROMAN = re.compile(r"^[ \t]*(?:[ivxIVX]{1,4}|[Aa]-?\d{1,2}|\d{1,2})[.):][ \t]*", re.M)
RE_HINT = re.compile(r"\[[^\]\n]*\]")
BLANK = re.compile(r"^[\s_.…\-:/]*$")

# The 15 items, with the short name used when one is reported as blank.
ITEM_NAMES = {
    1: "District, station, year, FIR number and date",
    2: "Act and sections",
    3: "Date and time of occurrence, and of information received",
    4: "Type of information (written or oral)",
    5: "Place of occurrence",
    6: "Complainant / informant",
    7: "Accused particulars",
    8: "Reasons for delay in reporting",
    9: "Particulars of properties",
    10: "Total value of property",
    11: "Inquest report / U.D. case number",
    12: "FIR contents",
    13: "Action taken",
    14: "Signature of the complainant / informant",
    15: "Date and time of dispatch to the court",
}
# Items an FIR cannot do without. The others may properly be blank (for example no delay, no inquest).
REQUIRED_ITEMS = (1, 2, 3, 5, 6, 7, 12)


@dataclass
class FirForm:
    fields: dict[str, str | None] = field(default_factory=dict)
    accused: list[XPerson] = field(default_factory=list)
    sections: list[XSection] = field(default_factory=list)
    contents: str | None = None
    contents_span: tuple[int, int] | None = None
    items_present: list[int] = field(default_factory=list)
    blank_items: list[int] = field(default_factory=list)
    layout: str = "numbered"  # or "typed"

    @property
    def missing_required(self) -> list[str]:
        return [f"Item {n}: {ITEM_NAMES[n]}" for n in REQUIRED_ITEMS if n in self.blank_items]

    def as_dict(self) -> dict:
        return {"fields": self.fields, "contents": self.contents,
                "blank_items": [{"item": n, "name": ITEM_NAMES[n], "required": n in REQUIRED_ITEMS}
                                for n in self.blank_items],
                "missing_required": self.missing_required}


def is_fir_form(text: str) -> bool:
    head = text[:1500]
    return bool(RE_TITLE.search(head) and (RE_SIGNATURE.search(head) or RE_TYPED.search(head)))


# --- The typed form supplied in December 2026: labelled lines, not numbered items ---------------------

RE_TYPED = re.compile(r"P\s*&\s*E\s+Station.{0,300}?FIR\s*No\.?\s*&\s*Year", re.I | re.S)
# A value ends at the end of its line, or where a second label starts on the same line.
NEXT_LABEL = r"(?=[ \t]{2,}[A-Za-z][A-Za-z()/. &-]{1,24}?[ \t]*:|[ \t]*$)"


def _field(text: str, label: str, a: int = 0, b: int | None = None) -> tuple[str | None, tuple[int, int] | None]:
    """The value after 'Label :' within text[a:b], and where it sits."""
    rx = re.compile(rf"(?:^[ \t]*|[ \t]{{2,}})(?:{label})[ \t]*:[ \t]*(?P<v>.*?){NEXT_LABEL}", re.I | re.M)
    m = rx.search(text, a, len(text) if b is None else b)
    return (_clean(m.group("v")), m.span("v")) if m else (None, None)


def _find(text: str, pattern: str, a: int = 0) -> int:
    m = re.compile(pattern, re.I | re.M).search(text, a)
    return m.start() if m else len(text)


def _date_time(value: str | None) -> tuple[str | None, str | None]:
    """'10-12-2026, 06:30 hrs' -> ('10-12-2026', '06:30 hrs')."""
    if not value:
        return None, None
    d, _, t = value.partition(",")
    return _clean(d), _clean(t)


def _parse_typed_form(text: str) -> FirForm:
    form = FirForm(items_present=list(ITEM_NAMES), layout="typed")
    f = form.fields
    occ = _find(text, r"Occurrence\s+of\s+offence")
    info = _find(text, r"Information\s+received", occ)
    place = _find(text, r"Place\s+of\s+occurrence", info)
    comp = _find(text, r"^[ \t]*Complainant\b", place)
    accused = _find(text, r"Details\s+of\s+known", comp)
    props = _find(text, r"Reasons\s+for\s+delay", accused)
    contents = _find(text, r"First\s+Information\s+Contents", props)
    action = _find(text, r"^[ \t]*Action\s+taken", contents)

    f["district"] = _field(text, r"District", 0, occ)[0]
    f["station"] = _field(text, r"P\s*&\s*E\s+Station", 0, occ)[0]
    f["fir_no"] = _field(text, r"FIR\s*No\.?\s*&\s*Year", 0, occ)[0]
    m = re.search(r"/\s*(\d{4})", f["fir_no"] or "")
    f["year"] = m.group(1) if m else None
    f["fir_date"], _ = _date_time(_field(text, r"Date\s*&\s*Time", 0, occ)[0])
    f["occurrence_date"], f["occurrence_time"] = _date_time(_field(text, r"Date\s*&\s*Time\s+from", occ, info)[0])
    f["info_received_date"], f["info_received_time"] = _date_time(_field(text, r"Date\s*&\s*Time", info, place)[0])
    f["gd_entry_no"] = _field(text, r"GD\s+Entry\s+Ref\.?\s*No\.?", info, place)[0]
    _, f["gd_time"] = _date_time(_field(text, r"GD\s+Date\s*&\s*Time", info, place)[0])
    kind = _field(text, r"Type\s+of\s+Information", info, comp)[0] or ""
    written, oral = bool(re.search(r"written", kind, re.I)), bool(re.search(r"oral", kind, re.I))
    f["info_type"] = None if written == oral else ("Written" if written else "Oral")
    direction = _field(text, r"Direction\s+and\s+Distance(?:\s+from\s+P\s*&\s*E\s+Station)?", place, comp)[0]
    f["direction_distance"] = _clean(re.sub(r"(?i)\s*from\s+P\s*&\s*E\s+Station\s*$", "", direction or ""))
    f["beat_no"] = None
    f["address"] = _field(text, r"Address", place, comp)[0]
    f["other_station"] = _field(text, r"In\s+case[^\n:]*?P\s*&\s*E\s+Station\s+Name", place, comp)[0]
    f["other_district"] = None
    f["complainant_name"] = _field(text, r"Name", comp, accused)[0]
    father = _field(text, r"Guardian\s+Name", comp, accused)[0]
    f["complainant_father"] = _clean(re.sub(r"(?i)^\s*[SDW]/o\.?\s*", "", father or ""))
    f["complainant_birth"] = _field(text, r"Date\s+of\s+Birth", comp, accused)[0]
    f["complainant_nationality"] = _field(text, r"Nationality", comp, accused)[0]
    f["complainant_address"] = _field(text, r"Address", comp, accused)[0]
    f["delay_reasons"] = _field(text, r"Reasons\s+for\s+delay\s+in\s+reporting(?:,\s*if\s+any)?", props, contents)[0]
    f["property_value"] = _field(text, r"Total\s+value\s+of\s+the\s+properties\s+involved", props, contents)[0]
    f["inquest"] = _field(text, r"Inquest\s+Report[^\n:]*", props, contents)[0]
    f["dispatch_to_court"] = _field(text, r"Date\s+and\s+time\s+of\s+dispatch\s+to\s+the\s+court", action)[0]
    pm = re.compile(r"Particulars\s+of\s+properties\s+involved[^\n]*\n(?P<v>.*?)(?=^[ \t]*Total\s+value|\Z)",
                    re.I | re.S | re.M).search(text, props, contents)
    f["property"] = _clean(re.sub(r"\s*\n\s*", "; ", pm.group("v").strip())) if pm else None

    # Act and sections, on the one line of the header.
    _, span = _field(text, r"Acts?\s*&\s*Sections?", 0, occ)
    seen = set()
    if span:
        # The line gives the sections without "u/s"; the section finder expects it.
        value = text[span[0]:span[1]]
        lead = "" if re.match(r"\s*(?:u/s|under\s+sec)", value, re.I) else "u/s "
        for s in P.find_sections(lead + value):
            if (s.act_id, s.section) not in seen:
                seen.add((s.act_id, s.section))
                form.sections.append(XSection(s.act_id, s.section, value.strip(), span))
    f["acts_sections"] = "; ".join(f"{s.section} {s.act_id}" for s in form.sections) or None

    # One block per accused, each starting at "Accused S.No".
    starts = [m.start() for m in re.finditer(r"(?im)^[ \t]*Accused\s+S\.?\s*No", text[accused:props])]
    for i, st in enumerate(starts):
        a, b = accused + st, accused + (starts[i + 1] if i + 1 < len(starts) else props - accused)
        name, nspan = _field(text, r"Name", a, b)
        if not name:
            continue
        no = re.search(r"A\s*-?\s*(\d{1,2})", _field(text, r"Accused\s+S\.?\s*No\.?", a, b)[0] or "")
        age = re.search(r"\d{1,3}", _field(text, r"Age", a, b)[0] or "")
        form.accused.append(XPerson(
            name=name, father=_field(text, r"Guardian\s+Name", a, b)[0], age=int(age.group(0)) if age else None,
            village=_field(text, r"Village", a, b)[0], alias=_field(text, r"Aliases?\s+Name", a, b)[0],
            accused_no=int(no.group(1)) if no else len(form.accused) + 1, span=nspan, confidence=0.9))

    cm = re.compile(r"First\s+Information\s+Contents[^\n]*\n", re.I).search(text, contents)
    if cm:
        body = text[cm.end():action]
        form.contents = _clean(body) and body.strip()
        form.contents_span = (cm.end(), action)
    filled = {
        1: all(f.get(k) for k in ("district", "station", "fir_no", "fir_date")),
        2: bool(form.sections),
        3: bool(f.get("occurrence_date") and f.get("info_received_date")),
        4: bool(f.get("info_type")),
        5: bool(f.get("address") or f.get("direction_distance")),
        6: bool(f.get("complainant_name")),
        7: bool(form.accused),
        8: bool(f.get("delay_reasons")),
        9: bool(f.get("property")),
        10: bool(f.get("property_value")),
        11: bool(f.get("inquest")),
        12: bool(form.contents),
        15: bool(f.get("dispatch_to_court")),
    }
    form.blank_items = [n for n in sorted(filled) if not filled[n]]
    return form


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    v = RE_HINT.sub(" ", value)
    v = re.sub(r"_{2,}|…+|\.{3,}", " ", v)
    v = re.sub(r"\s+", " ", v).strip(" :;,-\t")
    return None if BLANK.match(v) else v


def _split_items(text: str) -> dict[int, tuple[int, int]]:
    """Character range of each numbered item. Numbers must rise, so the '1.-4.' options listed
    under item 13 are not mistaken for new items."""
    starts: list[tuple[int, int, int]] = []  # (item number, start of the item's text, start of its line)
    prev = 0
    for m in RE_ITEM.finditer(text):
        n = int(m.group(1))
        if prev < n <= 15 and n - prev <= 3:
            starts.append((n, m.end(), m.start()))
            prev = n
    out = {}
    for i, (n, a, _) in enumerate(starts):
        out[n] = (a, starts[i + 1][2] if i + 1 < len(starts) else len(text))
    return out


def _labelled(segment: str, labels: list[tuple[str, str]]) -> dict[str, str | None]:
    """Values that follow each label, in order: text up to the next label or the end of the line."""
    found: list[tuple[str, int, int]] = []
    pos = 0
    for key, pattern in labels:
        m = re.compile(pattern, re.I).search(segment, pos)
        if m:
            found.append((key, m.start(), m.end()))
            pos = m.end()
    out: dict[str, str | None] = {key: None for key, _ in labels}
    for i, (key, _, end) in enumerate(found):
        stop = found[i + 1][1] if i + 1 < len(found) else len(segment)
        nl = segment.find("\n", end, stop)
        value = _clean(segment[end: nl if nl != -1 else stop])
        if not value and nl != -1:
            # Handwritten forms often have the entry on the line below its label ("a. Name" / "K. Suresh, ...").
            nxt = segment.find("\n", nl + 1, stop)
            below = segment[nl + 1: nxt if nxt != -1 else stop]
            if below.strip() and not re.match(r"\s*(?:[a-h]\.|\d{1,2}\.|[ivx]+\.)\s", below):  # not "b. ..." or "7. ..."
                value = _clean(below)
        out[key] = value
    return out


def _accused(text: str, a: int, b: int) -> list[XPerson]:
    """Accused listed under item 7, numbered in the order written (i, ii, ... or A1, A2, ...)."""
    nl = text.find("\n", a, b)
    body_start = a if nl == -1 else nl + 1
    block = text[body_start:b]
    people = extract_persons(block)
    out: list[XPerson] = []
    if people:
        for no, p in enumerate(sorted(people, key=lambda x: x.span[0] if x.span else 0), 1):
            if p.span:
                p.span = (p.span[0] + body_start, p.span[1] + body_start)
            p.accused_no = no
            p.role = "accused"
            out.append(p)
        return out
    # Names only, one per line.
    no = 0
    for line in re.finditer(r"[^\n]+", block):
        raw = RE_ROMAN.sub("", line.group(0))
        name = _clean(raw)
        if not name or re.match(r"(?i)also recorded as|unknown|not known|nil\b", name):
            continue
        no += 1
        start = body_start + line.start() + (len(line.group(0)) - len(line.group(0).lstrip()))
        out.append(XPerson(name=name.split(",")[0].strip(), accused_no=no,
                           span=(start, body_start + line.end()), confidence=0.4))
    return out


def _sections(text: str, a: int, b: int) -> list[XSection]:
    """Item 2 names the Act first and the sections after it, the reverse of running text."""
    out, seen = [], set()
    for m in re.finditer(r"Acts?(?![A-Za-z])[ \t]*[:_]*(?P<act>[^\n]*?)Sections?(?![A-Za-z])[ \t]*[:_]*(?P<secs>[^\n]*)", text[a:b], re.I):
        act_id = next((aid for aid, rx in P.RE_ACTS if rx.search(m.group("act"))), None)
        if not act_id:
            continue
        for sm in P.RE_SECTION_REF.finditer(m.group("secs")):
            sec = sm.group(1) + re.sub(r"\s+", "", sm.group(2) or "")
            if (act_id, sec) not in seen:
                seen.add((act_id, sec))
                out.append(XSection(act_id, sec, m.group(0).strip(), (a + m.start(), a + m.end())))
    return out


def parse_fir_form(text: str) -> FirForm | None:
    """Read an official-format FIR. Returns None when the text is not that form."""
    if not is_fir_form(text):
        return None
    if not RE_SIGNATURE.search(text[:1500]):
        return _parse_typed_form(text)
    items = _split_items(text)
    form = FirForm(items_present=sorted(items))
    f = form.fields

    def seg(n: int) -> str:
        return text[items[n][0]: items[n][1]] if n in items else ""

    f.update(_labelled(seg(1), [("district", r"District"), ("station", r"Police\s+Station|P\.\s?S\."),
                                 ("year", r"Year"), ("fir_no", r"FIR\s*No\.?"), ("fir_date", r"Date")]))
    f.update(_labelled(seg(3), [("occurrence_date", r"Occurrence\s+of\s+offence\s*:?\s*Date"),
                                 ("occurrence_time", r"Time(?:\s+Period)?"),
                                 ("info_received_date", r"Information\s+received[^\n]*?Date"),
                                 ("info_received_time", r"Time"),
                                 ("gd_entry_no", r"General\s+Diary[^\n]*?Entry\s*No\.?"), ("gd_time", r"Time")]))
    info = _clean(re.sub(r"(?i)type\s+of\s+information", "", seg(4)))
    written, oral = bool(re.search(r"written", info or "", re.I)), bool(re.search(r"oral", info or "", re.I))
    f["info_type"] = None if written == oral else ("Written" if written else "Oral")
    f.update(_labelled(seg(5), [("direction_distance", r"Direction\s+and\s+distance\s+from\s+P\.?\s?S\.?"),
                                 ("beat_no", r"Beat\s*No\.?"), ("address", r"Address"),
                                 ("other_station", r"Name\s+of\s+Police\s+Station"),
                                 ("other_district", r"District")]))
    f.update(_labelled(seg(6), [("complainant_name", r"\bName"),
                                 ("complainant_father", r"Father.?s?\s*/\s*Husband.?s?\s+Name"),
                                 ("complainant_birth", r"Date\s*/\s*Year\s+of\s+Birth"),
                                 ("complainant_nationality", r"Nationality"),
                                 ("complainant_address", r"Address")]))
    for key, n, label in (("delay_reasons", 8, r"complainant\s*/\s*informant"),
                          ("property", 9, r"propert(?:y|ies)(?:\s+stolen)?"),
                          ("property_value", 10, r"property(?:\s+stolen)?"),
                          ("inquest", 11, r"if\s+any"), ("dispatch_to_court", 15, r"court")):
        m = re.search(label, seg(n), re.I)
        f[key] = _clean(seg(n)[m.end():]) if m else None

    if 2 in items:
        form.sections = _sections(text, *items[2])
        f["acts_sections"] = "; ".join(
            f"{s.section} {s.act_id}" for s in form.sections) or None
    if 7 in items:
        form.accused = _accused(text, *items[7])
    if 12 in items:
        a, b = items[12]
        m = re.match(r"\s*FIR\s+Contents\s*:?", text[a:b], re.I)
        start = a + (m.end() if m else 0)
        body = text[start:b]
        form.contents = _clean(body) and body.strip()
        form.contents_span = (start, b)
    filled = {
        1: all(f.get(k) for k in ("district", "station", "fir_no", "fir_date")),
        2: bool(form.sections),
        3: bool(f.get("occurrence_date") and f.get("info_received_date")),
        4: bool(f.get("info_type")),
        5: bool(f.get("address") or f.get("direction_distance")),
        6: bool(f.get("complainant_name")),
        7: bool(form.accused),
        8: bool(f.get("delay_reasons")),
        9: bool(f.get("property")),
        10: bool(f.get("property_value")),
        11: bool(f.get("inquest")),
        12: bool(form.contents),
        15: bool(f.get("dispatch_to_court")),
    }
    # Items 13 (which printed option was chosen) and 14 (a signature) cannot be read from text.
    form.blank_items = [n for n in sorted(filled) if not filled[n]]
    return form
