"""Load the department's test register (TESTDATA.xlsx) as its own data set.

One row of the spreadsheet is one case. The row is stored as given: nothing is guessed and nothing
is filled in. The only tidying is of spelling, so that the same thing written in different ways can
be counted together:

- the section of law ("7B r/w 8B", "7-B r/w 8-B" and "7 (B) r/w 8(B)" are one charge), with the
  text exactly as written kept beside it
- village and mandal names from the place of offence

Accused are masked by the department ("Test Accused-1281"). The labels are kept as written and are
not treated as identities, so no repeat-offender or network analysis is run on this data set.
"""

from __future__ import annotations

import io
import json
import re
import statistics
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy import text as sql
from sqlalchemy.orm import Session

from ufir import audit, datasets
from ufir.config import REPO_ROOT, Settings
from ufir.db.models import (
    Case,
    CaseEvent,
    CaseSection,
    CaseVehicle,
    District,
    Draft,
    Mandal,
    PersonMention,
    RiskScore,
    Seizure,
    Station,
    Suggestion,
    User,
    Vehicle,
    Village,
)
from ufir.legal import catalogue, lookup
from ufir.nlp import parsers as P

DATASET = "dept"
DISTRICT_IDS = {"east godavari": "EG", "eluru": "ELR"}

ACTS = [
    (re.compile(r"AP\s+Prohibition\s+Act,?\s*1995", re.I), "APPA1995"),
    (re.compile(r"AP\s+Excise\s+Act,?\s*1968", re.I), "APEA1968"),
    (re.compile(r"NDPS\s+Act,?\s*1985", re.I), "NDPS1985"),
    (re.compile(r"AP\s+Intoxicating\s+Liquors\s+\(Prohibition\s+of\s+Advertisements\)\s+Act,?\s*1978", re.I), "APILPA1978"),
]
ACT_NAMES = {"APPA1995": "AP Prohibition Act, 1995", "APEA1968": "AP Excise Act, 1968", "NDPS1985": "NDPS Act, 1985",
             "APILPA1978": "AP Intoxicating Liquors (Prohibition of Advertisements) Act, 1978"}
RE_ACT = re.compile("|".join(f"(?P<a{i}>{rx.pattern})" for i, (rx, _) in enumerate(ACTS)), re.I)
# Rules and orders cited beside the sections. They are kept as text and are not sections of an Act.
RE_RULE = re.compile(
    r"(?:&\s*|r/w\.?\s*)?(?:"
    r"Rule\s+\d+[\w()]*(?:\s*\(clause\s*\d+\))?(?:\s*(?:,|and)\s*(?:Rule\s+)?\d+)*\s+of\s+[Tt]he\s+Andhra\s+Pradesh\s+Excise\s*\(.*?\)\s*Rules?(?:,\s*\d{4})?"
    r"|Clause\s+\d+\s+of\s+The\s+Gur\s*\(Regulation\s+of\s+Use\)\s+Order,\s*\d{4}"
    r"|\d+\s+GUR\s*\(Regulation\s+of\s+use\)\s+order,\s*\d{4},?"
    r"|Rule\s+\d+(?:\s*\(clause\s*\d+\))?(?:\s+and\s+\d+)?"
    r")", re.I | re.S)
RE_SECTION = re.compile(r"(?<![\w(])(\d{1,3})(?!\d)\s*(?:-\s*([A-Za-z])(?![a-z])|([A-Z])(?![a-z]))?((?:\s*\([^()]{1,6}\))*)")
RE_ACCUSED = re.compile(r"A-\s*(\d+)\s*-\s*")
RE_ITEM = re.compile(r"(.+?)\s*:\s*([\d.]+)\s*([A-Za-z.]+)\s*$")
UNITS = {"lts": ("L", "L"), "kgs": ("kg", "kg"), "no": ("No", None)}


# --- Pure parsing (no database) -------------------------------------------------------------------


def _clean(v) -> str:
    return "" if v is None else re.sub(r"[ \t ]+", " ", str(v)).strip()


def norm_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def title_name(name: str) -> str:
    """'RAJAMAHENDRAVARAM (NORTH)' -> 'Rajamahendravaram (North)'."""
    return re.sub(r"[A-Za-z]+", lambda m: m.group(0).capitalize(), name.strip())


