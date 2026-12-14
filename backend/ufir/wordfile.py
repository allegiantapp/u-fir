"""A draft as a Word file.

Drafts are kept as plain text (ufir.forms) so that an officer can edit them on screen and every
edit can be stored as a diff. This module lays the same text out as a .docx for printing and
signing: the paper size, margins, font and size are those of the department's own file for that
document, labelled lines become a ruled form, statements become tables, and each part of a
multi-part proposal starts on a new page.

The text is not changed. What the officer edited on screen is what goes into the file.
"""

from __future__ import annotations

import io
import re

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

A4 = (8.27, 11.69)
LEGAL = (8.5, 14.0)

# (paper, font, size in points, margins in inches: top, right, bottom, left), read from the files
# the department supplied in "FIR Format.zip" and "u-FIR Formats.zip".
PROFILES: dict[str, tuple[tuple[float, float], str, float, tuple[float, float, float, float]]] = {
    "fir": (A4, "Times New Roman", 9, (0.4, 0.45, 0.4, 0.5)),
    "case_diary": (A4, "Times New Roman", 11.5, (0.5, 0.8, 0.5, 0.7)),
    "remand_report": (LEGAL, "Calibri", 12, (1.0, 1.0, 1.0, 1.0)),
    "lab_letter": (LEGAL, "Calibri", 12, (1.0, 1.0, 1.0, 1.0)),
    "chargesheet": (LEGAL, "Maiandra GD", 12, (0.5, 0.5, 0.5, 0.5)),
    "vehicle_confiscation": (LEGAL, "Times New Roman", 12, (0.56, 0.53, 0.59, 1.0)),
    "destruction": (LEGAL, "Calibri", 12, (1.0, 1.0, 1.0, 1.0)),
}
DEFAULT_PROFILE = (A4, "Times New Roman", 12, (1.0, 1.0, 1.0, 1.0))

RE_RULE = re.compile(r"^\s*-{20,}\s*$")
RE_NOTE = re.compile(r"^\s*\[.*\]\s*$")
# A label padded out to its colon, as ufir.forms prints the lines of a form.
RE_FIELD = re.compile(r"^(?P<label>\s*\S.*?)\s+: ?(?P<value>.*)$")
RE_SECOND = re.compile(r"^(?P<v1>.*?)\s{2,}(?P<l2>[A-Za-z][A-Za-z ()/.&-]{1,22}?)\s*: ?(?P<v2>.*)$")
RE_TWO_COLS = re.compile(r"^(?P<left>\S.*?\S|\S)\s{6,}(?P<right>\S.*)$")
RE_LETTERED = re.compile(r"^[A-Z0-9]{1,3}[.)]\s")


def _field(line: str) -> list[tuple[str, str]] | None:
    """[(label, value)] or [(label, value), (label, value)] when the line is a row of a form."""
    padded = len(line) > 27 and line[26:28] == ": " and line[:26].strip() and ":" not in line[:26]
    m = RE_FIELD.match(line)
    if padded:
        label, value = line[:26].strip(), line[28:]
    elif m and ":" not in m.group("label") and len(m.group("label").strip()) <= 60:
        label, value = m.group("label").strip(), m.group("value")
    else:
        return None
    if not value.strip():
        return None  # a heading such as "3) Accused :" with its lines below it
    second = RE_SECOND.match(value)
    if second and ":" not in second.group("v1"):
        return [(label, second.group("v1").strip()), (second.group("l2").strip(), second.group("v2").strip())]
    return [(label, value.strip())]


def _is_title(line: str) -> bool:
    if line[:1].isspace() or len(line) > 200 or line.startswith("["):
        return False
    letters = [ch for ch in re.sub(r"\[.*?\]", "", line) if ch.isalpha()]
    return len(letters) >= 3 and sum(ch.isupper() for ch in letters) / len(letters) >= 0.7


