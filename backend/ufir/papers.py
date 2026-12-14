"""All the papers of one case -> a brief of the case.

The officer uploads the papers of a case (FIR, seizure mahazar, arrest memo, statements, the chemical
examiner's report, property sheets) as scans, photos, PDFs, Word or Excel files. Each paper is read on this
computer (`ufir.scan` for scans and PDFs; Word, Excel and text files directly), kept exactly as received,
and recognised by its heading. Then the papers are read together:

  * the facts of the case, each with the papers that say it;
  * who is who: accused (arrested or not), complainant, mediators and other witnesses;
  * a timeline from the dates and times written in the papers;
  * the chemical examiner's findings;
  * where the papers disagree (quantities, vehicle numbers, dates, sections);
  * which papers a charge sheet needs that are not in the folder, and what is still pending.

By default this is done by fixed rules: nothing is guessed, and a fact not written in a paper is not shown.
With an AI model switched on (and approved), `ai_brief` also writes the brief in plain words from the same
papers; every figure in its text that is not in the papers is listed for the officer.
"""

from __future__ import annotations

import io
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from ufir import scan

TEXT_TYPES = {".docx", ".xlsx", ".txt"}
MAX_FILES = 25

KINDS = {
    "fir": "FIR",
    "mahazar": "Seizure mahazar",
    "arrest_memo": "Arrest memo",
    "statement": "Statement",
    "chemical_report": "Chemical examiner's report",
    "property_sheet": "Property sheet",
    "remand_report": "Remand report",
    "vehicle_rc": "Vehicle registration (RC)",
    "case_diary": "Case diary",
    "charge_sheet": "Charge sheet",
    "other": "Not recognised",
}
# Words in the heading (first lines) that say what a paper is, in order of preference.
HEADINGS = [
    ("fir", r"first information report|\bF\.?I\.?R\b"),
    ("mahazar", r"mahazar|panchanama|seizure (?:memo|report)"),
    ("arrest_memo", r"arrest memo|memo of arrest|arrest card"),
    ("chemical_report", r"chemical examiner|chemical analysis|forensic science|certificate of analysis"),
    ("remand_report", r"remand"),
    ("statement", r"statement (?:under|u/s|recorded|of)"),
    ("property_sheet", r"property (?:seized|form|list)|seizure list|malkhana|\bP\.?R\.? No"),
    ("vehicle_rc", r"registration certificate|\bR\.?C\.? book|form 23"),
    ("charge_sheet", r"charge ?sheet|final report"),
    ("case_diary", r"case diary"),
]
ITEM_LABEL = {"id_liquor": "ID liquor", "fermented_wash": "FJ wash", "ndpl": "Non-duty-paid liquor",
              "imfl": "Duty-paid liquor", "ganja": "Ganja", "spirit": "Spirit"}
# A name of two to four words on one line; "S/o" and the like end it.
NAME = r"[A-Z][A-Za-z]*\.?(?![/\w])(?:[ \t]+[A-Z][A-Za-z]*\.?(?![/\w])){1,3}"
DATE = r"\d{1,2}-\d{1,2}-\d{4}"
TIME = r"\d{1,2}[:.]\d{2}\s*hrs"


# A bilingual form's label gloss, as an English version gives it: "Recorded on (date) 06-11-2026".
GLOSS = r"(?:\([^)\n]{1,20}\)\s*)?"

class PaperError(ValueError):
    """The file cannot be read."""


# --- Reading each paper ------------------------------------------------------------------------------------

def _docx_text(data: bytes) -> str:
    from docx import Document

    d = Document(io.BytesIO(data))
    out = [p.text for p in d.paragraphs if p.text.strip()]
    for t in d.tables:
        for row in t.rows:
            out.append(" | ".join(c.text.strip() for c in row.cells))
    return "\n".join(out)


