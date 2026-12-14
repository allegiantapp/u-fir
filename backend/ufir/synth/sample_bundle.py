"""A made-up folder of papers for one case, for the "Case papers" demonstration.

Seven papers of one invented case (Gadarada, 5 November 2026), in the mix a station really holds:
scans, typed PDFs, Word files and an Excel sheet. Every paper says SAMPLE at the top and bottom; every
name is invented. Three things are left wrong or missing on purpose, for u-FIR to find:

  * the first mediator's statement says 25 litres of ID liquor; every other paper says 30;
  * the second mediator (named in the mahazar) has no statement in the folder;
  * nothing in the folder shows who owns the seized motorcycle, and there is no remand report.

    python -m ufir.synth.sample_bundle ../frontend/public/sample-case
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from ufir.synth.sample_scan import TEXT as FIR_TEXT
from ufir.synth.sample_scan import draw

MARK = "SAMPLE - MADE-UP DOCUMENT FOR DEMONSTRATION"

MAHAZAR = f"""{MARK}
SEIZURE MAHAZAR (PANCHANAMA)
Prohibition & Excise Station, Korukonda, East Godavari District
Date: 05-11-2026    Time: from 06:30 hrs to 07:45 hrs
Place: Near the canal bund, Gadarada village, Korukonda Mandal

Mediators:
LW2. B. Ramu S/o B. Appa Rao, aged 38 yrs, R/o Gadarada
LW3. M. Satyam S/o M. Krishna, aged 45 yrs, R/o Gadarada

In the presence of the above mediators, K. Suresh, Excise Sub-Inspector, found A1 Sample Person One
S/o Sample Father, aged 42 yrs, R/o Gadarada, and A2 Sample Person Two S/o Another Father, aged 31 yrs,
R/o Burugupudi, carrying 30 Ltrs of ID liquor in three plastic cans of 10 Ltrs each and 200 Ltrs of FJ wash
in two drums on Hero Splendor motorcycle AP 05 CD 6789.
A1 was apprehended at the spot. A2 escaped towards Burugupudi.

Samples drawn: Sample A - two bottles of 180 ml each of the ID liquor. Sample B - two bottles of 180 ml
each of the FJ wash. Both sealed with the station seal and signed by the mediators.
Disposal: the 30 Ltrs of ID liquor and the motorcycle were seized and taken to the station.
The remaining FJ wash was destroyed on the spot in the presence of the mediators.

Signatures: LW2 B. Ramu, LW3 M. Satyam, K. Suresh (Excise Sub-Inspector)
{MARK}"""

ARREST_MEMO = [
    MARK,
    "ARREST MEMO",
    "Prohibition & Excise Station, Korukonda",
    "Name of the person arrested: A1 Sample Person One S/o Sample Father, aged 42 yrs, R/o Gadarada",
    "Date and time of arrest: 05-11-2026 at 07:50 hrs",
    "Place of arrest: Near the canal bund, Gadarada village",
    "Offence: 7-B r/w 8-A of A.P. Prohibition Act, 1995",
    "Grounds of arrest informed to the arrested person: Yes, at 07:55 hrs",
    "Relative informed: Sample Relative (wife), by phone, at 08:10 hrs",
    "Medical examination: Community Health Centre, Korukonda, at 09:00 hrs",
    "Arrested by: K. Suresh, Excise Sub-Inspector",
    "Signature of the arrested person and of two witnesses",
    MARK,
]

STATEMENT_LW1 = [
    MARK,
    "STATEMENT UNDER SECTION 180 BNSS",
    "Statement of LW1 K. Suresh, Excise Sub-Inspector, P&E Station, Korukonda (complainant)",
    "Recorded on 05-11-2026 at 11:00 hrs at P&E Station, Korukonda",
    "I am working as Excise Sub-Inspector at P&E Station, Korukonda. On 05-11-2026 at 06:15 hrs, while on patrol "
    "near the canal bund of Gadarada village with my staff, I found A1 Sample Person One and A2 Sample Person Two "
    "carrying 30 Ltrs of ID liquor in three plastic cans and 200 Ltrs of FJ wash on motorcycle AP 05 CD 6789. "
    "I secured two mediators, LW2 B. Ramu and LW3 M. Satyam, and drew the seizure mahazar from 06:30 to 07:45 hrs. "
    "A1 was arrested at 07:50 hrs. A2 escaped. I registered the case and took up the investigation.",
    MARK,
]

STATEMENT_LW2 = f"""{MARK}
STATEMENT UNDER SECTION 180 BNSS
Statement of LW2 B. Ramu S/o B. Appa Rao, aged 38 yrs, R/o Gadarada (mediator)
Recorded on 05-11-2026 at 12:30 hrs at Gadarada
I am a farmer of Gadarada. On 05-11-2026 morning the Excise Sub-Inspector called me
and LW3 M. Satyam to the canal bund. There we saw two persons with a motorcycle
AP 05 CD 6789 carrying 25 Ltrs of ID liquor in three plastic cans and 200 Ltrs of
FJ wash in two drums. One of them, A1, was caught; the other ran away. Samples were
drawn and sealed in our presence and we signed the mahazar.
{MARK}"""

CHEMICAL = f"""{MARK}
REPORT OF THE CHEMICAL EXAMINER
Regional Chemical Examiner's Laboratory, Rajamahendravaram
Report No. RCE/2026/1187    Date of report: 20-11-2026
Received on 07-11-2026 from the SHO, P&E Station, Korukonda, two sealed samples, seals intact.