def blocks(text: str) -> list[tuple]:
    """The text as layout blocks: ("title", line), ("note", line), ("fields", rows), ("grid", rows),
    ("cols", rows), ("para", line, leading spaces), ("blank",) and ("page",)."""
    out: list[tuple] = []
    lines = text.replace("\r\n", "\n").split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip():
            out.append(("blank",))
        elif RE_RULE.match(line):
            out.append(("page",))
        elif len(re.findall(r" \| ", line)) >= 2:
            rows = []
            while i < len(lines) and len(re.findall(r" \| ", lines[i])) >= 2:
                rows.append([c.strip() for c in re.split(r"\s*\|\s*", lines[i].strip())])
                i += 1
            out.append(("grid", rows))
            continue
        elif RE_NOTE.match(line):
            out.append(("note", line.strip()))
        elif _field(line):
            rows = []
            while i < len(lines) and lines[i].strip() and not RE_NOTE.match(lines[i]) and _field(lines[i].rstrip()):
                rows.append(_field(lines[i].rstrip()))
                i += 1
            out.append(("fields", rows))
            continue
        elif RE_TWO_COLS.match(line):
            rows = []
            while i < len(lines) and RE_TWO_COLS.match(lines[i].rstrip()) and not _field(lines[i].rstrip()):
                m = RE_TWO_COLS.match(lines[i].rstrip())
                rows.append((m.group("left"), m.group("right")))
                i += 1
            out.append(("cols", rows))
            continue
        elif _is_title(line):
            out.append(("title", line.strip()))
        else:
            out.append(("para", line.strip(), len(line) - len(line.lstrip())))
        i += 1
    return out


def _borders(table, colour: str = "999999") -> None:
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), colour)
        borders.append(el)
    tbl_pr.append(borders)


def _cell(cell, text: str, bold: bool = False, size: float | None = None) -> None:
    par = cell.paragraphs[0]
    par.paragraph_format.space_after = Pt(1)
    par.paragraph_format.space_before = Pt(1)
    run = par.add_run(text)
    run.bold = bold
    if size:
        run.font.size = Pt(size)