def _xlsx_text(data: bytes) -> str:
    """A sheet as lines. Under a header row naming the item and its quantity, each row is also written as
    "<quantity> <unit> of <item>" so that it reads like the other papers."""
    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    out = []
    for ws in wb.worksheets:
        header: list[str] | None = None
        for row in ws.iter_rows(values_only=True):
            cells = ["" if c is None else str(c).strip() for c in row]
            if not any(cells):
                continue
            low = [c.lower() for c in cells]
            if "item" in low and any(c.startswith("quantity") for c in low):
                header = low
                out.append(" | ".join(c for c in cells if c))
                continue
            if header and len(cells) >= len(header):
                rec = dict(zip(header, cells))
                q, unit, item = rec.get("quantity", ""), rec.get("unit", ""), rec.get("item", "")
                rest = "; ".join(f"{h}: {v}" for h, v in rec.items() if h not in ("item", "quantity", "unit") and v and v != "-")
                if item and q:
                    out.append(f"{q} {unit} of {item}" + (f" ({rest})" if rest else ""))
                    continue
            out.append(" | ".join(c for c in cells if c))
    return "\n".join(out)


def read(data: bytes, filename: str) -> dict:
    """Read one paper. Returns the text, how it was read, and what kind of paper it is."""
    ext = Path(filename or "").suffix.lower()
    if len(data) > scan.MAX_BYTES:
        raise PaperError("The file is larger than 15 MB.")
    if ext in TEXT_TYPES:
        try:
            text = {".docx": _docx_text, ".xlsx": _xlsx_text}.get(ext, lambda b: b.decode("utf-8", "replace"))(data)
        except Exception as e:  # noqa: BLE001
            raise PaperError(f"This {ext} file could not be opened.") from e
        res = {"text": text.strip(), "how": ext.lstrip("."), "pages": 1, "lines": len(text.splitlines()),
               "confidence": 1.0, "unsure_lines": [], "telugu_characters": len(re.findall(r"[ఀ-౿]", text)),
               "layout": scan.layout_of([[{"text": ln, "score": 1.0} for ln in text.splitlines() if ln.strip()]])}
        if not res["text"]:
            raise PaperError("This file has no text.")
    else:
        try:
            res = scan.read(data, filename)
        except scan.ScanError as e:
            raise PaperError(str(e)) from e
    kind = classify(res["text"], filename)
    return {**res, "kind": kind, "kind_label": KINDS[kind]}


def classify(text: str, filename: str = "") -> str:
    """By the first heading line that names a kind of paper; then by the file name; then by the opening text."""
    heads = [ln for ln in text.splitlines()[:8] if ln.strip() and len(ln) < 120]
    for where in [*heads, filename, text[:1500]]:
        for kind, pattern in HEADINGS:
            if re.search(pattern, where, flags=re.I):
                return kind
    return "other"


# --- Reading the papers together ---------------------------------------------------------------------------

def _is_sample(text: str) -> bool:
    return bool(re.search(r"\bsample\b", text, re.I) and re.search(r"made[- ]up", text, re.I))


def _first(pattern: str, text: str, flags=re.I) -> re.Match | None:
    return re.search(pattern, text, flags)


def _norm(name: str) -> str:
    return re.sub(r"[^a-z]", "", name.lower())


def _quantities(text: str) -> dict[str, float]:
    """The largest quantity of each item in a paper, in litres or kg; sample bottles are left out."""
    from ufir.extract import rules

    best: dict[str, float] = {}
    for x in rules.extract(text).seizures:
        q = x.quantity_std if x.quantity_std is not None else x.quantity
        if q is None or (x.std_unit == "L" and q < 1):
            continue
        best[x.item] = max(best.get(x.item, 0), q)
    return best