def parse_station(cell: str) -> tuple[str, str]:
    """'DEVARAPALLI\\nEast Godavari District' -> ('Devarapalli', 'East Godavari')."""
    parts = [p.strip() for p in re.split(r"[\r\n]+", cell) if p.strip()]
    station = title_name(parts[0]) if parts else ""
    district = re.sub(r"\s+District$", "", parts[1], flags=re.I).strip() if len(parts) > 1 else ""
    return station, district


def parse_crime(cell: str) -> tuple[str, int, date | None]:
    """'32/2025\\n03-01-2025' -> ('32', 2025, date(2025, 1, 3))."""
    m = re.search(r"(\d+)\s*/\s*(\d{4})", cell)
    if not m:
        raise ValueError(f"no crime number in {cell!r}")
    d = re.search(r"(\d{2})-(\d{2})-(\d{4})", cell)
    on = date(int(d.group(3)), int(d.group(2)), int(d.group(1))) if d else None
    return m.group(1), int(m.group(2)), on


def parse_place(cell: str) -> tuple[str | None, str | None]:
    """The last two comma-separated parts are the village and the mandal. '-' means not given."""
    parts = [p.strip() for p in cell.split(",")]
    if len(parts) < 2:
        return None, None
    village, mandal = parts[-2], parts[-1]
    blank = lambda x: (not x) or set(x) <= set("-0. ")  # noqa: E731
    return (None if blank(village) else village), (None if blank(mandal) else mandal)


@dataclass
class DAccused:
    accused_no: int
    name: str
    village: str | None
    mandal: str | None
    address: str
    status: str


def parse_accused(cell: str, status: str) -> tuple[list[DAccused], str | None]:
    """'A-1 - Test Accused-1281, R/o Gopavaram (V), Gopalapuram (M).' -> one accused.

    Cells such as 'UDC' or 'Un-Known' name nobody; the text is returned as a note instead."""
    cell = _clean(cell.replace("\n", " "))
    marks = list(RE_ACCUSED.finditer(cell))
    if not marks:
        return [], (cell or None)
    out = []
    for i, m in enumerate(marks):
        body = cell[m.end(): marks[i + 1].start() if i + 1 < len(marks) else len(cell)].strip(" ,;.")
        name, _, addr = body.partition(", R/o")
        if not addr:
            name, _, addr = body.partition(" R/o")
        addr = addr.strip(" ,.")
        vm = re.match(r"(.*?)\s*\(V\)\s*,?\s*(.*?)\s*\(M\)", addr)
        out.append(DAccused(int(m.group(1)), name.strip(" ,."), (vm.group(1).strip() or None) if vm else None,
                            (vm.group(2).strip() or None) if vm else None, addr, status))
    return out, None


@dataclass
class DItem:
    item: str
    quantity: float
    unit: str
    std_unit: str | None
    raw: str


def parse_items(cell: str) -> list[DItem]:
    """'Fermented Jaggery Wash : 6300.000 Lts, Illicitly Distilled - Liquor : 35.000 Lts'."""
    out = []
    for part in re.split(r",\s*(?=[A-Z])", _clean(cell.replace("\n", " "))):
        m = RE_ITEM.match(part.strip())
        if not m:
            continue
        unit, std = UNITS.get(m.group(3).lower().rstrip("."), (m.group(3), None))
        out.append(DItem(m.group(1).strip(), float(m.group(2)), unit, std, part.strip()))
    return out


def _has_clauses(act_id: str, num: str) -> bool:
    return any(a == act_id and s.startswith(f"{num}(") for a, s in catalogue()["by_key"])


def norm_section(act_id: str, num: str, hyphen: str | None, letter: str | None, parens: str) -> str:
    """One standard spelling of a section. The verified catalogue decides between a lettered
    section ('7-B') and a clause ('8(a)'): '7 (B)' and '7B' are section 7-B, because section 7 has
    no clauses and section 7-B exists; '8 (a)' stays clause (a) of section 8."""
    by_key = catalogue()["by_key"]
    base = num
    letter = hyphen or letter
    groups = re.findall(r"\(([^()]+)\)", parens or "")
    if letter:
        base = f"{num}-{letter.upper()}"
    elif groups and re.fullmatch(r"[A-Za-z]", groups[0].strip()):
        g = groups[0].strip()
        lettered = (act_id, f"{num}-{g.upper()}") in by_key
        if lettered and (g.isupper() or not _has_clauses(act_id, num)):
            base, groups = f"{num}-{g.upper()}", groups[1:]
    return base + "".join(f"({g.strip().replace(' ', '')})" for g in groups)