def to_docx(text: str, kind: str = "") -> bytes:
    paper, font, size, (top, right, bottom, left) = PROFILES.get(kind.split("/")[0], DEFAULT_PROFILE)
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(paper[0]), Inches(paper[1])
    sec.top_margin, sec.right_margin, sec.bottom_margin, sec.left_margin = Inches(top), Inches(right), Inches(bottom), Inches(left)
    width = paper[0] - left - right
    normal = doc.styles["Normal"]
    normal.font.name = font
    normal.font.size = Pt(size)
    rfonts = normal.element.get_or_add_rPr().get_or_add_rFonts()
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), font)
    normal.paragraph_format.space_after = Pt(3)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.line_spacing = 1.08

    def para(text_: str, *, align=None, bold=False, italic=False, indent: float = 0.0, colour: RGBColor | None = None,
             after: float | None = None, bigger: float = 0.0):
        p = doc.add_paragraph()
        if align is not None:
            p.alignment = align
        if indent:
            p.paragraph_format.left_indent = Inches(indent)
        if after is not None:
            p.paragraph_format.space_after = Pt(after)
        run = p.add_run(text_)
        run.bold, run.italic = bold, italic
        if colour is not None:
            run.font.color.rgb = colour
        if bigger:
            run.font.size = Pt(size + bigger)
        return p

    def banner(text_: str):
        """A boxed, shaded warning that cannot be missed on paper: this layout is not the department's."""
        p = para("LAYOUT NOT YET THE DEPARTMENT'S: ", bold=True, colour=RGBColor(0x8A, 0x3A, 0x00), after=6)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        rest = p.add_run(text_.strip("[]"))
        rest.bold = True
        rest.font.color.rgb = RGBColor(0x5A, 0x2A, 0x00)
        ppr = p._p.get_or_add_pPr()
        borders = OxmlElement("w:pBdr")
        for side in ("top", "left", "bottom", "right"):
            edge = OxmlElement(f"w:{side}")
            edge.set(qn("w:val"), "single")
            edge.set(qn("w:sz"), "12")
            edge.set(qn("w:space"), "4")
            edge.set(qn("w:color"), "B45309")
            borders.append(edge)
        ppr.append(borders)
        shade = OxmlElement("w:shd")
        shade.set(qn("w:val"), "clear")
        shade.set(qn("w:color"), "auto")
        shade.set(qn("w:fill"), "FDF0D5")
        ppr.append(shade)

    seen_title = False
    previous = None
    for block in blocks(text):
        tag = block[0]
        if tag == "blank":
            if previous not in ("blank", "page", None):
                para("", after=0).paragraph_format.line_spacing = 0.6
        elif tag == "page":
            doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        elif tag == "title":
            line = block[1]
            left_heading = bool(RE_LETTERED.match(line)) or line.endswith(":")
            para(line, bold=True, align=None if left_heading else WD_ALIGN_PARAGRAPH.CENTER,
                 bigger=0 if seen_title or left_heading else 2, after=4)
            seen_title = seen_title or not left_heading
        elif tag == "note":
            line = block[1]
            if line.startswith("[Layout by u-FIR"):
                banner(line)
            elif line.upper().startswith("[SAMPLE DATA"):
                para(line, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, colour=RGBColor(0x8A, 0x5A, 0x00))
            elif previous == "title" and not line.startswith("[Layout") and len(line) < 60:
                para(line, align=WD_ALIGN_PARAGRAPH.CENTER)
            else:
                para(line, italic=True, colour=RGBColor(0x55, 0x55, 0x55))
        elif tag == "fields":
            rows = block[1]
            wide = any(len(r) == 2 for r in rows)
            table = doc.add_table(rows=len(rows), cols=4 if wide else 2)
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            _borders(table)
            widths = ([0.26, 0.30, 0.18, 0.26] if wide else [0.26, 0.74])
            for r, row in enumerate(rows):
                cells = table.rows[r].cells
                if wide and len(row) == 1:
                    merged = cells[1].merge(cells[3])
                    _cell(cells[0], row[0][0], bold=True)
                    _cell(merged, row[0][1])
                else:
                    for k, (label, value) in enumerate(row):
                        _cell(cells[2 * k], label, bold=True)
                        _cell(cells[2 * k + 1], value)
                for cell, w in zip(table.rows[r].cells, widths):
                    cell.width = Inches(width * w)
            para("", after=0).paragraph_format.line_spacing = 0.4
        elif tag == "grid":
            rows = block[1]
            cols = max(len(r) for r in rows)
            table = doc.add_table(rows=len(rows), cols=cols)
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            _borders(table, "000000")
            for r, row in enumerate(rows):
                for k in range(cols):
                    value = row[k] if k < len(row) else ""
                    _cell(table.rows[r].cells[k], value, bold=r == 0 or value == "Total", size=min(size, 11))
            if cols > 2 and re.match(r"S[lr]\.?\s*No", rows[0][0], re.I):
                # A narrow serial-number column; the rest share what is left.
                table.autofit = False
                rest = (width - 0.6) / (cols - 1)
                for row_ in table.rows:
                    for k, cell in enumerate(row_.cells):
                        cell.width = Inches(0.6 if k == 0 else rest)
            para("", after=0).paragraph_format.line_spacing = 0.4
        elif tag == "cols":
            rows = block[1]
            table = doc.add_table(rows=len(rows), cols=2)
            for r, (a, b) in enumerate(rows):
                _cell(table.rows[r].cells[0], a)
                _cell(table.rows[r].cells[1], b)
                table.rows[r].cells[0].width = Inches(width * 0.56)
                table.rows[r].cells[1].width = Inches(width * 0.44)
        else:
            line, lead = block[1], block[2]
            if line.startswith("(") and line.endswith(")") and previous == "title":
                para(line, align=WD_ALIGN_PARAGRAPH.CENTER)
            elif lead >= 50:
                para(line, indent=width * 0.56)
            elif lead >= 30:
                para(line, align=WD_ALIGN_PARAGRAPH.CENTER)
            else:
                para(line, indent=min(lead, 9) * 0.07,
                     align=WD_ALIGN_PARAGRAPH.JUSTIFY if len(line) > 110 else None)
        previous = tag
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def filename(label: str, ref: str) -> str:
    """'Remand report' + 'EG-PS02/5076/2026' -> 'Remand_report_EG-PS02_5076_2026.docx'."""
    clean = re.sub(r"[^A-Za-z0-9.-]+", "_", f"{label}_{ref}").strip("_")
    return f"{clean}.docx"