def _events(kind: str, text: str, ref: int, people: dict) -> list[dict]:
    ev = []

    def add(d, t, what):
        if d:
            hm = re.match(r"(\d{1,2})[:.](\d{2})", t or "")
            ev.append({"date": d, "time": f"{int(hm.group(1)):02d}:{hm.group(2)}" if hm else None, "event": what, "papers": [ref]})

    if kind == "fir":
        m = _first(rf"occurrence of offence\W*(?:date)?\s*({DATE})(?:.*?time\s*({TIME}))?", text)
        if m:
            add(m.group(1), m.group(2), "Offence found")
        m = _first(rf"FIR No\.?[^\n]*?Date\s*({DATE})", text)
        if m:
            add(m.group(1), None, "FIR registered")
    elif kind == "mahazar":
        m = _first(rf"Date\s*:?\s*({DATE})\s*Time\s*:?\s*from\s*({TIME})\s*to\s*({TIME})", text)
        if m:
            add(m.group(1), m.group(2), f"Seizure mahazar drawn ({m.group(2)} to {m.group(3)})")
    elif kind == "arrest_memo":
        who = _first(rf"arrested\s*:\s*(?:A-?\d\s+)?({NAME})", text, 0)
        m = _first(rf"time of arrest\s*:\s*({DATE})\s*(?:at\s*)?({TIME})?", text)
        if m:
            add(m.group(1), m.group(2), f"{who.group(1) if who else 'Accused'} arrested")
        d = m.group(1) if m else None
        for label, what in (("grounds of arrest[^\n]*?", "Grounds of arrest told to the accused"),
                            ("relative informed[^\n]*?", "Relative informed of the arrest"),
                            ("medical examination[^\n]*?", "Medical examination")):
            t = _first(rf"{label}at\s*({TIME})", text)
            if t:
                add(d, t.group(1), what)
    elif kind == "statement":
        who = _first(rf"[Ss]tatement of\s+{GLOSS}(?:LW-?\d+\.?\s+)?({NAME})", text, 0)
        m = _first(rf"recorded on\s*{GLOSS}({DATE})(?:\s*at\s*({TIME}))?", text)
        if m:
            add(m.group(1), m.group(2), f"Statement of {who.group(1) if who else 'a witness'} recorded")
    elif kind == "chemical_report":
        m = _first(rf"received on\s*({DATE})", text)
        if m:
            add(m.group(1), None, "Samples received by the chemical examiner")
        m = _first(rf"date of report\s*:?\s*({DATE})", text)
        if m:
            add(m.group(1), None, "Chemical examiner's report issued")
    elif kind == "remand_report":
        m = _first(rf"({DATE})", text)
        if m:
            add(m.group(1), None, "Remand report")
    return ev


def _lab(text: str, ref: int) -> list[dict]:
    out = []
    for m in re.finditer(r"Sample\s+([A-Z0-9]+)\s*\(([^)]*)\)\s*:(.+?)(?=\n\s*Sample\s+[A-Z0-9]+\s*\(|\Z)", text, re.S):
        body = " ".join(m.group(3).split())
        ethyl = _first(r"ethyl alcohol\s*([\d.]+)\s*%\s*v/v", body)
        opinion = _first(r"opinion\s*:\s*(.+?)(?:\.|$)", body)
        op = opinion.group(1).strip() if opinion else None
        negative = bool(op and re.search(r"\bno (?:alcohol|ethyl)|not (?:liquor|alcohol)|negative", op, re.I))
        out.append({"sample": m.group(1), "what": m.group(2).strip(), "alcohol": f"{ethyl.group(1)}% v/v" if ethyl else None,
                    "methyl_found": None if not re.search(r"methyl", body, re.I) else not re.search(r"methyl[^.]*not detected", body, re.I),
                    "opinion": op, "supports_case": None if not op else not negative, "papers": [ref]})
    return out