def _natural(s: str) -> list:
    return [int(t) if t.isdigit() else t for t in re.findall(r"\d+|\D+", s)]


@dataclass
class Charge:
    """A section-of-law cell, read into one standard spelling."""

    sections: list[tuple[str, str, str]] = field(default_factory=list)  # (act_id, section, as written)
    rules: list[str] = field(default_factory=list)
    text: str = ""


def parse_sections(cell: str) -> Charge:
    """'u/s - r/w 7 (B) r/w 8(B), 7B r/w 8A of AP Prohibition Act, 1995' ->
    7-B r/w 8-B, 7-B r/w 8-A of AP Prohibition Act, 1995."""
    text = _clean(cell.replace("\n", " "))
    ch = Charge()
    for m in RE_RULE.finditer(text):
        ch.rules.append(re.sub(r"^(?:&|r/w)\s*", "", m.group(0).strip(" ,&")).strip())
    body = RE_RULE.sub(" ", text)
    body = re.sub(r"^\s*u/s\b", "", body, flags=re.I)
    pos, parts = 0, []
    for m in RE_ACT.finditer(body):
        act_id = next(ACTS[i][1] for i in range(len(ACTS)) if m.group(f"a{i}"))
        seg = body[pos:m.start()]
        seg = re.sub(r"\bof\s*$", "", seg.strip(" &,")).strip()
        pos = m.end()
        chains: list[str] = []
        head: str | None = None
        for chain in re.split(r"\s*(?:,|&)\s*(?=\d|-)", seg):
            secs = []
            for sm in RE_SECTION.finditer(chain):
                sec = norm_section(act_id, sm.group(1), sm.group(2), sm.group(3), sm.group(4))
                secs.append(sec)
                if not any(a == act_id and s == sec for a, s, _ in ch.sections):
                    ch.sections.append((act_id, sec, sm.group(0).strip()))
            secs = list(dict.fromkeys(secs))
            if len(secs) > 1:
                head = secs[0]
            elif len(secs) == 1 and head and secs[0] != head:
                # '7-B r/w 8-A, 8-B' reads as 7-B r/w 8-A and 7-B r/w 8-B.
                secs = [head, secs[0]]
            if secs:
                chains.append(" r/w ".join(secs))
        # The order the charges were typed in carries no meaning, so one order is used throughout.
        chains = sorted(dict.fromkeys(chains), key=_natural)
        if chains:
            parts.append(f"{', '.join(chains)} of {ACT_NAMES[act_id]}")
    ch.text = " & ".join(parts)
    if ch.rules:
        ch.text = (ch.text + " & " if ch.text else "") + "; ".join(ch.rules)
    return ch


@dataclass
class DRow:
    sno: int
    station: str
    district: str
    crime_no: str
    year: int
    on: date | None
    place: str
    village: str | None
    mandal: str | None
    nature: str
    sections_raw: str
    charge: Charge
    detected_by: str
    accused: list[DAccused]
    accused_note: str | None
    description: str
    items: list[DItem]
    litres: float
    kgs: float
    nos: float
    vehicles: int
    lat: float | None
    lon: float | None