Sample A (ID liquor, 180 ml): Ethyl alcohol 28.6% v/v. Methyl alcohol not detected.
Opinion: The sample is illicitly distilled liquor, not fit for human consumption.

Sample B (FJ wash, 180 ml): Ethyl alcohol 5.2% v/v. Contains fermented jaggery.
Opinion: The sample is fermented jaggery wash, fit for distillation of illicit liquor.

Chemical Examiner (made-up name: Sample Examiner)
{MARK}"""

SHEET = [
    [MARK],
    ["PROPERTY SEIZED", "", "", "", "", ""],
    ["Item", "Quantity", "Unit", "PR No.", "Samples drawn", "Disposal"],
    ["ID liquor", 30, "Ltrs", "PR 61/2026", "Sample A: 2 x 180 ml", "Kept in station malkhana"],
    ["FJ wash", 200, "Ltrs", "-", "Sample B: 2 x 180 ml", "Destroyed on the spot"],
    ["Motorcycle AP 05 CD 6789 (Hero Splendor)", 1, "No", "PR 62/2026", "-", "Kept at the station"],
    [MARK],
]

FILES = [
    ("01 FIR (scanned).jpg", "FIR, typed and scanned"),
    ("02 Seizure mahazar.pdf", "Seizure mahazar, typed PDF"),
    ("03 Arrest memo A1.docx", "Arrest memo of A1, Word file"),
    ("04 Statement LW1 complainant.docx", "Statement of the complainant, Word file"),
    ("05 Statement LW2 mediator (scanned).jpg", "Statement of the first mediator, scanned"),
    ("06 Chemical examiner report.pdf", "Chemical examiner's report, typed PDF"),
    ("07 Property seized.xlsx", "Property sheet, Excel"),
]


def _pdf(text: str, path: Path) -> None:
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 60
    for line in text.splitlines():
        page.insert_text((50, y), line, fontname="cour", fontsize=9.5)
        y += 15
    doc.save(path)


def _docx(paragraphs: list[str], path: Path) -> None:
    from docx import Document

    d = Document()
    for i, p in enumerate(paragraphs):
        (d.add_heading(p, level=1) if i == 1 else d.add_paragraph(p))
    d.save(path)


def _xlsx(rows: list[list], path: Path) -> None:
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Property"
    for r in rows:
        ws.append(r)
    wb.save(path)


def make(folder: str) -> list[str]:
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    names = [n for n, _ in FILES]
    draw(FIR_TEXT, str(out / names[0]), centred_head=3)
    _pdf(MAHAZAR, out / names[1])
    _docx(ARREST_MEMO, out / names[2])
    _docx(STATEMENT_LW1, out / names[3])
    draw(STATEMENT_LW2, str(out / names[4]), centred_head=3, seed=9)
    _pdf(CHEMICAL, out / names[5])
    _xlsx(SHEET, out / names[6])
    (out / "index.json").write_text(json.dumps([{"file": n, "what": w} for n, w in FILES], indent=1), encoding="utf-8")
    return names


if __name__ == "__main__":
    for target in sys.argv[1:]:
        print("\n".join(make(target)))