def analyse(docs: list[dict]) -> dict:
    """docs: [{"name", "text", "how", "confidence"}] in the order uploaded. Returns the brief."""
    from ufir import dept
    from ufir.extract import rules

    papers = []
    for i, d in enumerate(docs, 1):
        kind = d.get("kind") or classify(d["text"], d["name"])
        papers.append({"ref": i, "name": d["name"], "kind": kind, "kind_label": KINDS[kind], "how": d.get("how"),
                       "confidence": d.get("confidence"), "text": d["text"]})
    by_kind = defaultdict(list)
    for p in papers:
        by_kind[p["kind"]].append(p)
    all_text = "\n".join(p["text"] for p in papers)
    fir = by_kind["fir"][0] if by_kind["fir"] else None
    checks: list[dict] = []
    refs = lambda ps: [p["ref"] for p in ps]  # noqa: E731

    # People ---------------------------------------------------------------------------------------------
    people: dict[str, dict] = {}

    def person(name: str, role: str, ref: int, **more) -> dict:
        key = _norm(name)
        p = people.setdefault(key, {"name": name.strip(), "role": role, "papers": [], "status": None,
                                    "father": None, "age": None, "village": None, "label": None})
        if ref not in p["papers"]:
            p["papers"].append(ref)
        for k, v in more.items():
            if v and not p.get(k):
                p[k] = v
        if role == "accused" or p["role"] != "accused":
            p["role"] = role if p["role"] in ("witness", role) else p["role"]
        return p

    for p in papers:
        ex = rules.extract(p["text"])
        for x in ex.persons:
            role = "accused"
            before = p["text"][max(0, (x.span or (0, 0))[0] - 20):(x.span or (0, 0))[0]]
            if re.search(r"LW-?\d", before) or "mediator" in (x.village or "").lower():
                role = "witness"
            if p["kind"] in ("mahazar",) and re.search(r"mediators?:", p["text"][:max(0, (x.span or (0, 0))[0])], re.I) \
                    and not re.search(r"\bA-?\d\b", before) and role == "witness":
                role = "mediator"
            person(x.name, role, p["ref"], father=x.father, age=x.age,
                   village=re.sub(r"\s*\(.*\)", "", x.village or "") or None)
        for m in re.finditer(rf"\bA-?(\d)\s+({NAME})", p["text"]):
            q = person(m.group(2), "accused", p["ref"])
            q["label"] = q["label"] or f"A{m.group(1)}"
        for m in re.finditer(rf"\bLW-?(\d+)\.?\s+({NAME})(?:[^\n]*?\((?:first |second |third )?(complainant|mediator)\))?", p["text"]):
            role = m.group(3) or ("mediator" if p["kind"] == "mahazar" else "witness")
            if re.search(r"sub-inspector|inspector|constable", p["text"][m.end():m.end() + 60], re.I) and m.group(1) == "1":
                role = "complainant"
            q = person(m.group(2), role, p["ref"])
            q["role"] = role if q["role"] in ("witness", "accused") and role != "witness" else q["role"]
            q["label"] = q["label"] or f"LW{m.group(1)}"
    # A name cut short ("Sample Person") joins the one longer name it begins; if it begins several, it is dropped.
    for key in sorted(people, key=len):
        longer = [k for k in people if k != key and k.startswith(key)]
        if not longer:
            continue
        short = people.pop(key)
        if len(longer) == 1:
            q = people[longer[0]]
            q["papers"] = sorted(set(q["papers"]) | set(short["papers"]))
            for f in ("father", "age", "village", "label", "rank"):
                q[f] = q.get(f) or short.get(f)
            if short["role"] != "witness" and q["role"] in ("witness", "accused") and short["role"] != "accused":
                q["role"] = short["role"]
    # Who appears in which paper, by name.
    for key, q in people.items():
        for p in papers:
            if key and key in _norm(p["text"]) and p["ref"] not in q["papers"]:
                q["papers"].append(p["ref"])
        q["papers"].sort()
    # Accused numbered A1, A2 in order of the FIR when the papers do not number them.
    accused = [q for q in people.values() if q["role"] == "accused"]
    taken = {q["label"] for q in accused if q["label"]}
    free = (f"A{i}" for i in range(1, 50) if f"A{i}" not in taken)
    for q in sorted(accused, key=lambda q: q["papers"][0]):
        q["label"] = q["label"] or next(free)
    # Complainant from the FIR.
    comp = None
    if fir:
        m = _first(r"complainant[^\n]*?name\s+([^,\n]+)(?:,\s*([^,\n]+))?", fir["text"])
        if m:
            comp = person(m.group(1), "complainant", fir["ref"], rank=(m.group(2) or "").strip() or None)
            comp["role"] = "complainant"
    # Arrested or not.
    said = re.sub(r"\bA-?[lI|](?=\s+(?:was|were|is|escaped|absconded|ran|fled)\b)", "A1", all_text)
    for q in accused:
        n = (q["label"] or "")[1:]
        if any(_norm(q["name"]) in _norm(_first(r"arrested\s*:[^\n]*", p["text"]).group(0) if _first(r"arrested\s*:[^\n]*", p["text"]) else "")
               for p in by_kind["arrest_memo"]) or re.search(rf"\bA-?{n}\b[^.;\n]{{0,30}}\b(?:was|were|is)\s+(?:apprehended|arrested|caught)", said, re.I):
            q["status"] = "arrested"
        elif re.search(rf"\bA-?{n}\b[^.;\n]{{0,30}}\b(?:escaped|absconded|ran away|fled)", said, re.I):
            q["status"] = "to be arrested"

    # Facts of the case ----------------------------------------------------------------------------------
    facts = []

    def fact(label, value, ps):
        if value:
            facts.append({"label": label, "value": value, "papers": sorted(set(ps))})

    station = _first(r"(?:police station|P&E Station,?)\s+([A-Z][a-z]+)", (fir or {"text": all_text})["text"], 0)
    fact("Station", f"P&E Station, {station.group(1)}" if station else None, [fir["ref"]] if fir else [])
    occ = _first(rf"occurrence of offence\W*(?:date)?\s*({DATE})(?:.*?time\s*({TIME}))?", fir["text"]) if fir else None
    if occ:
        fact("Date and time of the offence", f"{occ.group(1)}{', ' + occ.group(2) if occ.group(2) else ''}", [fir["ref"]])
    place = _first(r"place of occurrence\W*(?:[a-z]\.\s*address)?\s*([^\n]+(?:\n(?![0-9]+\.)[^\n]+)?)", fir["text"]) if fir else None
    place_text = " ".join(place.group(1).split()).strip(" .") if place else None
    fact("Place", place_text, [fir["ref"]] if fir else [])

    charges = {}
    for p in papers:
        line = _first(r"Act\s+(.+?(?:Act|Rules),?\s*\d{4})\s*,?\s*Sections?\s+([^\n]+)", p["text"]) if p["kind"] == "fir" else None
        cell = (f"u/s {line.group(2)} of {line.group(1)}" if line else
                (_first(r"offence\s*:\s*([^\n]+)", p["text"]).group(1) if _first(r"offence\s*:\s*([^\n]+\d{4})", p["text"]) else None))
        if cell:
            ch = dept.parse_sections(re.sub(r"\bA\.\s*P\.\s*", "AP ", cell))
            if ch.text:
                charges.setdefault(ch.text, []).append(p["ref"])
    if charges:
        main = max(charges, key=lambda c: (len(charges[c]), -min(charges[c])))
        fact("Sections", main, charges[main])
        for other, ps in charges.items():
            if other != main:
                checks.append({"level": "differs", "text": f"Sections differ: {main} in paper {', '.join(map(str, charges[main]))}, "
                               f"but {other} in paper {', '.join(map(str, ps))}.", "papers": sorted(charges[main] + ps)})

    # Seizures: each item, as each paper gives it.
    qty: dict[str, dict[int, float]] = defaultdict(dict)
    for p in papers:
        if p["kind"] in ("chemical_report",):
            continue
        for item, q in _quantities(p["text"]).items():
            qty[item][p["ref"]] = q
    seizures = []
    for item, per in qty.items():
        values = sorted(set(per.values()))
        common = max(values, key=lambda v: (sum(1 for x in per.values() if x == v), -min(r for r, x in per.items() if x == v)))
        unit = "kg" if item == "ganja" else "L"
        row = {"item": ITEM_LABEL.get(item, item), "quantity": common, "unit": unit,
               "by_paper": [{"paper": r, "quantity": q} for r, q in sorted(per.items())], "agreed": len(values) == 1}
        seizures.append(row)
        if len(values) > 1:
            odd = [(r, q) for r, q in sorted(per.items()) if q != common]
            same = [r for r, q in sorted(per.items()) if q == common]
            checks.append({"level": "differs",
                           "text": f"{row['item']}: " + "; ".join(f"paper {r} says {q:g} {unit}" for r, q in odd)
                                   + f", but paper{'s' if len(same) > 1 else ''} {', '.join(map(str, same))} say{'' if len(same) > 1 else 's'} {common:g} {unit}.",
                           "papers": sorted(per)})
    seizures.sort(key=lambda r: -r["quantity"])

    vehicles: dict[str, list[int]] = defaultdict(list)
    for p in papers:
        for v in rules.extract(p["text"]).vehicles:
            if p["ref"] not in vehicles[v.reg_norm]:
                vehicles[v.reg_norm].append(p["ref"])
    regs = list(vehicles)
    for i, a in enumerate(regs):
        for b in regs[i + 1:]:
            if len(a) == len(b) and sum(x != y for x, y in zip(a, b)) <= 2:
                checks.append({"level": "differs", "text": f"Vehicle number read as {a} in paper {', '.join(map(str, vehicles[a]))} "
                               f"and as {b} in paper {', '.join(map(str, vehicles[b]))}. Check which is right.",
                               "papers": sorted(vehicles[a] + vehicles[b])})
    def spaced(reg: str) -> str:
        m = re.fullmatch(r"([A-Z]{2})(\d{1,2})([A-Z]{0,3})(\d{1,4})", reg)
        return " ".join(g for g in m.groups() if g) if m else reg
    vehicle_list = [{"registration": spaced(r), "papers": ps} for r, ps in vehicles.items()]

    lab = [x for p in by_kind["chemical_report"] for x in _lab(p["text"], p["ref"])]
    for x in lab:
        if x["supports_case"] is False:
            checks.append({"level": "differs", "text": f"The chemical examiner's opinion on sample {x['sample']} does not support the case: {x['opinion']}.",
                           "papers": x["papers"]})

    # Timeline -------------------------------------------------------------------------------------------
    timeline = [e for p in papers for e in _events(p["kind"], p["text"], p["ref"], people)]

    def when(e):
        d = datetime.strptime(e["date"], "%d-%m-%Y")
        t = e["time"] or "99:99"
        return (d, t)
    timeline.sort(key=when)

    # Papers a charge sheet needs ------------------------------------------------------------------------
    need = []

    def needed(what, have, why=None):
        need.append({"paper": what, "present": bool(have), "papers": refs(have) if have else [], "why": why})

    needed("FIR", by_kind["fir"])
    if seizures:
        needed("Seizure mahazar", by_kind["mahazar"], "property was seized")
    arrested = [q for q in people.values() if q["role"] == "accused" and q["status"] == "arrested"]
    for q in arrested:
        memo = [p for p in by_kind["arrest_memo"] if _norm(q["name"]) in _norm(p["text"])]
        needed(f"Arrest memo of {q['label']} {q['name']}", memo, "arrested")
    if arrested:
        needed("Remand report", by_kind["remand_report"],
               "an arrested accused is produced before the magistrate within 24 hours")
    statements = {p["ref"]: _first(rf"[Ss]tatement of\s+{GLOSS}(?:LW-?\d+\.?\s+)?({NAME})", p["text"], 0) for p in by_kind["statement"]}
    said_by = {_norm(m.group(1)): r for r, m in statements.items() if m}
    if comp:
        needed(f"Statement of the complainant ({comp['name']})", [p for p in by_kind["statement"] if said_by.get(_norm(comp["name"])) == p["ref"]])
    for q in sorted((q for q in people.values() if q["role"] == "mediator"), key=lambda q: q["label"] or ""):
        needed(f"Statement of mediator {q['label'] or ''} {q['name']}".replace("  ", " "),
               [p for p in by_kind["statement"] if said_by.get(_norm(q["name"])) == p["ref"]], "named in the mahazar")
    if re.search(r"samples?\s+(?:drawn|taken|sent)|sample\s+[A-Z]\b", all_text, re.I):
        needed("Chemical examiner's report", by_kind["chemical_report"], "samples were drawn")
    if vehicle_list:
        owner = by_kind["vehicle_rc"] or [p for p in papers if re.search(r"registered owner|owner of the vehicle", p["text"], re.I)]
        needed("Vehicle owner details (RC)", owner, "a vehicle was seized; the confiscation proposal needs its owner")
    for n in need:
        if not n["present"]:
            checks.append({"level": "missing", "text": f"Not in the folder: {n['paper']}" + (f" ({n['why']})." if n["why"] else "."),
                           "papers": []})
    for q in people.values():
        if q["role"] == "accused" and q["status"] == "to be arrested":
            checks.append({"level": "pending", "text": f"{q['label']} {q['name']} escaped and is still to be arrested.", "papers": q["papers"]})

    # Next steps, from what is missing or disagrees.
    steps = []
    for c in checks:
        if c["level"] == "differs":
            steps.append("Settle the difference: " + c["text"])
    for q in people.values():
        if q["role"] == "accused" and q["status"] == "to be arrested":
            steps.append(f"Trace and arrest {q['label']} {q['name']}.")
    for n in need:
        if not n["present"]:
            steps.append(("Record the " if n["paper"].startswith("Statement") else "Add the ") + n["paper"][0].lower() + n["paper"][1:] + ".")
    if not any(c["level"] in ("differs", "missing") for c in checks):
        steps.append("The papers agree and the set is complete: the charge sheet can be drafted.")
    else:
        steps.append("Then draft the charge sheet.")

    # The brief in words ---------------------------------------------------------------------------------
    acc = sorted((q for q in people.values() if q["role"] == "accused"), key=lambda q: q["label"] or "")
    names = " and ".join(f"{q['label']} {q['name']}" for q in acc)
    goods = " and ".join(f"{r['quantity']:g} {r['unit']} of {r['item']}" for r in seizures)
    veh = f" on vehicle {vehicle_list[0]['registration']}" if vehicle_list else ""
    parts = []
    if occ or place_text:
        parts.append(f"On {occ.group(1) if occ else 'the date in the FIR'}{' at ' + occ.group(2) if occ and occ.group(2) else ''}"
                     f"{', near ' + re.sub(r'^near\s+', '', place_text, flags=re.I) if place_text else ''}, "
                     f"{comp['name'] + (' (' + comp['rank'] + ')' if comp.get('rank') else '') if comp else 'the excise party'} found "
                     f"{names or 'the accused'}{' with ' + goods if goods else ''}{veh}.")
    for q in acc:
        arrest = next((e for e in timeline if e["event"].startswith(q["name"]) and "arrested" in e["event"]), None)
        if q["status"] == "arrested":
            parts.append(f"{q['label']} was arrested" + (f" at {arrest['time']} on {arrest['date']}." if arrest and arrest["time"] else "."))
        elif q["status"] == "to be arrested":
            parts.append(f"{q['label']} escaped and is still to be arrested.")
    for x in lab:
        if x["opinion"]:
            parts.append(f"The chemical examiner found sample {x['sample']} ({x['what']}"
                         f"{', ' + x['alcohol'] + ' alcohol' if x['alcohol'] else ''}): {x['opinion'][0].lower() + x['opinion'][1:]}.")
    if charges:
        parts.append(f"Charged under {main}.")
    n_diff = sum(c["level"] == "differs" for c in checks)
    n_miss = sum(c["level"] == "missing" for c in checks)
    parts.append(f"{len(papers)} paper{'s' if len(papers) != 1 else ''} read; "
                 f"{n_diff} point{'s' if n_diff != 1 else ''} where they disagree and {n_miss} paper{'s' if n_miss != 1 else ''} missing for the charge sheet.")

    return {
        "answered_by": "Put together by fixed rules (no AI) from the papers' own words",
        "sample": any(_is_sample(p["text"]) for p in papers),
        "papers": [{k: p[k] for k in ("ref", "name", "kind", "kind_label", "how", "confidence")} for p in papers],
        "summary": " ".join(parts),
        "facts": facts,
        "people": sorted(people.values(), key=lambda q: (["accused", "complainant", "mediator", "witness"].index(q["role"])
                                                          if q["role"] in ("accused", "complainant", "mediator", "witness") else 9,
                                                          q["label"] or "Z", q["name"])),
        "seizures": seizures,
        "vehicles": vehicle_list,
        "lab": lab,
        "timeline": timeline,
        "checks": checks,
        "needed_papers": need,
        "next_steps": steps,
        "not_recognised": [p["ref"] for p in papers if p["kind"] == "other"],
    }