def _num(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def parse_row(r: tuple) -> DRow:
    r = tuple(r) + (None,) * (17 - len(r))
    station, district = parse_station(_clean(r[1]) if r[1] is None else str(r[1]))
    crime_no, year, on = parse_crime(str(r[2]))
    place = _clean(str(r[3] or "").replace("\n", " "))
    village, mandal = parse_place(place)
    arrested, note_a = parse_accused(str(r[7] or ""), "arrested")
    wanted, note_b = parse_accused(str(r[8] or ""), "to_be_arrested")
    accused = arrested + wanted
    # 'A-0' is used where a single accused was not numbered; give every accused a number of their own.
    used: set[int] = set()
    for a in accused:
        if a.accused_no <= 0 or a.accused_no in used:
            a.accused_no = next(n for n in range(1, 99) if n not in used and not any(x.accused_no == n for x in accused))
        used.add(a.accused_no)
    lat, lon = (_num(r[15]) or None), (_num(r[16]) or None)
    return DRow(
        sno=int(r[0]), station=station, district=district, crime_no=crime_no, year=year, on=on, place=place,
        village=village, mandal=mandal, nature=_clean(str(r[4] or "").replace("\n", " ")),
        sections_raw=_clean(str(r[5] or "").replace("\n", " ")), charge=parse_sections(str(r[5] or "")),
        detected_by=_clean(str(r[6] or "").replace("\n", " ")), accused=accused, accused_note=note_a or note_b,
        description=_clean(str(r[9] or "").replace("\n", " ")), items=parse_items(str(r[10] or "")),
        litres=_num(r[11]), kgs=_num(r[12]), nos=_num(r[13]), vehicles=int(_num(r[14])), lat=lat, lon=lon,
    )


# --- Reading the file -----------------------------------------------------------------------------


def find_source(settings: Settings) -> Path | None:
    """The spreadsheet itself, or the zip the department sent it in."""
    if settings.dept_source and Path(settings.dept_source).exists():
        return Path(settings.dept_source)
    for folder in (settings.data_dir / "dept", REPO_ROOT / "DatSets", REPO_ROOT / "Datasets", REPO_ROOT):
        if not folder.is_dir():
            continue
        for p in sorted(folder.glob("*.xlsx")):
            if "testdata" in p.name.lower():
                return p
        for p in sorted(folder.glob("*.zip")):
            try:
                with zipfile.ZipFile(p) as z:
                    if any(n.lower().endswith("testdata.xlsx") for n in z.namelist()):
                        return p
            except zipfile.BadZipFile:
                continue
    return None


def read_sheet(path: Path) -> tuple[list[tuple], dict | None]:
    """Data rows of the first sheet (those whose first cell is a serial number), and the sheet's own
    'Total:-' row if it has one, so our totals can be checked against the department's."""
    import openpyxl

    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as z:
            name = next(n for n in z.namelist() if n.lower().endswith("testdata.xlsx"))
            stream: io.BytesIO | Path = io.BytesIO(z.read(name))
    else:
        stream = path
    wb = openpyxl.load_workbook(stream, read_only=True, data_only=True)
    try:
        rows, total = [], None
        for r in wb.worksheets[0].iter_rows(values_only=True):
            if r and isinstance(r[0], int):
                rows.append(r)
            elif r and any(isinstance(x, str) and x.strip().lower().startswith("total") for x in r) and len(r) >= 15:
                total = {"litres": _num(r[11]), "kgs": _num(r[12]), "nos": _num(r[13]), "vehicles": _num(r[14])}
        return rows, total
    finally:
        wb.close()


def read_rows(path: Path) -> list[tuple]:
    return read_sheet(path)[0]


# --- Loading --------------------------------------------------------------------------------------


def _median(vals: list[float]) -> float | None:
    return round(statistics.median(vals), 6) if vals else None


def clear(session: Session) -> None:
    """Remove the register rows of this data set. Cases entered through the portal are kept."""
    ids = list(session.scalars(select(Case.id).where(Case.dataset == DATASET, Case.origin == "register")))
    for i in range(0, len(ids), 800):
        chunk = ids[i:i + 800]
        for model in (PersonMention, Seizure, CaseSection, CaseVehicle, Suggestion, Draft, CaseEvent):
            session.execute(delete(model).where(model.case_id.in_(chunk)))
        session.execute(sql("DELETE FROM documents_fts WHERE kind = 'case' AND case_id IN (%s)"
                            % ",".join(str(int(x)) for x in chunk)))
        session.execute(delete(Case).where(Case.id.in_(chunk)))
    vids = select(Village.id).join(Mandal, Mandal.id == Village.mandal_id).join(District, District.id == Mandal.district_id) \
        .where(District.dataset == DATASET)
    session.execute(delete(RiskScore).where(RiskScore.entity_type == "village", RiskScore.entity_id.in_(vids)))
    session.flush()


def load(session: Session, path: Path) -> dict:
    """Replace the department data set with the contents of the spreadsheet at `path`."""
    raw, sheet_total = read_sheet(path)
    rows, skipped = [], []
    for r in raw:
        try:
            rows.append(parse_row(r))
        except Exception as e:  # noqa: BLE001 - a row we cannot read is reported, never dropped silently
            skipped.append({"sno": r[0], "error": str(e)})
    clear(session)

    # Districts and stations, with stable ids.
    for name in sorted({r.district for r in rows}):
        did = DISTRICT_IDS.get(name.lower()) or ("D" + re.sub(r"[^A-Z]", "", name.upper())[:5])
        if not session.get(District, did):
            session.add(District(id=did, name_en=name, dataset=DATASET))
        DISTRICT_IDS[name.lower()] = did
    session.flush()
    station_ids: dict[tuple[str, str], str] = {}
    for did in sorted({DISTRICT_IDS[r.district.lower()] for r in rows}):
        names = sorted({r.station for r in rows if DISTRICT_IDS[r.district.lower()] == did})
        for i, name in enumerate(names, 1):
            sid = f"{did}-PS{i:02d}"
            station_ids[(did, name)] = sid
            st = session.get(Station, sid)
            if not st:
                st = Station(id=sid, name=f"Prohibition & Excise Station, {name}", district_id=did, dataset=DATASET)
                session.add(st)
    session.flush()

    # Mandals and villages, from the place of offence. Spelling variants of one name share a key.
    mandal_names: dict[tuple[str, str], Counter] = defaultdict(Counter)
    village_names: dict[tuple[str, str, str], Counter] = defaultdict(Counter)
    for r in rows:
        did = DISTRICT_IDS[r.district.lower()]
        if r.mandal:
            mandal_names[(did, norm_key(r.mandal))][title_name(r.mandal)] += 1
            if r.village:
                village_names[(did, norm_key(r.mandal), norm_key(r.village))][title_name(r.village)] += 1
    mandal_ids: dict[tuple[str, str], str] = {}
    for did in sorted({k[0] for k in mandal_names}):
        keys = sorted(k for k in mandal_names if k[0] == did)
        for i, k in enumerate(keys, 1):
            mid = f"{did}-M{i:02d}"
            mandal_ids[k] = mid
            if not session.get(Mandal, mid):
                session.add(Mandal(id=mid, district_id=did, name_en=mandal_names[k].most_common(1)[0][0]))
    session.flush()
    village_ids: dict[tuple[str, str, str], str] = {}
    per_mandal: dict[str, int] = defaultdict(int)
    for k in sorted(village_names):
        mid = mandal_ids[(k[0], k[1])]
        per_mandal[mid] += 1
        village_ids[k] = f"{mid}-V{per_mandal[mid]:03d}"
    points: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for r in rows:
        did = DISTRICT_IDS[r.district.lower()]
        if r.village and r.mandal and r.lat and r.lon and not is_placeholder_point(r.lat, r.lon):
            points[village_ids[(did, norm_key(r.mandal), norm_key(r.village))]].append((r.lat, r.lon))
    for k, vid in village_ids.items():
        pts = points.get(vid, [])
        v = session.get(Village, vid)
        if not v:
            v = Village(id=vid, mandal_id=mandal_ids[(k[0], k[1])], name_en=village_names[k].most_common(1)[0][0])
            session.add(v)
        v.lat, v.lon = _median([p[0] for p in pts]), _median([p[1] for p in pts])
        v.alt_names = [n for n, _ in village_names[k].most_common()][1:6] or None
    session.flush()
    for k, mid in mandal_ids.items():
        m = session.get(Mandal, mid)
        pts = [p for kk, vid in village_ids.items() if (kk[0], kk[1]) == k for p in points.get(vid, [])]
        m.lat, m.lon = _median([p[0] for p in pts]), _median([p[1] for p in pts])
    # A station's position is not in the data. Where cases lie in the town the station is named
    # after, their middle point is used as an estimate (and labelled as one on drafts).
    for (did, name), sid in station_ids.items():
        town = norm_key(re.sub(r"\(.*?\)", "", name))
        pts = [(r.lat, r.lon) for r in rows if r.village and norm_key(r.village) == town and r.lat and r.lon
               and DISTRICT_IDS[r.district.lower()] == did and not is_placeholder_point(r.lat, r.lon)]
        st = session.get(Station, sid)
        st.lat, st.lon = (_median([p[0] for p in pts]), _median([p[1] for p in pts])) if len(pts) >= 5 else (None, None)

    # Officer accounts for this data set.
    def user(username: str, full_name: str, role: str, station_id: str | None, district_id: str | None) -> None:
        if not session.scalar(select(User.id).where(User.username == username)):
            session.add(User(username=username, full_name=full_name, role=role, station_id=station_id,
                             district_id=district_id, dataset=DATASET))
    user("commissioner_dept", "Commissioner's Office (State)", "state_admin", None, None)
    for did in sorted({k[0] for k in station_ids}):
        d = session.get(District, did)
        user(f"dpeo_{did.lower()}", f"District P&E Officer, {d.name_en}", "district_officer", None, did)
    for (did, name), sid in sorted(station_ids.items(), key=lambda kv: kv[1]):
        short = sid.lower().replace("-ps", "")
        user(f"sho_{short}", f"SHO, {name}", "station_officer", sid, did)
        user(f"pc_{short}", f"Constable, {name}", "constable", sid, did)
    session.flush()

    # Cases.
    vcache = {v.reg_norm: v for v in session.scalars(select(Vehicle))}
    seen_keys: set[str] = set(session.scalars(select(Case.crime_key).where(Case.dataset == DATASET)))
    stats = Counter()
    raw_strings, charges = set(), set()
    for r in rows:
        did = DISTRICT_IDS[r.district.lower()]
        sid = station_ids[(did, r.station)]
        key = f"{sid}/{int(r.crime_no)}/{r.year}"
        if key in seen_keys:
            skipped.append({"sno": r.sno, "error": f"duplicate crime number {key}"})
            continue
        seen_keys.add(key)
        vid = village_ids.get((did, norm_key(r.mandal or ""), norm_key(r.village or "")))
        extra = {"sno": r.sno, "litres": r.litres, "kgs": r.kgs, "nos": r.nos}
        if r.charge.rules:
            extra["rules"] = r.charge.rules
        if r.accused_note:
            extra["accused_note"] = r.accused_note
        case = Case(
            crime_key=key, crime_no=str(int(r.crime_no)), year=r.year, station_id=sid, district_id=did,
            registered_on=r.on, offence_category=r.nature or None, place_text=r.place[:200], village_id=vid,
            lat=r.lat, lon=r.lon, status=None, brief=r.description or None, dataset=DATASET, origin="register",
            sections_text=r.sections_raw[:600], charge_text=r.charge.text[:240] or None,
            detected_by=r.detected_by[:120] or None, vehicles_count=r.vehicles, extra=extra,
        )
        session.add(case)
        session.flush()
        for a in r.accused:
            avid = village_ids.get((did, norm_key(a.mandal or ""), norm_key(a.village or "")))
            session.add(PersonMention(
                case_id=case.id, external_ref=f"DEPT:{key}#A{a.accused_no}", role="accused", accused_no=a.accused_no,
                name_raw=a.name[:200], village_raw=(a.village or "")[:120] or None, village_id=avid,
                source="register", status=a.status, extra={"address": a.address, "mandal": a.mandal}))
            stats[a.status] += 1
        for act_id, sec, as_written in r.charge.sections:
            session.add(CaseSection(case_id=case.id, act_id=act_id, section=sec[:24], raw=as_written[:200],
                                    source="register", valid=lookup(act_id, sec) is not None))
            stats["sections"] += 1
            stats["sections_in_catalogue"] += lookup(act_id, sec) is not None
        for it in r.items:
            if it.std_unit is None:  # a count of violations or samples, not a quantity seized
                continue
            name = "Liquor (public consumption)" if it.item == "Public Consumption" else it.item
            session.add(Seizure(case_id=case.id, item=name[:80], quantity=it.quantity, unit=it.unit,
                                quantity_std=it.quantity, std_unit=it.std_unit, raw=it.raw[:200], source="register"))
            stats["seizures"] += 1
        for norm, _, _, raw_reg in P.find_vehicles(r.description):
            v = vcache.get(norm)
            if v is None:
                v = Vehicle(reg_norm=norm)
                session.add(v)
                session.flush()
                vcache[norm] = v
            session.add(CaseVehicle(case_id=case.id, vehicle_id=v.id, raw=raw_reg[:60]))
            stats["vehicle_numbers"] += 1
        session.execute(
            sql("INSERT INTO documents_fts(kind, ref_id, case_id, body) VALUES ('case', :r, :c, :b)"),
            {"r": case.id, "c": case.id, "b": " | ".join(
                [r.nature, r.place, r.sections_raw, r.charge.text, r.detected_by, r.description,
                 " ".join(a.name for a in r.accused)])})
        stats["cases"] += 1
        raw_strings.add(r.sections_raw)
        charges.add(r.charge.text)
        if not r.charge.sections:
            stats["cases_without_a_section_read"] += 1
        if r.lat and r.lon and is_placeholder_point(r.lat, r.lon):
            stats["placeholder_points"] += 1
        if not vid:
            stats["cases_without_village"] += 1
    session.flush()
    datasets.reset_cache()

    dates = [r.on for r in rows if r.on]
    report = {
        "loaded_at": datetime.now().isoformat(timespec="seconds"),
        "source": path.name,
        "rows_read": len(raw),
        "cases_loaded": stats["cases"],
        "rows_not_loaded": skipped,
        "period": {"from": min(dates).isoformat(), "to": max(dates).isoformat()} if dates else None,
        "districts": len({r.district for r in rows}),
        "stations": len(station_ids),
        "mandals": len(mandal_ids),
        "villages": len(village_ids),
        "cases_by_station": dict(sorted(Counter(f"{r.station}, {r.district}" for r in rows).items())),
        "cases_by_nature": dict(Counter(r.nature for r in rows).most_common()),
        "accused": {"entries": stats["arrested"] + stats["to_be_arrested"], "arrested": stats["arrested"],
                    "to_be_arrested": stats["to_be_arrested"],
                    "cases_with_nobody_named": sum(1 for r in rows if not r.accused)},
        "sections": {"ways_written": len(raw_strings), "after_tidying": len(charges),
                     "sections_read": stats["sections"], "found_in_verified_list": stats["sections_in_catalogue"],
                     "cases_without_a_section_read": stats["cases_without_a_section_read"]},
        "seizures": {"entries": stats["seizures"], "litres": round(sum(r.litres for r in rows), 1),
                     "kgs": round(sum(r.kgs for r in rows), 1)},
        "vehicles": {"counted_in_register": sum(r.vehicles for r in rows),
                     "registration_numbers_found_in_text": stats["vehicle_numbers"]},
        "map_points": {"cases_with_a_point": sum(1 for r in rows if r.lat and r.lon),
                       "sharing_a_placeholder_point": stats["placeholder_points"],
                       "cases_without_village": stats["cases_without_village"]},
    }
    ours = {"litres": round(sum(r.litres for r in rows), 3), "kgs": round(sum(r.kgs for r in rows), 3),
            "nos": round(sum(r.nos for r in rows), 3), "vehicles": float(sum(r.vehicles for r in rows))}
    if sheet_total:
        # The sheet's own total row, beside the sum of the rows as we read them.
        report["check_against_sheet_total"] = {
            k: {"sheet_total_row": sheet_total[k], "sum_of_rows": ours[k],
                "match": abs(sheet_total[k] - ours[k]) < 0.01} for k in ours}
    audit.record(session, actor="system", action="load_dept_register",
                 payload={k: report[k] for k in ("source", "rows_read", "cases_loaded", "stations", "villages")})
    return report


def is_placeholder_point(lat: float, lon: float) -> bool:
    """38 cases in the test data share exactly (17.1, 80.0), which lies outside both districts."""
    return abs(lat - 17.1) < 1e-9 and abs(lon - 80.0) < 1e-9


def run(settings: Settings, session: Session, path: Path | None = None) -> dict:
    path = path or find_source(settings)
    if not path:
        raise FileNotFoundError("TESTDATA.xlsx not found. Put the department's zip in DatSets/ or set UFIR_DEPT_SOURCE.")
    report = load(session, path)
    settings.eval_dir.mkdir(parents=True, exist_ok=True)
    (settings.eval_dir / "dept_load.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    return report