# --- With an AI model (switched off unless approved) -------------------------------------------------------

AI_SYSTEM = """You help an officer of the Andhra Pradesh Prohibition & Excise Department understand one case
from its papers. Write a brief for the Station House Officer in plain English:
1. What happened (5 to 8 sentences).
2. Who is who (accused with arrest status, complainant, mediators, other witnesses).
3. Timeline, from the dates and times written in the papers.
4. Where the papers disagree.
5. Papers a charge sheet needs that are not here, and what is pending.
Use only what the papers say. Put the paper's number in square brackets after each fact, like [2].
If something is unclear or missing, say so; never fill a gap with a guess. Do not judge guilt."""


def ai_brief(docs: list[dict]) -> dict:
    """The brief written by the AI model from the papers' text. Raises LLMUnavailable when no model is on."""
    from ufir.casefile import unsupported_figures
    from ufir.llm import LLMUnavailable, get_provider

    provider = get_provider()
    if provider.is_offline:
        raise LLMUnavailable("The AI model is switched off (offline mode). The brief above was put together by fixed rules.")
    body = "\n\n".join(f"[{i}] {d['name']} (read by {d.get('how') or 'text'})\n{d['text'][:8000]}" for i, d in enumerate(docs, 1))
    text = (provider.text(tier="reasoning", system=AI_SYSTEM, prompt=body[:60000], max_tokens=1800) or "").strip()
    if not text:
        raise LLMUnavailable("The AI model returned no text")
    model = provider.model_for("reasoning") or provider.name
    missing = unsupported_figures(text, {"papers": [d["text"] for d in docs], "refs": list(range(1, len(docs) + 1))})
    return {"text": text, "model": model, "figures_not_in_papers": missing}


def docs_from_scans(scan_ids: list[str]) -> list[dict]:
    out = []
    for sid in scan_ids:
        meta = scan.info(sid)
        if meta is None:
            raise PaperError("A paper was not found; upload it again")
        out.append({"name": meta["filename"], "text": meta["text"], "how": meta.get("how"),
                    "confidence": meta.get("confidence"), "kind": meta.get("kind"), "scan_id": sid})
    return out


def keep(data: bytes, filename: str, res: dict, username: str) -> str:
    """Store the paper exactly as received (as `scan.keep` does), noting what kind of paper it is."""
    sid = scan.keep(data, filename, res["text"], username)
    meta = scan.scans_dir() / f"{sid}.json"
    m = json.loads(meta.read_text(encoding="utf-8"))
    m.update({"kind": res["kind"], "how": res["how"], "confidence": res["confidence"]})
    meta.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    return sid
