# -*- coding: utf-8 -*-
"""Builds the u-FIR presentation preparation brief as a Word document.
Content lives in CONTENT as (kind, payload) tuples so new parts can be appended.
"""
import re
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

BODY_FONT = "Calibri"
ACCENT = RGBColor(0x1F, 0x3B, 0x63)      # deep navy
MUTED = RGBColor(0x55, 0x5F, 0x6D)
WARN_FILL = "FFF4E5"
NOTE_FILL = "EEF2F8"
HEAD_FILL = "1F3B63"


# ---------- low level helpers ----------

def shade(cell, hexfill):
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:color"), "auto")
    sh.set(qn("w:fill"), hexfill)
    tcPr.append(sh)


def cell_borders(cell, color="C7CEDB", sz=6):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        e = OxmlElement("w:" + edge)
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), str(sz))
        e.set(qn("w:color"), color)
        borders.append(e)
    tcPr.append(borders)


def inline(par, text, size=11, color=None, bold_all=False):
    """Renders **bold** and `code` inline markup."""
    parts = re.split(r"(\*\*.+?\*\*|`.+?`)", text)
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            r = par.add_run(part[2:-2]); r.bold = True
        elif part.startswith("`") and part.endswith("`"):
            r = par.add_run(part[1:-1]); r.font.name = "Consolas"; r.font.size = Pt(size - 1)
        else:
            r = par.add_run(part)
        if r.font.name is None:
            r.font.name = BODY_FONT
        if r.font.size is None:
            r.font.size = Pt(size)
        if bold_all:
            r.bold = True
        if color is not None:
            r.font.color.rgb = color
    return par


def add_page_number_footer(section):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("u-FIR presentation brief  |  ")
    r.font.size = Pt(8); r.font.name = BODY_FONT; r.font.color.rgb = MUTED
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    run_el = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    sz = OxmlElement("w:sz"); sz.set(qn("w:val"), "16"); rpr.append(sz)
    run_el.append(rpr)
    t = OxmlElement("w:t"); t.text = "1"; run_el.append(t)
    fld.append(run_el)
    p._p.append(fld)


# ---------- block renderers ----------

def r_title(doc, payload):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    inline(p, payload, size=24, color=ACCENT, bold_all=True)


def r_subtitle(doc, payload):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(14)
    inline(p, payload, size=12, color=MUTED)


def r_h1(doc, payload):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(20)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    inline(p, payload, size=17, color=ACCENT, bold_all=True)
    pPr = p._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    b = OxmlElement("w:bottom")
    b.set(qn("w:val"), "single"); b.set(qn("w:sz"), "8")
    b.set(qn("w:space"), "4"); b.set(qn("w:color"), "1F3B63")
    bdr.append(b); pPr.append(bdr)


def r_h2(doc, payload):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(13)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    inline(p, payload, size=13, color=ACCENT, bold_all=True)


def r_h3(doc, payload):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(9)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    inline(p, payload, size=11.5, bold_all=True)


def r_p(doc, payload):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(6)
    inline(p, payload)


def r_bullets(doc, payload):
    for item in payload:
        lvl = 0
        if isinstance(item, tuple):
            item, lvl = item
        p = doc.add_paragraph(style="List Bullet" if lvl == 0 else "List Bullet 2")
        p.paragraph_format.space_after = Pt(2)
        inline(p, item)


def r_numbered(doc, payload):
    for i, item in enumerate(payload, 1):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.8)
        p.paragraph_format.first_line_indent = Cm(-0.8)
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(f"{i}.  "); r.bold = True; r.font.name = BODY_FONT; r.font.size = Pt(11)
        inline(p, item)


def r_table(doc, payload):
    rows = payload
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.alignment = WD_TABLE_ALIGNMENT.LEFT
    t.autofit = True
    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            cell = t.cell(ri, ci)
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(3)
            if ri == 0:
                inline(p, val, size=10, color=RGBColor(0xFF, 0xFF, 0xFF), bold_all=True)
                shade(cell, HEAD_FILL)
            else:
                inline(p, val, size=10)
                if ri % 2 == 0:
                    shade(cell, "F5F7FA")
            cell_borders(cell)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def _box(doc, label, text, fill):
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.LEFT
    cell = t.cell(0, 0)
    cell.text = ""
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    if label:
        r = p.add_run(label + "  ")
        r.bold = True; r.font.name = BODY_FONT; r.font.size = Pt(10.5)
        r.font.color.rgb = ACCENT
    inline(p, text, size=10.5)
    shade(cell, fill)
    cell_borders(cell, color="D9C9A8" if fill == WARN_FILL else "C7CEDB", sz=8)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def r_warn(doc, payload):
    _box(doc, "WATCH OUT —", payload, WARN_FILL)


def r_note(doc, payload):
    _box(doc, "SAY THIS —", payload, NOTE_FILL)


def r_plain_note(doc, payload):
    _box(doc, "", payload, NOTE_FILL)


def r_spacer(doc, payload):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(payload or 6)


def r_pagebreak(doc, payload):
    doc.add_page_break()


def r_image(doc, payload):
    path, caption = payload
    pic = doc.add_paragraph()
    pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pic.paragraph_format.space_before = Pt(4)
    pic.paragraph_format.space_after = Pt(2)
    pic.add_run().add_picture(path, width=Cm(17.0))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_after = Pt(10)
    r = cap.add_run(caption)
    r.italic = True
    r.font.size = Pt(9)
    r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)


RENDER = {
    "title": r_title, "subtitle": r_subtitle,
    "h1": r_h1, "h2": r_h2, "h3": r_h3,
    "p": r_p, "bullets": r_bullets, "numbered": r_numbered,
    "table": r_table, "warn": r_warn, "note": r_note, "plain": r_plain_note,
    "spacer": r_spacer, "pagebreak": r_pagebreak, "image": r_image,
}


# ---------- content ----------

CONTENT = []

CONTENT += [
    ("title", "u-FIR — Presentation Preparation Brief"),
    ("subtitle", "AI-Enabled Unified First Information Report  ·  AP Prohibition & Excise Department (AI Living Labs)  ·  Prepared 10 December 2026"),
    ("plain", "Read this as though you are seeing the project for the first time. Each part answers one question: what was asked for, what was built, how it works, why it beats the alternatives, and what we would do next. Anything marked **WATCH OUT** is a question a judge is likely to ask. Anything marked **SAY THIS** is a line you can use as-is."),
]

# ===================== PART 1 =====================
CONTENT += [
    ("h1", "Part 1 — What was asked for"),

    ("h2", "1.1  Who the client is (get this right or everything else sounds wrong)"),
    ("p", "**Andhra Pradesh Prohibition & Excise Department. Not the police.**"),
    ("p", "This matters because the scope is narrow: illicit liquor, jaggery wash, toddy, duty-paid liquor violations, shop and bar licence violations, and ganja. **No theft, no assault, no murder.** If a judge asks \u201chow does this handle a murder FIR?\u201d, the correct answer is \u201cout of scope \u2014 this department only registers excise and prohibition offences.\u201d"),
    ("bullets", [
        "**208 excise stations** across the state.",
        "**About 300 users**: 208 stations plus about 50 district and divisional offices.",
        "The **SHO (Station House Officer)** is the lowest role and does nearly all the data entry.",
    ]),

    ("h2", "1.2  The problem in one sentence"),
    ("p", "Every one of those 208 stations writes its FIRs, case diaries and charge sheets as **free text**, in **English, Telugu, or a mix** \u2014 each station in its own style. So finding a repeat offender, or answering \u201chow many cases under this section at this station\u201d, means a human reading paper files."),

    ("h2", "1.3  There are two requirement sources, and they disagree"),
    ("p", "This is the single most important thing to understand before walking in."),
    ("table", [
        ["Source", "Date", "What it asked for"],
        ["The hackathon **web page**", "October 2026", "Ten AI-flavoured items (see 1.4)"],
        ["The **orientation call** with Vivek, Deputy Commissioner, Excise", "19 November 2026", "Four concrete priorities (see 1.5)"],
    ]),
    ("p", "**The call is later and more specific, so it wins.** And the Deputy Commissioner said something you must be ready to repeat: he sees AI as needed in **exactly two places** \u2014 the **charge sheet** and the **prediction**. He called everything else \u201cdatabase management\u201d."),
    ("p", "So the website wants an AI showcase; the customer wants a working FIR portal. **The project was built to satisfy both, and the demo leads with what the customer asked for.**"),

    ("h2", "1.4  The ten items from the web page"),
    ("numbered", [
        "Turn free-text records into structured, searchable data",
        "Give a quick summary of any case",
        "Suggest the legal sections that apply",
        "Find repeat offenders and criminal networks",
        "Draft case diaries and charge sheets automatically",
        "Show crime hotspots on a map",
        "Provide a question-and-answer assistant that respects each officer's role",
        "Keep a record of every AI output and officer decision (an audit trail)",
        "Deliver it through a dashboard or an API",
        "In the pilot, predict risk with more than 90% accuracy",
    ]),
    ("warn", "**Item 10 is a trap.** The 90% figure appears only on the website and was **never mentioned in the call**. We report it, but we also explain why plain accuracy is a misleading measure here: most people never re-offend, so a model that always says \u201cno\u201d already scores 76.3%. See Part 4."),

    ("h2", "1.5  What the department actually wants \u2014 the four priorities"),
    ("p", "These came straight from the Deputy Commissioner on the orientation call. Memorise the four letters."),

    ("h3", "A.  A portal that generates the FIR"),
    ("bullets", [
        "The SHO enters a case **as soon as it is detected**.",
        "The FIR comes out in **the department's own prescribed format**.",
        "The **FIR number is generated automatically**.",
        "**\u201cNo manual typing and no manual signing.\u201d**",
        "Fields: accused name, father's name, address, place of offence, type of offence, section and Act, who registered it, the complainant, the station, the seizures, and the brief facts.",
        "The SHO can **edit the details before the FIR is finalised**.",
    ]),

    ("h3", "B.  The other documents, from that same single entry"),
    ("bullets", [
        "Letter of advice to the Chemical Examiner (the lab).",
        "Remand report.",
        "A third document he said sounded like **\u201crisk card\u201d** \u2014 the name is unclear on the recording. We believe it is the **\u201cArrest Card\u201d** listed as an enclosure in their own remand report format.",
        "Case diary.",
        "**Later:** a model charge sheet built from the case history, which the SHO corrects, cross-checks and files in court.",
        "Other statutorily required documents \u2014 the department will send the list.",
        "**Key line:** when \u201cGenerate FIR\u201d is clicked, the other documents should come **with it**.",
    ]),

    ("h3", "C.  A case database that answers questions"),
    ("bullets", [
        "One repository of all case data, queryable at any time.",
        "**Head office and district officers run their review meetings from the portal**, instead of ringing field officers for figures.",
        "Example query: how many cases at this station, under this section, of this Act \u2014 **and the answer must match the department's own figures**.",
        "Track what happens **after** registration: later arrests, accused who absconded and were arrested afterwards, confiscation of seized property, and auction of that property.",
        "**A dashboard is wanted now.** A chatbot over the whole database is a welcome extra.",
    ]),

    ("h3", "D.  Crime patterns and prediction \u2014 \u201cthis is where they want the AI\u201d"),
    ("bullets", [
        "**Village profile:** for a village in a mandal, which crimes happen there, and in which part of the year.",
        "**Forecast for the coming month:** where to concentrate the force, and what crime to expect in which area, from past data.",
        "He openly accepts that **two years of data cannot predict much**. He wants confidence that the system is **robust and useful**.",
    ]),

    ("h2", "1.6  Constraints"),
    ("table", [
        ["Constraint", "What was said"],
        ["Users", "About 300; at least **200 visits a day**"],
        ["Freshness", "Data reflected **minute to minute**, not an end-of-day batch"],
        ["Platform", "**Web only.** No mobile app needed."],
        ["Tech stack", "Any. Cloud platforms and open-source models are both allowed."],
        ["Security", "\u201cOf the highest order\u201d \u2014 the records hold personal details of real individuals"],
        ["Later", "Integration with the department's other applications (none named)"],
    ]),

    ("h2", "1.7  What they gave us"),
    ("bullets", [
        "**TESTDATA.xlsx** \u2014 two years of the real case register: **5,098 rows, 14 stations** (East Godavari and Eluru), **January 2025 to October 2026**.",
        ("Accused names are **masked** as \u201cTest Accused-N\u201d. No father's name, age or phone.", 1),
        ("**No written documents**, and no later case history (no arrests, charge sheets or auctions).", 1),
        ("Latitude and longitude on every row.", 1),
        "The section of the Act for each offence type, as a column.",
        "The **AP Excise Act, the NDPS Act, and five Government Orders**.",
        "**Blank formats, in two batches:** 4 December \u2014 FIR form, and the BNSS notice / grounds of arrest / arrest intimation forms. 10 December \u2014 typed FIR form, Case Diary Part I, remand report, letter of advice, charge sheet, destruction proposal, vehicle confiscation proposal.",
    ]),

    ("h2", "1.8  Explicitly not needed for the demo"),
    ("bullets", [
        "Digitising **handwritten** legacy records \u2014 that is a later stage.",
        "A mobile app.",
    ]),

    ("h2", "1.9  How they will judge it \u2014 say this back to them"),
    ("bullets", [
        "**\u201cThe demo need not be perfect.\u201d** They will judge whether the system is **robust**, and whether it can be **adapted to their needs**.",
        "A good demo shows **one complete journey**: enter the details, see them captured correctly, generate the FIR at a click, edit it, then the case diary and the charge sheet.",
        "Details must be captured accurately, with the **right links between records**.",
        "**Results will be checked against the data they supplied, because they know what they gave us.**",
    ]),
    ("p", "That last point is why the Evaluation page exists, and why the load was verified station by station: 5,098 rows in, 5,098 cases out."),

    ("h2", "1.10  Still open with the department \u2014 have these ready"),
    ("p", "Raising these yourself makes you look like a vendor who read the brief, not a hackathon team."),
    ("numbered", [
        "The real name of the **\u201crisk card\u201d** document (likely the Arrest Card).",
        "The **full list** of statutory documents they want.",
        "The list of **review-meeting queries** they need.",
        "The two **missing formats**: Arrest Card and Special Report. We built both in our own layout, clearly marked as ours.",
        "**Cr.P.C. or BNSS?** Their formats still cite Cr.P.C.; our drafts print the BNSS sections with a note.",
        "**How is the FIR to be signed**, given they said \u201cno manual signing\u201d?",
        "Is **cloud AI permitted** on real case data?",
        "**Their sheet's own total does not add up.** The \u201cnumbers\u201d column Total row says **2,366**; the sum of its own rows is **2,369.07**. We found an inconsistency inside their own data \u2014 raise it politely, it proves we actually loaded it.",
    ]),

    ("note", "\u201cYou asked for a portal where an officer enters a case once and the FIR plus every accompanying document comes out in your format; a database your review meetings can trust; and a forecast of where to send your force next month. That is what we will show first. The AI intelligence layer sits on top of it.\u201d"),
]

# ===================== PART 2 =====================
CONTENT += [
    ("pagebreak", None),
    ("h1", "Part 2 \u2014 What was actually built"),

    ("h2", "2.0  The one-sentence answer"),
    ("note", "\u201cAn officer enters the case once. The FIR and eleven other documents come out in the department's own formats, the review-meeting figures update the same minute, and the forecast tells you which villages to watch next month. It runs on one laptop, offline, at zero cost.\u201d"),

    ("h2", "2.1  What the thing physically is"),
    ("table", [
        ["Layer", "Technology", "Why"],
        ["Web app", "React + TypeScript (Vite)", "English / \u0c24\u0c46\u0c32\u0c41\u0c17\u0c41 toggle, works on a phone, light and dark"],
        ["API", "Python + FastAPI", "Role check on **every single endpoint**"],
        ["Database", "SQLite (PostgreSQL for the pilot)", "Zero setup \u2014 the whole demo runs from one file"],
        ["AI", "Switchable: **offline rules** / Claude / local model", "Offline is the default and costs nothing"],
        ["Audit", "Hash-chained log", "Tamper-evident"],
    ]),
    ("p", "**Verified on 10 December, not claimed: 72 tests pass.** The written docs still say 67 \u2014 the newest feature added five more."),

    ("h2", "2.2  Against Priority A \u2014 the FIR portal  (Done)"),
    ("bullets", [
        "**Register a case** form: station, date and time, kind of crime, place (village and mandal), accused, property seized, vehicle, facts, complainant, investigating officer \u2014 plus optional boxes for every extra particular the 10 December typed FIR form asks for (date of birth, nationality, caste, door number, street, PIN, container type, sample in ml, vehicle colour, owner and value, reason for delay, witnesses).",
        "**The crime number is generated automatically** \u2014 the next number for that station, that year.",
        "**Section suggestions appear while you type**, drawn from the station's own earlier practice.",
        "**Edit freely, then \u201cFinalise the FIR\u201d** \u2014 the FIR locks, and the lock is written to the audit trail.",
        "**Caste and religion are captured because the form asks for them, and are never used in any scoring.** Say that line out loud; it pre-empts a fairness question.",
    ]),
    ("warn", "**\u201cWhat if two officers save at the same second?\u201d** The station row is write-locked first, so the second save waits and reads the number just used. **Tested with eight simultaneous saves.** Before that fix the second save crashed with an integrity error."),

    ("h2", "2.3  Against Priority B \u2014 the documents  (Done)"),
    ("p", "**One button: \u201cGenerate FIR and all documents.\u201d** Twelve document types, all filled by fixed rules from the single entry."),
    ("table", [
        ["#", "Document", "Format source"],
        ["1", "**FIR** (\u201cUnder Section 173 BNSS-2023\u201d)", "Department, 10 Dec"],
        ["2", "**Case Diary Part I**", "Department, 10 Dec"],
        ["3", "**Remand report**", "Department, 10 Dec"],
        ["4", "**Letter of advice to the Chemical Examiner**", "Department, 10 Dec"],
        ["5", "**Charge sheet**", "Department, 10 Dec"],
        ["6", "**Vehicle confiscation proposal**", "Department, 10 Dec"],
        ["7", "**Destruction proposal** (station and period)", "Department, 10 Dec"],
        ["8", "Notice for appearance, s.35(3) BNSS", "Department, 4 Dec"],
        ["9", "Grounds of arrest, s.47(1) BNSS", "Department, 4 Dec"],
        ["10", "Intimation of arrest, s.48(1) BNSS", "Department, 4 Dec"],
        ["11", "**Special report**", "**u-FIR's own layout**"],
        ["12", "**Arrest card**", "**u-FIR's own layout**"],
    ]),
    ("bullets", [
        "Items 8, 9, 10 and 12 are produced **per accused**. A case with one arrest produces **8 papers**. The pack adds the vehicle proposal only when a vehicle was seized, and the remand report names only the accused actually in custody.",
        "Every document downloads as a **Word file** on the department's own paper size and font, with the form rows and statements as ruled tables.",
    ]),
    ("warn", "**Numbers 11 and 12 carry an orange warning box on screen and a bordered box at the top of the Word file**, saying the layout is u-FIR's, because the department never sent those two formats. **Point at that box yourself.** It is the single most credibility-building thing in the demo: it proves you do not fake things."),

    ("h2", "2.4  Against Priority C \u2014 the database  (Done)"),
    ("bullets", [
        "**5,098 rows in, 5,098 cases out.** Every station's count matches. Litres **7,61,169.946**, kilograms **33,304.07**, vehicles **230** \u2014 all match the sheet's own Total row exactly.",
        "**Reports** screen: count by station, district, Act, section, kind of crime, month, year, mandal or village. A **chart above the table**, and a menu to change what is counted: cases, litres, kilograms, accused, still to be arrested, vehicles. **CSV download** for Excel.",
        "**\u201cAccused still to be arrested\u201d** tab, oldest first.",
        "**After registration** tab on each case: later arrest, charge sheet filed, confiscation, auction. The department's register holds no such history, so these lists start empty \u2014 that is their data, not our gap.",
        "**Minute to minute:** every figure is computed from the database when the page opens. There is no overnight batch. The one exception is the forecast, which is rebuilt by a command.",
    ]),

    ("h2", "2.5  Against Priority D \u2014 patterns and prediction  (Done, honestly)"),
    ("bullets", [
        "**Village profile:** cases month by month, kinds of crime, sections charged, who detected them, a map, and the kind of crime to expect next month.",
        "**Next-month forecast:** every village ranked by the chance of a case, **with its reasons stated**, shown as a list and on the map coloured High, Medium or Low.",
        "**Kind of crime to expect:** uses the village's own last 12 months, else its earlier cases, else its mandal.",
    ]),
    ("p", "**All three are backtested** \u2014 trained on the past and tested on months they never saw. The figures are in Part 4."),

    ("h2", "2.6  The intelligence layer (the website's ten items)"),
    ("bullets", [
        "**Extraction** \u2014 reads FIRs, case diaries and charge sheets in English, Telugu or a mix, and pulls out accused, seizures, vehicles and sections. **Every extracted value links back to its exact place in the original text**: click it and the source quote highlights. That is the answer to \u201chow do we trust it?\u201d",
        "**Same person across records** \u2014 \u201cKolla Venkata Ramana\u201d = \u201cK. V. Ramana\u201d = the same name in Telugu script. Telugu-aware probabilistic matching on name, father's name, age to birth year, village, phone and alias.",
        "**Networks** \u2014 Louvain community detection and centrality over co-accused, shared vehicles and shared phones.",
        "**Legal sections** \u2014 suggested from a **verified catalogue of 130 sections across 5 Acts** (India Code and AP Gazette, with the source URL stored per section), evidenced by earlier charging practice, and it **flags where two stations charge the same offence differently**.",
        "**Risk models** \u2014 three LightGBM models (people, licensed outlets, villages) with **SHAP reasons**, time-split backtested.",
        "**Hotspot map**, **role-aware Assistant**, **tamper-evident audit trail**, **Evaluation page**, and a **REST API**.",
    ]),

    ("h2", "2.7  Two things they never asked for \u2014 the \u201cwow\u201d moments"),
    ("h3", "a)  Scanned paper to case"),
    ("p", "Upload a photo or PDF of a typed FIR. It is read **on the laptop with no internet** (RapidOCR on ONNX Runtime), fills the Register form, and shows a yellow box listing what was filled and what to check. The scan stays attached to the case. Printed English is read on the laptop. **Handwriting and Telugu** (added 11 December) are read by the AI model instead: see 9.7."),
    ("h3", "b)  Case papers to brief"),
    ("p", "Upload **all the papers of one case at once** (up to 25: FIR, seizure mahazar, arrest memo, statements, chemical examiner's report, property sheet \u2014 as scans, PDFs, Word or Excel). It reads them **together** and produces the facts with the paper each came from, who-is-who, a timeline, the lab findings, **where the papers contradict each other**, and **which papers a charge sheet is still missing**."),
    ("p", "On the sample folder of seven papers it catches that the mediator's statement says **25 L** where every other paper says **30 L**, and reports that the remand report, the second mediator's statement and the vehicle owner's papers are missing."),
    ("note", "**That contradiction-catching is the best single moment in the demo.** No competitor will have it, and it is exactly what an investigating officer actually needs."),

    ("h2", "2.8  The two-dataset rule \u2014 know this cold"),
    ("p", "The department masked the accused names (\u201cTest Accused-N\u201d), with no father's name, age or phone. **So repeat offenders, networks and person risk are mathematically impossible on their data.** Hence two datasets, never mixed:"),
    ("table", [
        ["", "Department test data (dept)", "Sample data (sample)"],
        ["What it is", "Their real 5,098-case register", "A seeded synthetic simulation"],
        ["What it shows", "FIR, documents, reports, forecast, section suggestions", "Repeat offenders, networks, person risk, document reading"],
        ["Villages", "Real (1,300)", "Real, from OpenStreetMap (252)"],
    ]),
    ("p", "Enforced in the database (a `dataset` column on districts, stations, users and cases) and in **every query** through `case_scope`. Every account lives in exactly one. Sample cases are stamped **\u201cSample\u201d** on every screen and every document, and are never counted in the department's figures."),
    ("note", "\u201cWe never fill a blank in your data, never mix made-up records into your counts, and never try to un-mask your accused.\u201d"),

    ("h2", "2.9  Roles \u2014 four of them, enforced on the server"),
    ("table", [
        ["Role", "Scope", "Notable"],
        ["**Constable**", "Own station", "View and chat only. **Phones masked, no risk scores, cannot register a case.**"],
        ["**Station House Officer**", "Own station", "Registers cases, accepts sections, edits drafts, sees risk"],
        ["**District Officer**", "Whole district", "Also resolves identity matches"],
        ["**Commissioner's Office**", "All districts", "Also sees the audit trail; **cannot register a case**"],
    ]),
    ("p", "**This is checked on the server, on every endpoint, and on every tool the Assistant can call** \u2014 not hidden in the interface. Log in as the constable for ten seconds to prove it."),

    ("h2", "2.10  The honest scoreboard"),
    ("table", [
        ["Status", "Items"],
        ["**Done**", "FIR portal; automatic crime number; edit, finalise and lock; 10 of 12 documents in department formats; Word export; one-click pack; reports with charts and CSV; counts matching the sheet; follow-up recording; dashboard; four roles; audit trail; section suggestions; networks; risk; hotspot map; Evaluation page; API"],
        ["**Partly done**", "Arrest Card and Special Report (our layout \u2014 format not received); village profile (22 months cannot confirm a season); forecast (modest \u2014 see Part 4); Assistant (fixed rules, English); OCR (printed English only); security (no single sign-on, encryption or audit yet); summaries (template, not AI-written)"],
        ["**Not yet**", "Load test for 300 users; digital signing; semantic search; integration with their other systems; **any live AI model run**"],
    ]),

    ("h2", "2.11  The thing you must say about AI"),
    ("p", "**The AI language-model mode is fully built and has never been switched on.** Not once. Zero paid API calls in the project's life."),
    ("bullets", [
        "The default is **offline**: rules, statistics and templates. Free.",
        "The Claude path refuses every call unless `.env` contains `UFIR_PAID_API_APPROVED=true`, and stops dead at a **$1 spending limit**.",
        "`ufir estimate extract` prices a run before it happens \u2014 about $0.56 for all 1,497 documents.",
        "The AI narrative drafting checks **every figure against the entry** and prints `[CHECK: ...]` for anything it cannot verify.",
    ]),
    ("note", "\u201cYour records hold personal details of real individuals. We were not going to send them to a cloud model before you told us that is allowed. So we built the whole thing to work without AI first, and the AI is a switch you control \u2014 with a spending cap and a full audit trail.\u201d"),
    ("p", "That answers the security question, the cost question and the \u201cis it just a ChatGPT wrapper?\u201d question in one breath."),
]

# ===================== PART 3 =====================
CONTENT += [
    ("pagebreak", None),
    ("h1", "Part 3 \u2014 The techniques used"),

    ("h2", "3.0  The one principle behind every choice"),
    ("note", "**Offline-first, and every answer must be traceable to its source.**"),
    ("p", "Nothing is a black box. Every extracted value points at the text it came from; every section suggestion cites the official Act and how often the station charged it before; every risk score lists its top three reasons in plain English. **That is a deliberate design decision, not an accident** \u2014 in a department that takes cases to court, \u201cthe computer said so\u201d is worthless."),

    ("h2", "3.1  Reading records \u2014 rule-based extraction"),
    ("p", "**Technique:** pattern matching tuned to how excise records are actually written, plus the department's own vocabulary in both languages."),
    ("bullets", [
        "Person patterns: `Name S/o Father, aged N, R/o Village` \u2014 including joined initials (`S.T.`), aliases (`Ramana @ Chinna`) and relation markers `S/o`, `D/o`, `W/o`.",
        "Seized-item vocabulary with English **and Telugu** synonyms: fermented wash (jaggery wash, FJW, \u0c2c\u0c46\u0c32\u0c4d\u0c32\u0c02 \u0c0a\u0c1f); ID liquor (illicitly distilled, natu sara, \u0c28\u0c3e\u0c1f\u0c41 \u0c38\u0c3e\u0c30\u0c3e); NDPL (non-duty-paid, other-state liquor); ganja (\u0c17\u0c02\u0c1c\u0c3e\u0c2f\u0c3f); IMFL.",
        "Separate parsers for quantities, vehicle numbers, phones, dates and section citations.",
    ]),
    ("p", "**Why rules and not AI?** Free, instant, deterministic and auditable. The language-model extractor exists for the messy real records rules cannot handle \u2014 and the Evaluation page is built to compare the two head to head."),
    ("warn", "**\u201cIsn't regex fragile?\u201d** \u201cYes, and that is why we measure it and why the AI path exists. On our test documents the rule extractor finds 98.6% of accused with no false positives. On your real records it will do worse \u2014 that is exactly what the pilot's first task measures.\u201d"),

    ("h2", "3.2  Telugu \u2014 the part nobody else will have done"),
    ("numbered", [
        "**Transliteration** \u2014 a hand-written Telugu-script to Latin table (vowels, consonants, matras, virama, anusvara, visarga, Telugu digits) with no external dependency. It even handles anusvara assimilation: \u0c02 becomes \u201cn\u201d before the stops it assimilates to, otherwise \u201cm\u201d (Simha, Samskrutam).",
        "**Phonetic folding** \u2014 so the romanisation convention does not matter: t/th, s/sh, srinu = seenu = sreenu = srinivas, laxmi = luxmi = lakshmi, venkat = venkta = venkata.",
        "**Telugu naming conventions** \u2014 Telugu names put the **family name (intiperu) first** and often shorten it to an initial. So comparison ignores word order, lets **an initial match a full word**, strips honorifics and markers (Sri, Smt, late, A1, S/o), and gives **very common name-parts little weight** (rao, babu, kumar, naidu, reddy, venkata, shaik), because \u201cVenkata Rao\u201d matching \u201cVenkata Rao\u201d means almost nothing.",
    ]),
    ("p", "**That is how \u201cKolla Venkata Ramana\u201d = \u201cK. V. Ramana\u201d = \u201cVenkataramana K\u201d = \u0c15\u0c4b\u0c32\u0c4d\u0c32 \u0c35\u0c46\u0c02\u0c15\u0c1f \u0c30\u0c2e\u0c23.**"),
    ("note", "**Pilot upgrade path:** \u201cFor display-quality romanisation we would swap in AI4Bharat's IndicXlit. For matching, ours is sufficient, because spellings are folded to a phonetic key anyway.\u201d"),

    ("h2", "3.3  Same person across records \u2014 probabilistic record linkage"),
    ("p", "**Technique: Fellegi\u2013Sunter style log-odds scoring** \u2014 the standard method in census and health record linkage \u2014 made explainable."),
    ("table", [
        ["Step", "What happens"],
        ["**1. Tie within a case**", "Register A1 + FIR A1 + charge sheet A1 = one \u201ccase-person\u201d"],
        ["**2. Blocking**", "Candidate pairs only where a phone matches anywhere, or a name-part key matches **within the same district** \u2014 avoids comparing everyone with everyone"],
        ["**3. Evidence weights**", "Log-odds added up: name similarity (Telugu-aware), father's name, **birth year implied by age at each case date**, residence, phone, alias. Prior log-odds = \u22123.0"],
        ["**4. Guarded merging**", "Merge strongest first, but **refuse** a merge the evidence contradicts: different fathers, ages ten years apart, or two different accused **in the same case**"],
        ["**5. Thresholds**", "**0.97 and above merges automatically. 0.60 to 0.97 goes to an officer review queue.** Officer decisions are honoured on every future re-run"],
    ]),
    ("note", "**Step 4 is the clever bit \u2014 name it.** \u201cNaive matching chains: A matches B, B matches C, therefore A = C, and you end up merging half the district into one person. We explicitly block a merge when the evidence says they are different people.\u201d"),
    ("p", "**Why we built our own instead of using Splink:** the plan allowed either; ours gives per-pair explainable evidence an officer can read, and handles Telugu names natively."),

    ("h2", "3.4  Criminal networks \u2014 graph theory"),
    ("p", "**Technique:** a NetworkX graph, **Louvain community detection**, and **betweenness centrality**."),
    ("bullets", [
        "**Edges** (weighted and accumulated): booked together, same vehicle across cases, shared phone number.",
        "**Communities** are candidate networks, filtered to a minimum of **4 people** and a link density of at least **1.2 links per member** \u2014 so three men caught once together are not called a syndicate.",
        "**Betweenness centrality** highlights the people who connect otherwise separate groups: **likely organisers or suppliers**, because they are the bridge, not necessarily the most-arrested.",
    ]),
    ("note", "\u201cThe most important man in a network is often not the one with the most cases. He is the one who connects two groups that otherwise never touch.\u201d"),

    ("h2", "3.5  Legal sections \u2014 catalogue, practice and rules"),
    ("p", "Three ingredients, deliberately kept separate:"),
    ("numbered", [
        "**A verified catalogue** \u2014 130 sections across 5 Acts, each read from **India Code or the AP Gazette**, with the **source URL stored per section** and the open questions recorded.",
        "**Earlier practice** \u2014 how often similar earlier cases at *this station*, and across *all stations*, charged it. Always drawn from **the same dataset** as the case; the two are never mixed.",
        "**Explicit rules** \u2014 enhanced punishment for repeat offences (APEA s.44 / APPA s.25-A / NDPS s.31), conspiracy (s.50-B / 8-C / 29), and the NDPS small and commercial quantity tiers.",
    ]),
    ("warn", "**The guard rail that matters most, say it verbatim:** \u201cWith a language model enabled, the model can only re-rank and explain the same verified candidates. It physically cannot introduce a section that is not in the catalogue.\u201d An AI inventing a legal section in a charge sheet would be a catastrophe; the architecture makes it impossible."),
    ("p", "It also **flags inconsistent practice between stations** \u2014 for example Chintalapudi charges `7-A r/w 8(e)` where most stations charge `7-B r/w 8-B` for the same offence. So a \u201cwrong\u201d suggestion is not always wrong; it may be a station out of step. That is a genuine governance finding for the department."),

    ("h2", "3.6  Risk models \u2014 gradient boosting, honestly tested"),
    ("p", "**Technique: LightGBM** (gradient-boosted trees), three models:"),
    ("table", [
        ["Model", "Question it answers"],
        ["Person risk", "Will this person be booked again within 12 months?"],
        ["Outlet risk", "Will this licensed outlet fail its next decoy check?"],
        ["Place risk", "Will this village see an offence next month?"],
    ]),
    ("bullets", [
        "**Labels come from the records themselves** (later cases, later decoy results). **No answer key is involved** \u2014 which means the identical backtest runs unchanged on real data. That is the whole argument for robustness.",
        "**Time-split:** trained on years 1 to 4, with **year 5 held out**. Not a random split \u2014 a random split would leak the future into the past.",
        "**Reasons: LightGBM's built-in TreeSHAP** (`pred_contrib=True`) gives the top three contributing features per person, each rendered as a plain-English phrase. Contributions below 0.02 are dropped so noise is not shown.",
    ]),

    ("h2", "3.7  Village forecast \u2014 deliberately simple, and that is the point"),
    ("p", "**Question:** will this village see at least one case next month? **Eight features, all from case counts only:** `lag1`, `lag3`, `lag6`, `active_months_6`, `months_since_last`, `rate_so_far`, `mandal_lag3`, and `trend` (lag3/3 minus lag6/6)."),
    ("p", "Each renders as a reason in words: \u201c3 cases in the last 3 months\u201d, \u201ccases in 4 of the last 6 months\u201d, \u201crising in the last 3 months\u201d."),
    ("note", "**Why so plain?** \u201cThe register covers under two years. A complex model on 22 months would overfit and lie to you. You told us two years cannot predict much \u2014 our test agrees with you.\u201d"),
    ("p", "**And crucially it is benchmarked against the rule an officer would use anyway** \u2014 \u201cthe villages with the most cases in the last three months\u201d. We report where we beat it **and where we do not**. See Part 4. **No seasonality is claimed:** festival and harvest effects cannot be learned from 22 months, so the village page says so explicitly."),

    ("h2", "3.8  Kind of crime to expect \u2014 a fallback chain"),
    ("p", "The share of each kind among the village's cases in the **last 12 months**; if it had no cases in that window, **all its earlier cases**; if none at all, **its mandal's last 12 months**. Backtested the same honest way: every case in the last four complete months is judged only from the months before it, and compared against the simple rule \u201cexpect the most common kind in the whole register\u201d."),

    ("h2", "3.9  Search"),
    ("p", "**SQLite FTS5** full-text index over documents and register text, ranked by **BM25**, with `snippet()` for highlighted excerpts \u2014 **plus** the Telugu-aware name matcher from 3.2 for people, and parsers for vehicles and phones. **Every result is filtered by the officer's data scope before it is returned.**"),
    ("warn", "**If asked about semantic or vector search:** \u201cNot integrated. It is keyword plus Telugu-aware name matching today. BGE-M3 embeddings are the planned addition \u2014 but name matching mattered more, because the actual failure mode in these records is spelling, not synonyms.\u201d"),

    ("h2", "3.10  Reading scanned paper \u2014 OCR"),
    ("p", "**RapidOCR (PP-OCRv6 small) on ONNX Runtime**, with the models bundled in the package, **running offline and free**. PDFs are handled by **PyMuPDF**: it uses the text layer if there is one, else OCR at **200 dpi**, up to 10 pages, with a 15 MB limit. Files are kept by **SHA-256** in `data/scans/`."),
    ("p", "About 3 to 4 seconds a page on the laptop, and 99% confidence on our sample. **Printed English only.** One real quirk we handle: OCR reads \u201cA1\u201d as \u201cAl\u201d, so the arrest reader allows for it."),

    ("h2", "3.11  Case papers to brief \u2014 rule-based reconciliation"),
    ("p", "Each paper is read (scans and PDFs by OCR; Word, Excel and text directly), kept exactly as received, and **recognised by its heading**. Then the papers are read *together* to produce facts with their sources, who-is-who, a timeline, the lab findings, **disagreements across papers** (quantities, vehicle numbers, dates, sections), and **which papers a charge sheet still needs**."),
    ("note", "\u201cBy default nothing is guessed, and a fact not written in a paper is not shown.\u201d"),

    ("h2", "3.12  Audit trail \u2014 hash chaining"),
    ("p", "Every row stores the **SHA-256 hash of the previous row** (genesis is 64 zeros), computed over a canonical JSON of the timestamp, actor, action, entity, model and payload. Editing or deleting any entry **breaks the chain from that point on**, and `verify_chain` reports exactly where."),
    ("warn", "**Be precise in wording:** it **detects** tampering; it does not **prevent** it. That correction was deliberately made in the project's own documents \u2014 do not overclaim it."),

    ("h2", "3.13  Security technique"),
    ("bullets", [
        "Role and jurisdiction scoping applied **where data is read** \u2014 a single `case_scope` predicate injected into every query, not a filter in the interface.",
        "The same scoping wraps **every tool the Assistant can call**, so neither the rules nor a language model can see records the officer cannot.",
        "Phone numbers masked from constables.",
        "Dataset separation enforced in the same layer.",
    ]),

    ("h2", "3.14  The AI layer \u2014 three providers behind one interface"),
    ("table", [
        ["Provider", "What runs"],
        ["`offline` (default)", "Rules, statistics, templates. Free."],
        ["`claude`", "Haiku 5.5 through the **Batch API** (50% off) for bulk extraction; Opus 5.5 for reasoning, summaries, drafts and the assistant"],
        ["`local`", "Any OpenAI-compatible endpoint \u2014 Ollama now, **vLLM on-premises for the pilot**"],
    ]),
    ("bullets", [
        "**Structured output with source quotes** \u2014 the extractor must return the quote it took each value from.",
        "**Spending guard** \u2014 refuses every call unless explicitly approved, with a hard stop at a dollar limit.",
        "**Disk cache** \u2014 an unchanged request is never paid for twice.",
        "**Cost estimation before running** (`ufir estimate`).",
        "**Figure verification** \u2014 AI-drafted narrative figures are checked against the entry, and anything unverifiable prints `[CHECK: ...]`.",
    ]),
    ("note", "**The `local` option is the trump card on the security question:** \u201cIf cloud AI is not permitted on real case data, we change one configuration value and run the same system against a model on your own hardware. Nothing else changes.\u201d"),

    ("h2", "3.15  Cheat-sheet \u2014 technique per capability"),
    ("table", [
        ["Capability", "Technique"],
        ["Read free text", "Rule patterns plus bilingual department vocabulary"],
        ["Telugu matching", "Custom transliteration, phonetic folding, intiperu-aware comparison"],
        ["Same person", "Fellegi\u2013Sunter log-odds linkage, blocking, guarded merging, 0.97 / 0.60 thresholds"],
        ["Networks", "NetworkX, Louvain, betweenness centrality"],
        ["Sections", "Verified catalogue, practice frequency, statutory rules; the model only re-ranks"],
        ["Risk", "LightGBM with TreeSHAP, time-split backtest, labels from the records"],
        ["Forecast", "LightGBM on 8 count features, backtested against a naive baseline"],
        ["Kind of crime", "Share of kinds with a village, earlier, mandal fallback"],
        ["Search", "SQLite FTS5 with BM25, plus Telugu name matching"],
        ["OCR", "RapidOCR on ONNX Runtime with PyMuPDF, offline"],
        ["Audit", "SHA-256 hash chain"],
        ["Access control", "A `case_scope` predicate in every query and every assistant tool"],
    ]),
]

# ===================== PART 3A: PART 3 IN PLAIN WORDS =====================
DIA = r"d:/CodingStuff/Offline/HKThone/AI-Enabled Unified FIR (u-FIR)/docs/diagrams"

CONTENT += [
    ("pagebreak", None),
    ("h1", "Part 3A — The same techniques, in plain words"),
    ("plain", "Part 3 gave the techniques their proper names, because a judge may ask for them. This part says the same four things the way you would say them out loud to someone who has never seen the system. Four ideas, four pictures. Full-size copies of each picture are in **docs/diagrams** as PNG, SVG and PDF — drop the SVG into PowerPoint if you want it to stay sharp when you scale it, and the PNG if the SVG gives you any trouble."),

    ("h2", "Idea 1 — How it knows two records are the same man"),
    ("image", (DIA + "/01_same_person.png", "Diagram 1 — the same person, found across three records")),
    ("p", "**The problem.** The same man is written down three different ways. Once in Telugu. Once in English with the family name first, the way people here actually say it. Once with just an initial. A computer comparing the strings letter by letter sees three strangers. A clerk reading all three sees one man."),
    ("p", "**What we do.** Three steps, in this order:"),
    ("numbered", [
        "**Put it all in one script.** The Telugu is turned into English letters by a table we wrote by hand for Telugu — not a general translator. \u0915\u0943 Then we soften the sounds that Telugu writers swap freely, so Ramana and Ramanaa and Ramanna all collapse to the same spelling.",
        "**Stop caring about word order.** We compare the set of name-words, not the sentence. Kolla Venkata Ramana and Ramana Kolla Venkata are the same set. An initial — K. V. — is allowed to stand for a whole word that starts with it.",
        "**Weigh the evidence instead of counting matches.** Every piece of agreement is worth a different amount. A matching phone number is strong. A matching father's name is strong. A matching village is weak, because a village has thousands of people. We add those weights up into one number: the probability that this is the same man.",
    ]),
    ("p", "**Then two lines decide what happens.** Above 0.97 the system merges them on its own. Below 0.60 it does nothing. In between it does not guess — it puts the pair in front of an officer and asks. That middle band is the point: the system is allowed to be unsure, and when it is unsure a human decides."),
    ("note", "\u201cIt is not fuzzy string matching. It is the same statistical method used for census record linkage, with the evidence weights fitted to your own register — and it is allowed to say \u2018I am not sure, you decide.\u2019\u201d"),
    ("p", "**And one guard.** If A looks like B, and B looks like C, a naive system would chain all three together and eventually merge half the district into one person. We refuse the merge unless the evidence holds for every pair directly. That one rule is what stops the register from quietly corrupting itself over a year."),
    ("warn", "**\u201cwhat if it merges two different men?\u201d** Answer: it only merges on its own above 0.97, every merge is written into the audit trail with the evidence that justified it, and a merge can be undone. Below that line a person decides, not the machine."),

    ("pagebreak", None),
    ("h2", "Idea 2 — The model cannot invent a section of law"),
    ("image", (DIA + "/02_cannot_invent_section.png", "Diagram 2 — a checked list first, station practice second, a model only third")),
    ("p", "**The fear in the room.** Everyone has now seen a chatbot state a fake case citation with complete confidence. In a charge sheet that is not an embarrassment, it is a collapsed prosecution. So the honest question a judge will ask is: what stops yours from doing that?"),
    ("p", "**The answer is that it is structurally unable to.** The suggestion is built in three stages, and the model only ever sees the third one:"),
    ("bullets", [
        "**A checked list, first.** 130 sections across five Acts — AP Excise Act 1968, AP Prohibition Act 1995, NDPS 1985, BNSS 2023, Cr.P.C. 1973 — each one read off India Code or the AP Gazette, with the link to the official text kept beside it. Where the law was genuinely unclear we wrote the question down rather than guess at it.",
        "**What this station actually did, second.** For this kind of offence, how often did earlier cases at this station carry each section? At Korukonda, 7-B r/w 8-B appears in 312 of 322 similar cases. 34(a) AP Excise in 4. 7-A r/w 8(e) in 1. That is a count from your own register, not an opinion.",
        "**Only then, a model.** And all it is permitted to do is re-order those same candidates and explain in plain words why each one fits. It cannot add a section that is not on the list, it cannot change a penalty, and it does not decide. The officer decides, and the officer's choice goes into the audit trail with their name on it.",
    ]),
    ("p", "**And it was measured on your own register.** On 837 cases it had never seen, the first suggestion was the section the officer actually used 86.1% of the time, and the section used was somewhere in the first three 98.2% of the time. Every case was judged using only the cases registered before it — never a later one."),
    ("note", "\u201cThe model is the last step, not the first, and the only thing it is allowed to do is re-order a list the rules already produced. It cannot name a section that is not on the verified list, because the list is the only thing it is given.\u201d"),
    ("p", "**A bonus nobody expected.** Because the counts are per station, the system also shows where stations disagree. Chintalapudi charges 7-A r/w 8(e) for the same offence most stations charge 7-B r/w 8-B. So a \u201cwrong\u201d suggestion is sometimes a station out of step with the rest of the district — which is worth knowing in itself, and is exactly the sort of thing a register of 5,098 cases can tell you and a human reading them one at a time cannot."),

    ("pagebreak", None),
    ("h2", "Idea 3 — How it was tested"),
    ("image", (DIA + "/03_how_it_was_tested.png", "Diagram 3 — the past teaches, the future marks the paper")),
    ("p", "**The cheat we refused.** The easy way to get an impressive number is to test a model on the same cases it learned from. It then scores beautifully and fails the moment it meets a real case. So we cut the register by date, not at random."),
    ("p", "The model learns only from January 2025 to June 2026. It is then marked on July to October 2026 — months it has never seen. Nothing it was allowed to learn from is ever scored."),
    ("p", "**And we never score against zero.** Every number is set against the simplest thing an officer would do anyway, because beating nothing proves nothing. The three results:"),
    ("table", [
        ["What it predicts", "Tested on", "Result", "Against the simple rule", "Verdict"],
        ["Which section to charge", "837 unseen cases", "86.1% first-time; 98.2% in the first three", "Far better than always charging the commonest section", "Clearly better"],
        ["What kind of crime to expect", "795 unseen cases", "54.6% right first time", "36.7% for the simple rule — almost 18 points", "Clearly better"],
        ["Which village, next month", "1,300 villages, 4 months", "43.3% of the top tenth had a case — 3.8× chance", "Better across the board, but the simple rule ties on the worst 20 villages", "Partly better"],
    ]),
    ("p", "**The right answers come out of your own records.** We do not need an answer key written by hand: a later case or a later arrest in the register is the answer. That is why the same test runs unchanged on real data, in your department, next month."),
    ("note", "\u201cFor the twenty worst villages, \u2018most cases in the last three months\u2019 does just as well as our model. That sentence is on the Evaluation page inside the product \u2014 not buried in an appendix. We publish the one we lose.\u201d"),
    ("warn", "**WATCH OUT \u2014 this is your strongest slide, so do not rush it.** Most teams in the room will show accuracy numbers with no baseline and no date split. Saying out loud which of your three results is only partly better is what makes the other two believable."),

    ("pagebreak", None),
    ("h2", "Idea 4 — What sits behind each part"),
    ("image", (DIA + "/04_what_sits_behind.png", "Diagram 4 — every capability, and the technique underneath it")),
    ("p", "**Use this one if a judge asks a broad question** \u2014 \u201cso what is actually under the hood?\u201d \u2014 or if you are short of time and want one slide that covers the whole system. Twelve capabilities, and the technique behind each, in one view."),
    ("p", "The point the picture makes without you having to say it: **no part of this is a black box.** Every answer traces back to a record, an Act, or a count. The risk scores print the three strongest reasons in words. The forecast prints its reasons rather than a score. The section suggestion prints the count it came from. A number on a screen that an officer cannot argue with is a number an officer will not use."),
    ("p", "And the line along the bottom is the one worth saying slowly: **all of it runs on one laptop, and no AI model has ever been switched on.** Everything measured above was produced by the rules and the statistics. When the department does permit a model, it may only re-order and explain what the rules have already found \u2014 and it can run on your own machines instead of anybody's cloud."),
    ("note", "\u201cThe AI is optional. The system works with it switched off, and every number we have shown you was produced with it switched off.\u201d"),

    ("h2", "If you remember only four sentences"),
    ("numbered", [
        "**On names:** it is statistical record linkage, not fuzzy matching, with weights fitted to your own register \u2014 and it is allowed to say \u2018I am not sure, you decide.\u2019",
        "**On law:** the model is the last step, not the first, and it cannot name a section that is not on the verified list of 130.",
        "**On testing:** nothing is scored on months it was allowed to learn from, and nothing is scored against zero \u2014 everything is set against the simplest rule an officer already uses.",
        "**On trust:** no part of it is a black box, it runs on one laptop, and the AI is optional \u2014 every number here was produced with it switched off.",
    ]),
]


# ===================== PART 4 =====================
CONTENT += [
    ("pagebreak", None),
    ("h1", "Part 4 \u2014 Why our model beats the alternatives"),

    ("h2", "4.0  First, define \u201cbetter\u201d \u2014 or you will lose this argument"),
    ("p", "Every team tomorrow will claim high accuracy. **Most will be quoting numbers from data they generated themselves, tested on data they also generated, with no baseline comparison.** Your advantage is not a bigger number. It is this:"),
    ("note", "\u201cEvery figure we show you was measured on your data, tested on months the model never saw, and compared against the simplest rule your officers already use. Where we beat that rule we say so. Where we do not, we say that too.\u201d"),
    ("p", "That sentence is the whole part. Everything below supports it."),

    ("h2", "4.1  The numbers on their data \u2014 the only ones that count"),
    ("h3", "(a)  The load \u2014 exact reconciliation"),
    ("table", [
        ["Check", "Their sheet", "We loaded", "Result"],
        ["Rows to cases", "5,098", "**5,098, none dropped**", "Match"],
        ["Stations", "14", "14, **every station's count matches**", "Match"],
        ["Litres", "7,61,169.946", "7,61,169.946", "Match"],
        ["Kilograms", "33,304.07", "33,304.07", "Match"],
        ["Vehicles", "230", "230", "Match"],
        ["\u201cNumbers\u201d column", "Total row says **2,366**", "Rows sum to **2,369.07**", "**Their sheet disagrees with itself**"],
    ]),
    ("p", "Also loaded: 2 districts, 14 stations, **52 mandals, 1,300 villages**, January 2025 to October 2026."),
    ("note", "**This table alone beats most teams.** They will demo a pretty interface on invented data. You reconciled to the rupee and found an arithmetic error in their own file."),

    ("h3", "(b)  Section suggestions \u2014 86.1% first time, 98.2% in three"),
    ("p", "Tested on **837 cases from July to October 2026**, each suggested using **only cases registered before it**. Zero cases had no earlier similar case to learn from."),
    ("table", [
        ["Kind of crime", "Cases", "First suggestion right", "In top 3"],
        ["Illicitly Distilled Liquor", "274", "**97.8%**", "98.9%"],
        ["Public Consumption", "86", "**98.8%**", "98.8%"],
        ["Duty Paid Liquor", "316", "82.3%", "97.2%"],
        ["Fermented Jaggery Wash", "151", "70.9%", "**100%**"],
        ["**Overall**", "**837**", "**86.1%**", "**98.2%**"],
    ]),

    ("h3", "(c)  Kind of crime to expect \u2014 clearly beats the baseline"),
    ("p", "Tested on **795 cases**, July to October 2026, each judged only from the months before it."),
    ("table", [
        ["Measure", "Village history (ours)", "Simple rule", "Gain"],
        ["First choice right", "**54.6%**", "36.7%", "**+17.9 points**"],
        ["In the first two", "**74.0%**", "69.6%", "+4.4 points"],
    ]),
    ("p", "Basis used: the village's last 12 months for **635** cases, the village's earlier cases for 38, the mandal for 122, and nothing available for just 2."),

    ("h3", "(d)  Village forecast \u2014 better ranking, but read 4.2"),
    ("table", [
        ["Measure", "Ours", "Simple rule"],
        ["AUC", "**0.80**", "0.70"],
        ["Top 10% of villages had a case", "**43.3%**", "37.3%"],
        ["Times better than chance", "**3.81x**", "3.28x"],
        ["Of the top 20 each month, how many had a case", "10.5", "**12.0 (we lose)**"],
    ]),
    ("p", "Trained on 15,600 village-months (July 2025 to June 2026), tested on **5,200 village-months it had never seen**. Base rate: only 11.4% of villages see a case in a month."),

    ("h2", "4.2  The three places you openly lose \u2014 and exactly how to say it"),
    ("warn", "**Do not hide these. Volunteer them.** A judge who finds a weakness you concealed stops believing everything else."),

    ("h3", "Weakness 1 \u2014 the forecast loses on the top 20"),
    ("p", "Our own result file literally records `\"model_beats_simple_rule\": false`."),
    ("note", "\u201cOur model ranks all 1,300 villages better \u2014 AUC 0.80 against 0.70. But if all you want is the worst 20 villages to raid next month, the simple rule \u2018most cases in the last three months\u2019 does as well or slightly better. So we show you both, and we would rather tell you that than sell you a model you do not need. With five years of data instead of 22 months, that changes.\u201d"),
    ("p", "That answer will land harder than any accuracy claim in the room."),

    ("h3", "Weakness 2 \u2014 rare case categories"),
    ("p", "The register has a long tail: 1,781 illicit-liquor cases, but **Duty Paid Beer 10 cases, Dry Ganja 5, A4 Double Door Exit 1**. On those, section suggestion fails: Duty Paid Beer (4 test cases) **0% first choice**, 75% in top three; A4 Shops unauthorised storage (1 test case) **0% and 0%** \u2014 the one total miss."),
    ("note", "\u201cWe are 97.8% on illicit liquor because you have 1,781 of them. We are 0% on \u2018A4 shop unauthorised storage\u2019 because there is exactly one in two years. No model learns from one example \u2014 that one needs a rule from your legal cell, not statistics. We can add it in an afternoon.\u201d"),

    ("h3", "Weakness 3 \u2014 mixed English-Telugu documents"),
    ("table", [
        ["Document language", "Accused found (recall)", "False positives"],
        ["English only", "**100%**", "none"],
        ["Telugu only", "100% \u2014 **but only 40 mentions tested**", "none"],
        ["**Mixed script**", "**88.4%**", "none"],
    ]),
    ("note", "\u201cPrecision is 100% throughout \u2014 we never invent a person. But on mixed English-Telugu records we miss about one accused in nine, and our Telugu-only test set was only 40 mentions, which is too small to claim anything. That is the single biggest reason we want the AI extractor switched on, and the first thing the pilot should measure on 300 hand-checked real documents.\u201d"),

    ("h2", "4.3  The 90% question \u2014 answer it this way"),
    ("p", "The website asked for more than 90% accuracy. Here is the complete, honest answer, for person risk on the held-out year:"),
    ("table", [
        ["Measure", "Value"],
        ["**Precision of the top-5% list**", "**93.1%** \u2014 meets the target"],
        ["AUC", "0.887"],
        ["Lift over random", "3.63x"],
        ["Plain accuracy", "83.2%"],
        ["Accuracy if you always say \u201cno\u201d", "**76.3%**"],
    ]),
    ("note", "\u201cOn the measure that matters operationally \u2014 of the 5% of people we flag as highest risk, how many were actually booked again \u2014 we are at 93.1%. Plain accuracy is 83.2%. But I would point out that a system which simply says \u2018no one will re-offend\u2019 scores 76.3% accuracy and is completely useless. That is why we report the precision of the ranked list and the gain over random selection alongside it. We are not going to quote you the flattering number without the context.\u201d"),
    ("warn", "**Be explicit:** that 93.1% is on the **sample data**, because their register masks the accused names. Say so before anyone asks."),

    ("h2", "4.4  The five structural advantages nobody can match in two weeks"),
    ("h3", "1.  Built against their actual formats \u2014 both batches"),
    ("p", "Twelve document types. The 4 December forms **and** the 10 December forms, which only arrived the day before the presentation. Most teams will still be demoing a generic FIR layout. You produce their typed FIR headed \u201cUnder Section 173 BNSS-2023\u201d, their Case Diary Part I, their remand report, their letter of advice and their destruction proposal \u2014 as Word files on their paper size and font."),
    ("h3", "2.  Their data loaded, reconciled and audited"),
    ("p", "Not \u201cwe could load your data\u201d. It is loaded, it matches to three decimal places, and **you found a discrepancy in their own total**."),
    ("h3", "3.  Telugu done properly"),
    ("p", "A purpose-built transliteration table, phonetic folding, and **intiperu-first name comparison** with weak-token weighting. Not Google Translate, and not an afterthought. Nobody else will have spent a day on the fact that \u201cVenkata Rao\u201d is a weak matching signal."),
    ("h3", "4.  Evaluation is a feature of the product, not a slide"),
    ("p", "There is an **Evaluation page inside the application**: backtests, baselines, the station-by-station load check, and the weaknesses \u2014 visible to the department, permanently. Including the sentence \u201cthese numbers flatter real performance\u201d."),
    ("h3", "5.  Zero cost, offline, with AI as a switch they control"),
    ("p", "It runs on one laptop. No internet is needed except for map tiles. No paid API call has ever been made. And when they ask about data sovereignty, you have `local` mode: **the same system, on their hardware, with one configuration change.**"),
    ("p", "**Plus:** server-side role scoping on every endpoint, a hash-chained audit trail, every extracted value traceable to its source quote, and 72 passing tests."),

    ("h2", "4.5  \u201cWhy not just\u2026\u201d \u2014 the four challenges"),
    ("h3", "\u201cWhy not just use Excel and pivot tables?\u201d"),
    ("p", "\u201cThat is what you do today, and it is why the Deputy Commissioner rings 14 stations for figures. Excel cannot generate the FIR, cannot tell you that \u2018K. V. Ramana\u2019 is the same man as \u2018Kolla Venkata Ramana\u2019, and cannot rank villages for next month. We match your Excel exactly \u2014 and then do the eleven things it cannot.\u201d"),
    ("h3", "\u201cIsn't this just a ChatGPT wrapper?\u201d"),
    ("p", "\u201cIt has never made a single call to any AI model. Everything you have seen is rules, statistics and gradient-boosted trees running locally. The language model is an optional upgrade with a spending cap \u2014 and even then it can only re-rank legal sections from a verified catalogue, never invent one.\u201d"),
    ("h3", "\u201cA large vendor would build this properly.\u201d"),
    ("p", "\u201cThey would take nine months and start by asking for your formats. We already have them, your data is loaded, and the counts reconcile. We are not proposing \u2014 we are showing you a working system built in under two weeks and tested 72 ways.\u201d"),
    ("h3", "\u201cShouldn't you wait for more data before predicting?\u201d"),
    ("p", "\u201cYou said it yourself: two years cannot predict much. We agree, and our test proves it \u2014 the forecast only partly beats a naive rule. So we are not selling you prophecy. We are giving you the kind of crime to expect, which does clearly beat the baseline at 54.6% against 36.7%, and a ranked list with its reasons shown. The prediction gets better with your data, not with our claims.\u201d"),

    ("h2", "4.6  The synthetic numbers \u2014 use them, but label them"),
    ("p", "These are from the sample data and **flatter real performance**. Lead with 4.1, then offer these as \u201cwhat the system can do once the records have names in them\u201d."),
    ("table", [
        ["What was measured", "Result"],
        ["Accused found in documents", "**98.6% found, zero false positives**"],
        ["Seizures and vehicles read", "98.3% and **100%**"],
        ["Links between records of the same person", "98.5% precision, 94.5% recall"],
        ["Repeat offenders identified", "**97.1%**"],
        ["Hidden criminal networks recovered", "**24 of 24** (mean overlap 0.82)"],
        ["Section suggestions (500 held-out cases)", "92.4% top-1, 99.0% in top three"],
        ["Person risk, top-5% list", "93.1% (AUC 0.89, 3.6x random)"],
        ["Outlet risk, top-5% list", "63% (AUC 0.74, 2.8x random)"],
        ["Village risk, top-5% list", "87% (AUC 0.70, 2.1x random)"],
    ]),
    ("note", "**The sentence that protects you:** \u201cThe data is realistic but synthetic, and the rule extractor is tuned to its writing styles. Real records will be messier. The pilot's first task is to repeat this evaluation on 300 hand-checked real documents.\u201d"),

    ("h2", "4.7  If you only remember one slide"),
    ("table", [
        ["Claim", "Evidence"],
        ["We loaded your register exactly", "5,098 = 5,098; litres, kg and vehicles all match; found your 2,366 against 2,369.07 error"],
        ["We suggest the right section", "**86.1% first time, 98.2% in three**, on 837 unseen cases"],
        ["We predict the kind of crime", "**54.6% against 36.7%** for the baseline, on 795 unseen cases"],
        ["We rank villages better", "AUC **0.80 against 0.70** \u2014 but the naive rule wins on the top 20, and we tell you"],
        ["We never invent a legal section", "The model can only re-rank a verified catalogue of 130 sections"],
        ["We never invent a person", "**100% precision** on extraction across every language mix"],
        ["We cost nothing to run", "Offline by default; zero paid API calls ever made"],
        ["We are honest", "The weaknesses are on a page inside the product"],
    ]),
]

# ===================== PART 5 =====================
CONTENT += [
    ("pagebreak", None),
    ("h1", "Part 5 \u2014 How it could be done better"),

    ("h2", "5.0  Framing \u2014 your gap list is a selling point, not a confession"),
    ("p", "The department said it will judge **\u201cwhether the system is robust, and whether it can be adapted to their needs\u201d**. A team that knows precisely what is missing, in what order, and what it costs, looks adaptable. A team that says \u201cit is all done\u201d looks like it has not tested anything."),
    ("note", "\u201cI will tell you exactly what this is not yet, because you will find out in week one of a pilot anyway, and I would rather you heard it from me now.\u201d"),
    ("warn", "**Do not change anything the night before.** Every number in this brief matches what is on the screen right now. A last-minute edit that breaks a page is a far bigger risk than any missing feature."),

    ("h2", "5.1  The real gaps, in the order that matters"),
    ("h3", "Tier 1 \u2014 blocks going live (must be done for a pilot)"),
    ("table", [
        ["Gap", "What is missing", "Honest cost"],
        ["**Digital signing**", "The FIR is locked and fingerprinted, then **printed and signed by hand** \u2014 yet they said \u201cno manual signing\u201d", "2 to 3 weeks once they name the method"],
        ["**Department sign-on**", "Demo accounts only. Needs their single sign-on (Keycloak or whatever they run)", "2 weeks"],
        ["**Encryption at rest and PostgreSQL row-level security**", "SQLite, unencrypted. Role scoping is enforced in the query layer, not the database", "3 weeks"],
        ["**Load test for 300 users and 200+ visits a day**", "Never tested. Runs on one laptop", "1 week"],
        ["**CERT-In security audit**", "Not done. Likely mandatory before real personal data is loaded", "Their timeline, not ours"],
    ]),
    ("h3", "Tier 2 \u2014 the AI has never actually run"),
    ("p", "**This is the single biggest honest gap, and it is deliberate.** The language-model paths for extraction, summaries, charge-sheet narrative and free-text or Telugu assistant questions are **built, tested with a stand-in model, and never executed against a real one.**"),
    ("note", "\u201cSwitching it on costs under a dollar and takes ten minutes. We did not, because the first run should be on your records with your permission \u2014 not on our laptop to make a demo look better.\u201d"),
    ("h3", "Tier 3 \u2014 capability gaps with a clear fix"),
    ("table", [
        ["Gap", "Fix"],
        ["**The offline reader reads printed English only**", "Handwriting and Telugu are read by the AI model (cloud, about 10 cents a page; tried only on made-up pages). If cloud is not permitted, **Bhashini** (Government of India) is the on-premises choice"],
        ["**No semantic search**", "Keyword and Telugu name matching today. **BGE-M3 embeddings** is the planned addition"],
        ["**Telugu interface strings unreviewed**", "Needs a native speaker; the newest screens (Register, Reports, Villages) are English only"],
        ["**Arrest Card and Special Report in our layout**", "We just need their two formats"],
        ["**Legal catalogue unreviewed**", "130 sections need their legal cell to sign off; the open question is the **notified quantity for AP Excise Act s.34(a)** penalty tiers"],
        ["**Not connected to their other systems**", "The API exists; nothing is wired to it. Nobody has told us which system holds cases today"],
    ]),

    ("h2", "5.2  Model improvements \u2014 what more data actually unlocks"),
    ("p", "Be precise about this; a vague \u201cmore data means better AI\u201d is the weakest thing you could say."),
    ("table", [
        ["Give us", "And this improves"],
        ["**Names, fathers' names, ages** (unmasked, or even a subset)", "Repeat offenders, networks and person risk become available **on their own data** \u2014 today they exist only on the sample"],
        ["**Actual documents** (even 20 to 50 filled examples)", "The extraction accuracy figure becomes real instead of synthetic. **This is the top ask.**"],
        ["**3 to 5 years instead of 22 months**", "The forecast stops being marginal. Seasonality (festivals, harvest) becomes learnable \u2014 today we explicitly refuse to claim it"],
        ["**Post-registration history** (arrests, charge sheets, confiscation, auction)", "Pendency analytics, work-waiting lists, and time-to-charge-sheet measures"],
        ["**Licensed outlet list and decoy check results**", "Outlet risk on real data \u2014 today 63% top-5%, the weakest of the three models"],
        ["**All 208 stations, not 14**", "Station-practice comparison becomes a genuine statewide governance tool"],
    ]),
    ("note", "\u201cOur forecast is weak because you gave us 22 months of 14 stations. That is not a criticism \u2014 it is what you had. Give us five years of 208 stations and the same code gets materially better without us changing a line.\u201d"),

    ("h2", "5.3  Free value you can hand them \u2014 data-quality findings"),
    ("p", "You found real problems **in their register**. Offer this as a deliverable, not a complaint."),
    ("table", [
        ["Finding", "Count", "Why it matters"],
        ["Sheet's own total disagrees with its rows", "2,366 against **2,369.07**", "Their review-meeting figures are wrong somewhere"],
        ["**Cases naming no accused at all**", "**390**", "Unknown-accused cases, or lost in masking? Either way it is 7.6% of the register"],
        ["**Cases with no village recorded**", "**338**", "Cannot be mapped, forecast, or assigned to a mandal"],
        ["**Cases sharing one map point outside both districts**", "**38**", "Bad coordinates \u2014 a data-entry default nobody fixed"],
        ["One masked label across unrelated cases", "e.g. \u201cTest Accused-1281\u201d", "A masking artefact, or a genuine repeat offender?"],
        ["**Stations charge the same offence differently**", "Chintalapudi `7-A r/w 8(e)` against most stations' `7-B r/w 8-B`", "A real inconsistency in charging practice across the department"],
    ]),
    ("note", "\u201cShould the portal require a village at entry? Because 338 of your cases do not have one, and those cases can never appear on your hotspot map.\u201d That question makes you the consultant in the room, not a vendor showing screens."),

    ("h2", "5.4  Product features deliberately deferred"),
    ("p", "From an outside review, in the reviewer's order of usefulness \u2014 these are your \u201cwhat is next\u201d answers:"),
    ("numbered", [
        "**A station \u201cwork waiting\u201d list** \u2014 lab report pending, charge sheet pending, per station. The most useful-sounding thing an SHO would actually open daily.",
        "**Amendment of a finalised FIR** \u2014 today finalise is final. Real life needs a recorded, audited amendment rather than an edit.",
        "**More assistant question types** \u2014 \u201cpending over 30 days\u201d, \u201cthis month against last month\u201d.",
        "**A data-quality screen** \u2014 surfacing section 5.3 live instead of in a document.",
    ]),

    ("h2", "5.5  What you need from them \u2014 ask these four first"),
    ("p", "Each one **blocks** something they asked for. Lead with them if time is short."),
    ("numbered", [
        "**Digital signature** \u2014 which method (Aadhaar e-Sign, DSC token, other), and who signs? *Blocks \u201cno manual signing\u201d.*",
        "**Cloud AI permission** \u2014 may a cloud model see real records, or must everything run on department machines? *Blocks the entire AI layer.*",
        "**The two missing formats** \u2014 Arrest Card and Special Report. *Blocks two of the twelve documents.*",
        "**BNSS or Cr.P.C.?** \u2014 their remand report and charge sheet still cite Cr.P.C. 50(A) and 41(A). *Blocks the legal correctness of two documents.*",
    ]),
    ("p", "Then: **which review-meeting queries do you need?** and **can we have data with names?**"),

    ("h2", "5.6  The pilot plan \u2014 have this ready as a number"),
    ("table", [
        ["Phase", "Weeks", "What happens"],
        ["**0 \u2014 Answers**", "1", "The four blocking questions above; their two formats; a sample of real documents"],
        ["**1 \u2014 Honest re-measurement**", "2 to 3", "Repeat every accuracy test on **300+ hand-checked real documents**. Compare rule against AI extraction. Publish the real numbers, including where they are worse."],
        ["**2 \u2014 Hardening**", "3 to 6", "PostgreSQL with row-level security, their single sign-on, encryption at rest, load test at 300 users, digital signing"],
        ["**3 \u2014 On-premises AI**", "5 to 7", "vLLM on their GPU server if cloud is not permitted; Bhashini for Telugu and handwritten OCR"],
        ["**4 \u2014 Pilot in 3 districts**", "8 to 12", "Real SHOs entering real cases; weekly accuracy review; the data-quality screen live"],
        ["**5 \u2014 Decide**", "13", "Scale to 208 stations, or stop. On measured evidence, not a demo."],
    ]),
    ("p", "**Roughly 90 days to a real pilot in three districts**, with a measurement gate at week 3 that could legitimately kill it."),

    ("h2", "5.7  \u201cWhat would you do with more time?\u201d \u2014 the one-line answer"),
    ("note", "\u201cThree things, in order. One: run the AI extractor on real documents, because every extraction number we have is from synthetic data and I do not fully trust it. Two: get names in the data, because repeat offenders and networks are the capability your officers would use most and we can only show them on invented people. Three: the forecast needs five years, not 22 months \u2014 and until it has them, I would ship the simple rule alongside it and let the officer see both.\u201d"),
    ("p", "That answer demonstrates judgement about **what not to build**, which is rarer and more valuable than enthusiasm."),

    ("h2", "5.8  The closing line for this section"),
    ("note", "\u201cNothing on our gap list is a research problem. Every item is engineering with a known cost, or a question only you can answer. That is the difference between a prototype that becomes a system and a demo that stays a demo.\u201d"),
]

# ===================== PART 6 =====================
CONTENT += [
    ("pagebreak", None),
    ("h1", "Part 6 \u2014 The dashboard, screen by screen"),

    ("h2", "6.0  How the app is laid out"),
    ("p", "A left sidebar in three groups. **The sidebar changes depending on who logs in and which dataset they are in** \u2014 that is not a bug, it is the role scoping doing its job."),
    ("table", [
        ["Group", "Screens", "Who sees them"],
        ["(top)", "Dashboard, Register a case, Cases, Search, Reports, Read an FIR, Case papers", "Register: SHO and District only. Reports, Read an FIR and Case papers: not the constable."],
        ["Intelligence", "Villages & forecast, Hotspot map, Networks, Risk, Assistant", "**Networks and Risk appear on sample data only.**"],
        ["Governance", "Review, Audit trail, Evaluation", "Review: sample data only. Audit trail: Commissioner only."],
    ]),

    ("h2", "6.1  Sign-in screen"),
    ("bullets", [
        "**Department test data** \u2014 their 5,098 cases. Use this for everything except repeat offenders.",
        "**Sample data (made up)** \u2014 the synthetic world.",
    ]),
    ("note", "\u201cBefore anything else: there are two sets of data here and they never mix. Every account belongs to one of them.\u201d"),

    ("h2", "6.2  Dashboard \u2014 what is actually on it"),
    ("p", "Signed in as **SHO, Korukonda**. Verified live on 10 December:"),
    ("table", [
        ["Tile", "Value", "What to say"],
        ["**Cases (all time)**", "**710**", "\u201cThis station's cases, loaded exactly as you gave them.\u201d"],
        ["**Last 90 days**", "**90** (previous 90 days: 79)", "\u201cUp from 79 \u2014 activity is rising at this station.\u201d"],
        ["**Accused entries**", "**694**", "469 arrested, **225 still to be arrested**"],
        ["Under investigation", "0", "Their register holds no post-FIR history"],
        ["Entered in u-FIR", "1 draft", "The leftover case 5076 from 9 December"],
    ]),
    ("p", "Plus four panels: **Cases by offence**, **Cases per month**, **Hotspots** (Gadarada 11, Burugupudi 11, Butchempeta 8, Kanupuru 8) and **Recent cases**. The header also reads **\u201cas of 1 November 2026\u201d**, because their register ends 31 October 2026."),
    ("h3", "The most important thing on this screen"),
    ("warn", "**Three tiles read ZERO on the department login: People on record 0, Repeat offenders 0, Networks 0.** If you do not explain this, it looks broken."),
    ("note", "\u201cYou will notice repeat offenders and networks read zero. That is not a failure \u2014 it is your masking. Your register names every accused \u2018Test Accused-N\u2019 with no father's name or age, so there is no mathematical way to tell one person from another. I will show you those capabilities on the sample data at the end, and the moment you give us names they work on yours.\u201d"),
    ("p", "**Say it while pointing at the zeros.** Volunteering it turns your biggest visible weakness into proof that you understand their data."),

    ("h2", "6.3  Register a case"),
    ("p", "The core screen. The left side is the entry form; the right side is **\u201cSections of law\u201d**."),
    ("bullets", [
        "**\u201cFill a sample case\u201d** fills everything from the station's own history.",
        "A yellow note warns that the case and all its documents will be marked **Sample**.",
        "**Sections of law** shows the suggestion with **two bars**: how often this station charged it, and how often all stations did. For example 7-B r/w 8-B, used in 312 of 322 earlier cases at this station (97%) and 73% across all stations.",
        "The officer can accept it, pick another, or type their own.",
        "Optional sections expand for the typed FIR form's extra particulars (date of birth, caste, door number, PIN, container, sample in ml, vehicle colour, owner and value, witnesses, reason for delay).",
        "It ends with **\u201cSave and generate the FIR and documents\u201d**.",
    ]),
    ("note", "\u201cThe suggestion is not a guess from a language model. It is your own charging practice at this station, counted.\u201d"),

    ("h2", "6.4  The case page \u2014 where the value lands"),
    ("p", "Sections: **Details**, **Documents**, **After registration** and **Ask about this case**, plus **Scanned paper** or **Case papers** if the case came from either, and **Network** on sample data."),
    ("table", [
        ["Area", "What is there"],
        ["**Details**", "Accused (arrested or to be arrested), seizures, vehicle, place, dates, **Sections as charged**, **Detected by**, what happened"],
        ["**Documents**", "The document picker with all 11 or 12 papers. **Print** and **Word file** buttons on each"],
        ["**Edit the entry**", "Available until finalised; then **\u201cSave changes and redo the documents\u201d**"],
        ["**Finalise the FIR**", "Locks it. The Edit button **disappears** and a green \u201cFIR finalised\u201d note appears"],
        ["**After registration**", "Record a later arrest, charge sheet, confiscation or auction"],
        ["**Ask about this case**", "The Assistant scoped to this one case"],
    ]),
    ("p", "**Two things to point at deliberately:** on **Special report** or **Arrest card**, the **orange box** saying the layout is not yet the department's; and the **Official source** links on sections, which go straight to India Code."),

    ("h2", "6.5  Cases and Search"),
    ("bullets", [
        "**Cases** \u2014 the list, with whole rows clickable.",
        "**Search** \u2014 one box for everything: case text (SQLite FTS5 and BM25 with highlighted snippets), people in any spelling or script, vehicle numbers and phones. Every result is pre-filtered to what that officer may see.",
    ]),
    ("p", "On sample data, searching `AP39WY0326` (a vehicle) or a misspelled name is the impressive demonstration. On department data, search is text-only, because there are no documents."),

    ("h2", "6.6  Reports \u2014 the screen the Deputy Commissioner actually wants"),
    ("numbered", [
        "**Counts** \u2014 a \u201cCases by\u201d dropdown: station, district, Act, section, kind of crime, month, year, mandal, village. A **chart above the table** with its own menu: cases, litres, kilograms, accused, still to be arrested, vehicles. **CSV download.**",
        "**Accused still to be arrested** \u2014 225, oldest first.",
        "**Follow-up** \u2014 post-registration events.",
        "**Destruction proposal** \u2014 pick a station, period and material, and get their format. Korukonda, January 2026, illicit liquor = 16 cases, 186 litres.",
    ]),
    ("p", "**The critical line here:** there is a **checkbox** controlling whether cases entered in u-FIR are included. It is unticked by default, which is why the station total stays **710** and the department total stays **5,098** even after you register a demonstration case."),
    ("note", "\u201cThis is the screen that replaces ringing fourteen stations.\u201d"),
    ("warn", "**Do not type sample figures into the destruction proposal before the demo \u2014 they are saved.**"),

    ("h2", "6.7  Read an FIR"),
    ("p", "Paste an FIR's text, or use **\u201cUse a sample scan\u201d** or upload a photo or PDF. It is read offline in about 3 to 4 seconds a page, shows what it understood with a confidence figure, then **\u201cStart a case from this\u201d** pre-fills the Register form with a **yellow \u201ccheck every field\u201d box**. Nothing is saved unless you save it."),
    ("warn", "The first scan after starting the server takes a few extra seconds while the reader loads. **Mention that before it happens, not after.**"),

    ("h2", "6.8  Case papers to brief \u2014 your best screen"),
    ("p", "Click **\u201cUse the sample case folder (7 made-up papers)\u201d** and wait about 6 seconds. You get the case in one paragraph; every fact with the paper it came from; who is who (A1 arrested, A2 to be arrested, complainant, two mediators); a timeline from 06:15 on 5 November through to the chemical examiner's report on 20 November; **\u201cNeeds attention\u201d**, where the mediator's statement says **25 L** and every other paper says **30 L**; and what is missing for a charge sheet \u2014 the remand report, the second mediator's statement and the vehicle owner's papers."),
    ("p", "The seven papers are deliberately mixed formats: two scans, two PDFs, two Word files and one Excel. There is a greyed **\u201cWrite it with AI\u201d** button \u2014 point at it: \u201coff, because we have not asked your permission.\u201d"),

    ("h2", "6.9  Villages & forecast, and a village page"),
    ("bullets", [
        "The list ranks villages by next month's chance, with the reasons and the kind of crime expected.",
        "**Gadarada** (the demo village): 32 cases, about 11,963 litres, 20 accused of whom 6 are still to be arrested, a **78% chance** of a case in November 2026, and most likely **Fermented Jaggery Wash at 70%** from its 23 cases in the last year.",
        "The page **states that 22 months cannot confirm a seasonal pattern.** Point at that sentence.",
    ]),

    ("h2", "6.10  Hotspot map"),
    ("p", "A toggle between **\u201cCases so far\u201d** and **\u201cNext month's forecast\u201d**. In forecast mode villages are coloured **High, Medium or Low**, and the band is said in words as well as colour \u2014 an accessibility decision. Click a circle for the chance, the kind of crime to expect and a link."),
    ("warn", "**The map needs internet for OpenStreetMap tiles.** If you see grey squares you are offline: say \u201cthe map background needs internet, everything else is local\u201d and carry on."),

    ("h2", "6.11  Networks, Risk and the Person page \u2014 sample data only"),
    ("warn", "**These three nav items do not exist on the department login.** Do not go looking for them and find them missing on stage."),
    ("bullets", [
        "**Networks** \u2014 communities with the bridging figures highlighted; 24 of 24 recovered in testing.",
        "**Risk** \u2014 ranked people, outlets and villages, each with its top three reasons.",
        "**Person page** \u2014 the showpiece: **\u201cSame person, written differently\u201d** (Kurra Ramesh across 16 cases under different spellings), plus **Connections** and a risk score with reasons.",
    ]),

    ("h2", "6.12  Assistant"),
    ("p", "Every answer carries a line saying **\u201cAnswered by fixed rules (no AI)\u201d** plus the steps taken. The header chip reads **\u201cAI: off (fixed rules)\u201d**. Reliable questions on Korukonda: `Tell me about case 3374/2025`; `What is the punishment under section 8-B?`; `How many cases under section 7-B in 2026?` (246); `Compare October 2026 with October 2025` (33 against 13, 154% more); `Accused waiting more than 180 days` (152 of 225, longest 662 days)."),
    ("h3", "Two deliberate behaviours worth showing"),
    ("bullets", [
        "`How many cases at Rajamahendravaram?` **asks back**: North or South? *It never guesses.*",
        "`How many cases at Xyzpuram?` answers \u201cI do not recognise \u2018xyzpuram\u2019\u201d \u2014 **it never falls back to the overall total.**",
    ]),
    ("note", "That second one is the single best trust demonstration in the product. Most chatbots would confidently return 5,098."),

    ("h2", "6.13  Governance screens"),
    ("bullets", [
        "**Review** (sample only) \u2014 the uncertain identity matches queued for an officer, between 0.60 and 0.97 probability.",
        "**Audit trail** (Commissioner only) \u2014 every action including every Assistant question, with chain verification. Say **detects**, not prevents.",
        "**Evaluation** \u2014 the honest page: the load check, section suggestions, the forecast *including where the simple rule wins*, and kind-of-crime. **Leave this on screen while you answer questions.**",
    ]),

    ("h2", "6.14  Role scoping \u2014 what each login sees"),
    ("table", [
        ["Screen", "Constable", "SHO", "District", "Commissioner"],
        ["Dashboard, Cases, Search, Villages, Map, Assistant, Evaluation", "Yes", "Yes", "Yes", "Yes"],
        ["**Reports**", "No", "Yes", "Yes", "Yes"],
        ["**Register a case**", "No", "Yes", "Yes", "**No**"],
        ["Read an FIR, Case papers", "No", "Yes", "Yes", "Yes"],
        ["Risk (sample only)", "No", "Yes", "Yes", "Yes"],
        ["Review (sample only)", "No", "Yes", "Yes", "Yes"],
        ["**Audit trail**", "No", "No", "No", "Yes"],
        ["Phone numbers", "**masked**", "visible", "visible", "visible"],
        ["Scope", "own station", "own station", "district", "all districts"],
    ]),
    ("p", "**Note that the Commissioner cannot register a case** \u2014 head office does not file FIRs. That detail shows you modelled the department, not just \u201cadmin sees everything\u201d. A ten-second constable login proves the whole security story."),

    ("h2", "6.15  Do not touch these"),
    ("numbered", [
        "**Case 5076/2026** \u2014 it sits at the top of \u201cRecent cases\u201d on the dashboard. Its charge sheet is the stale provisional layout. **Do not click it.**",
        "**Destruction proposal figures** \u2014 they save.",
        "**Do not re-run `ufir all`** \u2014 it would regenerate the evaluation numbers quoted in this brief.",
        "**Each rehearsal of the register flow adds a case** \u2014 5077, then 5078. That is expected; just read out whatever number appears.",
    ]),
]

# ===================== PART 7 =====================
CONTENT += [
    ("pagebreak", None),
    ("h1", "Part 7 \u2014 The 10-minute demo script"),

    ("h2", "7.0  The shape"),
    ("table", [
        ["Part", "What", "Time", "Clock at end"],
        ["1", "Enter a case, FIR at a click, edit, case diary, charge sheet", "4:15", "**4:15**"],
        ["2", "Review-meeting counts", "1:30", "**5:45**"],
        ["3", "Ask the Assistant", "2:00", "**7:45**"],
        ["4", "Village forecast and Evaluation", "1:15", "**9:00**"],
        ["5", "What the test data cannot show", "1:00", "**10:00**"],
    ]),
    ("p", "**Part 1 is non-negotiable** \u2014 it is literally the journey the Deputy Commissioner described as a good demo. If you are running late, cut Part 5 and say one sentence instead."),

    ("h2", "7.1  Before you start \u2014 a two-minute checklist"),
    ("bullets", [
        "Server running, then open **http://127.0.0.1:8000**",
        "The header chip reads **\u201cAI: off (fixed rules)\u201d**",
        "Internet on, if you want map tiles",
        "**Run one scan once before the demo** so the OCR reader is warm (only if you are showing 7.7b)",
        "Rehearse Part 1 **twice with a timer**",
        "Have the **Evaluation** page open in a second tab",
        "Know your crime number: first run **5077**, after a rehearsal **5078**. Read out whatever appears.",
    ]),

    ("h2", "7.2  Part 1 \u2014 The journey (4 min 15 s)"),
    ("p", "Sign in: **Department test data, SHO, Korukonda** (`sho_eg02`). **Open with:** \u201cThis is the journey you described in the call: enter the details, the FIR at a click, edit it, then the case diary and the charge sheet.\u201d"),
    ("table", [
        ["#", "Screen", "Do", "Say"],
        ["**1**", "Dashboard", "Point at **710 / 694 / 225**", "\u201cYour test data for Korukonda, loaded as given. The officer sees only their own station.\u201d"],
        ["**1a**", "Dashboard", "**Point at the three zeros**", "\u201cRepeat offenders and networks read zero because your register masks the names. No father's name, no age, so there is no way to tell one accused from another. I will show you those on sample data at the end.\u201d"],
        ["**2**", "Register a case", "Click **Register a case**, then **Fill a sample case**", "\u201cThe SHO enters the case once. For the demo I fill made-up values, and the system marks it Sample so it is never counted with your register.\u201d"],
        ["**3**", "Same form, right side", "Point at the suggestion and its two bars", "\u201cFor illicitly distilled liquor this station charged 7-B read with 8-B in 312 of 322 earlier cases. That comes from your own register, not from a language model.\u201d"],
        ["**4**", "Same form", "Click **Save and generate the FIR and documents**", "\u201cThe crime number is the station's next number, 5077. Nothing was typed twice.\u201d"],
        ["**5**", "Case page, **FIR**", "Point at the name, father's name, place, **06:30 hrs**", "\u201cWhat the SHO typed is on the FIR, in the format you sent us. Blanks are what the officer still writes; square brackets are notes to the officer.\u201d"],
        ["**5a**", "Documents list", "Read out the papers. Open **Special report**, point at the **orange box**. One sentence only.", "\u201cEleven papers from one entry. Two have no format from you yet, the Special Report and the Arrest Card, and the orange box says they are in our layout.\u201d"],
        ["**5b**", "Case page", "**Edit the entry**, change occurrence time to **07:45 hrs**, **Save changes and redo the documents**", "\u201cSuppose the SHO typed the time wrong. Until the FIR is finalised, anything can be changed.\u201d"],
        ["**5c**", "Documents, **FIR**", "Point at **07:45 hrs**", "\u201cThe FIR and every other paper were redone from the corrected entry. A paper the officer corrected by hand is kept, not overwritten.\u201d"],
        ["**5d**", "Documents, **Case diary Part I**", "Select it", "\u201cThe first case diary came with the FIR, in your Case Diary Part I format.\u201d"],
        ["**5e**", "Documents, **Charge sheet**", "**Generate**, then **Word file**, then open the download", "\u201cYour format, with the accused, seizures, witnesses and material objects from the case, filled by fixed rules. Nothing invented. Every paper is also a Word file on your paper size and font.\u201d"],
        ["**6**", "Case page", "**Finalise the FIR**, OK. Point at the green note and the vanished Edit button", "\u201cNow it is locked. The lock and a fingerprint of the FIR text go into the audit trail.\u201d"],
        ["**7**", "After registration", "**Accused arrested**, pick A2, **Record**", "\u201cA2 escaped. When he is arrested later, the officer records it here. The same place takes the charge sheet, confiscation and auction.\u201d"],
    ]),
    ("warn", "**Never open case 5076** from Recent cases. Its charge sheet is the stale provisional layout."),

    ("h2", "7.3  Part 2 \u2014 Review-meeting counts (1 min 30 s)"),
    ("table", [
        ["#", "Screen", "Do", "Say"],
        ["**8**", "Reports", "\u201cCases by\u201d to **Section**, then to **Month** and point at the chart", "\u201c607 cases under 7-B at this station. The total stays 710: cases entered in u-FIR are kept apart unless you tick this box, so the figures match your register.\u201d"],
        ["**9**", "Reports, tab 2", "**Accused still to be arrested**", "\u201c225 accused, oldest first. The one we just arrested is no longer on this list.\u201d"],
        ["**10**", "Reports, tab 4", "**Destruction proposal**, 1 to 31 January 2026", "\u201cOne proposal to the Deputy Commissioner for all the cases of the period, in your format: 16 cases, 186 litres.\u201d"],
    ]),
    ("note", "\u201cThis is the screen that replaces ringing fourteen stations before a review meeting.\u201d"),

    ("h2", "7.4  Part 3 \u2014 Ask the Assistant (2 min)"),
    ("p", "**Open with:** \u201cToday this runs on fixed rules, not AI. It says so under every answer. With a model switched on it takes any question, in Telugu too, and the figures still come from the same records.\u201d"),
    ("table", [
        ["#", "Question", "Answer"],
        ["**11**", "`Tell me about case 3374/2025`", "Korukonda, 01-01-2025, 7-B r/w 8-A, nobody named, 400 L of ID liquor"],
        ["**12**", "`What is the punishment under section 8-B?`", "1 to 8 years, fine of at least Rs 2 lakh (Rs 5 lakh for a second offence); 396 cases here; **link to the official text**; a note that their legal cell has not reviewed the list"],
        ["**13**", "`How many cases under section 7-B in 2026?`", "**246**, with \u201cHow this was worked out\u201d"],
        ["**14**", "`Compare October 2026 with October 2025`", "33 against 13, **154% more**"],
        ["**15**", "`Accused waiting more than 180 days for arrest`", "152 of 225, longest **662 days**"],
    ]),
    ("h3", "Then the trust move \u2014 do this, it is your best 15 seconds"),
    ("table", [
        ["Do", "Say"],
        ["Type `How many cases at Rajamahendravaram?`", "\u201cIt asks back, North or South. It never guesses.\u201d"],
        ["Type `How many cases at Xyzpuram?`", "\u201cAnd it refuses. Most systems would confidently hand you the 5,098 total. Ours says it does not recognise the place.\u201d"],
    ]),

    ("h2", "7.5  Part 4 \u2014 Forecast and Evaluation (1 min 15 s)"),
    ("table", [
        ["#", "Screen", "Say"],
        ["**16**", "Villages & forecast, then **Gadarada**", "\u201c32 cases, nearly 12,000 litres, 6 accused still to be arrested. A 78% chance of at least one case in November 2026, with the reasons listed. If a case happens it is most likely fermented jaggery wash, 70%, from its 23 cases last year. With 22 months we cannot confirm a seasonal pattern, and the page says so.\u201d"],
        ["**16a**", "Hotspot map, **Next month's forecast**, click Gadarada", "\u201cThe same forecast on the map. Each circle says what kind of crime to expect.\u201d"],
        ["**17**", "**Evaluation** \u2014 leave this on screen", "\u201cWe tested ourselves on your data. The load matches your sheet. Section suggestions: right first time in 86%, within three in 98%. The forecast is 3.8 times better than chance, but a simple rule does as well for the top 20 villages, and we show that openly. Kind of crime: right first time 55% against 37%.\u201d"],
    ]),
    ("note", "**Leaving the Evaluation page up while you take questions is a deliberate move.** It signals you have nothing to hide."),

    ("h2", "7.6  Part 5 \u2014 What the test data cannot show (1 min)"),
    ("p", "Sign out, then **Sample data, SHO, Palasa** (`sho_skl01`)."),
    ("table", [
        ["#", "Screen", "Do", "Say"],
        ["**18**", "Search", "`89/2026`, open the case", "\u201cYour test data masks names, so it cannot show repeat offenders. This made-up data shows what the system does once real names exist.\u201d"],
        ["**19**", "Person, **Kurra Ramesh**", "Click the accused", "\u201cOne man, written many ways across 16 cases, recognised as one person. His network and his risk score, each with reasons.\u201d"],
        ["**20**", "Audit trail (if time)", "Sign in as Commissioner in the Sample box", "\u201cEvery action recorded, including every question asked of the Assistant. A change to any entry shows up when the chain is checked.\u201d"],
    ]),

    ("h2", "7.7  Optional inserts \u2014 only if you have time"),
    ("h3", "a)  Case papers to brief (+1 min) \u2014 your strongest feature"),
    ("p", "If you have eleven minutes rather than ten, **insert this instead of Part 5**: Case papers, then **Use the sample case folder (7 made-up papers)**, wait about 6 seconds, point at the brief and then **Needs attention**."),
    ("note", "\u201cIt reads all seven together. Here is the case in a paragraph, who is who, and a timeline. And it checks the papers against each other \u2014 the mediator says 25 litres where every other paper says 30. The remand report, the second mediator's statement and the vehicle owner's papers are not in the folder. That is what a charge sheet gets returned for.\u201d"),
    ("h3", "b)  Scan to case (+1 min)"),
    ("p", "Read an FIR, then **Use a sample scan**, then **Start a case from this**. Warm the reader up beforehand."),
    ("h3", "c)  The constable (+10 s)"),
    ("p", "Sign in as `pc_eg02`: \u201cSame station, but no Reports, no Register, no Risk, and phone numbers masked. Checked on the server, not hidden in the screen.\u201d"),

    ("h2", "7.8  If something goes wrong"),
    ("table", [
        ["Problem", "What to say and do"],
        ["Map shows grey squares", "\u201cThe map background needs internet; everything else is local.\u201d Carry on."],
        ["First scan is slow", "\u201cThe reader is loading \u2014 this happens once per start.\u201d"],
        ["A number differs from this brief", "**Read out what is on the screen.** Rehearsals add cases; the brief is not the authority, the screen is."],
        ["Something genuinely breaks", "\u201cThat is a prototype on a laptop \u2014 let me show you the same thing another way.\u201d Then use the Assistant or Reports to produce the same figure. **Never apologise twice.**"],
        ["They ask for something you do not have", "\u201cNot built. It is on our list and I know roughly what it costs.\u201d Then use Part 5 of this brief."],
    ]),

    ("h2", "7.9  Your opening and closing"),
    ("h3", "Opening (20 seconds, learn it by heart)"),
    ("note", "\u201cYou asked for a portal where an officer enters a case once and the FIR plus every accompanying document comes out in your format; a database your review meetings can trust; and a forecast of where to send your force next month. All three are working, on your own 5,098 cases, on this laptop, with no AI model running and nothing sent to the internet. Let me show you the journey you described.\u201d"),
    ("h3", "Closing (20 seconds)"),
    ("note", "\u201cEverything you have seen ran offline and free. Your register reconciles exactly \u2014 and we found that your own sheet's total disagrees with its rows, which you may want to look at. What we need from you is four answers: how the FIR should be signed, whether a cloud AI model may see real records, your Arrest Card and Special Report formats, and whether to cite BNSS or the old Cr.P.C. With those, this is about ninety days from a pilot in three districts.\u201d"),
    ("p", "That closing does three things: it proves you did the work, hands them a finding, and ends with **their** action rather than your pitch."),
]

# ===================== PART 8 =====================
CONTENT += [
    ("pagebreak", None),
    ("h1", "Part 8 \u2014 The hard questions"),
    ("p", "Answers short enough to say out loud. **Only the facts here are verified \u2014 the tone is yours to adjust.**"),

    ("h2", "A.  Trust and AI"),
    ("table", [
        ["Question", "Answer"],
        ["**\u201cIs this AI?\u201d**", "\u201cToday, no AI model is running at all. The Assistant, the suggestions and the documents run on fixed rules and your own register, on this laptop, free. The AI mode is built and tested with a stand-in model, and switches on in five minutes with a cap that stops it at one dollar. We have not switched it on because it would send your records to a cloud service, and we want your permission first.\u201d"],
        ["**\u201cDoes AI write the charge sheet?\u201d**", "\u201cNo. It is your format with the case's own details placed in it by fixed rules, so nothing is invented. An AI model can draft the single paragraph describing what happened, for the officer to edit \u2014 that is built, with every figure checked against the entry, and it is switched off.\u201d"],
        ["**\u201cWhat if the AI hallucinates a legal section?\u201d**", "\u201cIt cannot. The model is only allowed to re-rank and explain sections from a verified catalogue of 130 read from India Code and the AP Gazette. It has no mechanism to introduce a section that is not in that list.\u201d"],
        ["**\u201cHow do we know the extracted details are right?\u201d**", "\u201cEvery value links back to the exact place in the original text. Click it and the source quote highlights. And an officer confirms before anything is finalised.\u201d"],
        ["**\u201cCan the audit trail be altered?\u201d**", "\u201cA change or deletion is **detected**, not prevented \u2014 each row carries the hash of the one before it, so the chain breaks and we can tell you where. A pilot would keep a copy of the fingerprints outside the system so nobody inside can rewrite them.\u201d"],
        ["**\u201cIs the case brief AI-written?\u201d**", "\u201cNot today. The papers are read by an offline reader and the brief is assembled by fixed rules from the papers' own words, so each fact shows the paper it came from. The AI version is built and switched off.\u201d"],
    ]),

    ("h2", "B.  Data and accuracy"),
    ("table", [
        ["Question", "Answer"],
        ["**\u201cDoes it hit the 90% target?\u201d**", "\u201cOn the measure that matters \u2014 of the 5% we flag highest-risk, how many were actually booked again \u2014 93.1%. Plain accuracy is 83.2%. But a system that says \u2018nobody will re-offend\u2019 scores 76.3% and is useless, which is why we report the ranked-list precision and the gain over random alongside. And that figure is on sample data, because your register masks the names.\u201d"],
        ["**\u201cYour forecast is not very good.\u201d**", "\u201cCorrect, and we say so on the Evaluation page. It ranks all 1,300 villages better than the naive rule \u2014 AUC 0.80 against 0.70 \u2014 but for the worst 20 villages the naive rule does as well or better. You told us two years cannot predict much; our test agrees. The kind of crime to expect is the part that clearly works: 54.6% against 36.7%.\u201d"],
        ["**\u201cWhy is some of the data made up?\u201d**", "\u201cBecause yours masks the names. No father's name, no age, no phone \u2014 so repeat offenders and networks are mathematically impossible on it. The sample data is kept completely separate, stamped on every screen, and never counted in your figures.\u201d"],
        ["**\u201cOne of your figures differs from our sheet.\u201d**", "\u201cYour sheet's Total row for the numbers column says 2,366; its own rows add to 2,369.07. Everything else matches exactly \u2014 cases, litres, kilograms, vehicles and every station count. We load your rows as given and report the difference rather than hide it.\u201d"],
        ["**\u201cWould it work on our real records?\u201d**", "\u201cHonestly, less well than the figures you have seen, because those documents are synthetic and our rule reader is tuned to them. On mixed English-Telugu text we already miss about one accused in nine. That is precisely why the pilot's first task is to re-measure on 300 hand-checked real documents \u2014 and we would publish that number even if it is worse.\u201d"],
        ["**\u201cHow did you test it?\u201d**", "\u201cTime-split backtests: trained on earlier months, tested on months the model never saw, and always compared against the simplest rule an officer would use anyway. Labels come from your records themselves, so the identical test runs unchanged on real data.\u201d"],
    ]),

    ("h2", "C.  Security and compliance"),
    ("table", [
        ["Question", "Answer"],
        ["**\u201cMay we use cloud AI on real case data?\u201d**", "\u201cThat is a question for you, and it is the one we most need answered. If the answer is no, we switch one configuration value and run the same system against a model on your own hardware \u2014 vLLM on a GPU server. Nothing else changes.\u201d"],
        ["**\u201cIs the data encrypted?\u201d**", "\u201cNot yet. It is SQLite on a laptop for the prototype. A pilot needs PostgreSQL with row-level security and encryption at rest \u2014 about three weeks of work.\u201d"],
        ["**\u201cWho can see what?\u201d**", "\u201cFour roles, enforced on the server on every endpoint and on every tool the Assistant can call \u2014 not hidden in the screen. A constable sees only their station, with phones masked and no risk scores. Head office can see every district but cannot register a case.\u201d"],
        ["**\u201cHas it had a security audit?\u201d**", "\u201cNo. We would expect a CERT-In audit to be mandatory before real personal data is loaded, and we would plan for it rather than around it.\u201d"],
        ["**\u201cWhere would it be hosted?\u201d**", "\u201cYour decision \u2014 your server or the State Data Centre. It needs no internet: even the map background is kept on the machine.\u201d"],
    ]),

    ("h2", "D.  Scale and operations"),
    ("table", [
        ["Question", "Answer"],
        ["**\u201cWill it take 300 users?\u201d**", "\u201cNot tested. It runs on one laptop today. The move to PostgreSQL plus a load test is about a week of work, and I would rather tell you that than guess.\u201d"],
        ["**\u201cIs the data live?\u201d**", "\u201cYes. Every figure is computed from the database when the page opens \u2014 no end-of-day batch. The only exception is the forecast, which is rebuilt by a command.\u201d"],
        ["**\u201cWhat if two officers register a case at the same second?\u201d**", "\u201cThey get different crime numbers. The station row is locked first so the second save waits. We tested eight simultaneous saves.\u201d"],
        ["**\u201cWhat if the station network is down?\u201d**", "\u201cNot handled today, and worth deciding early. It is a web application, so offline entry at stations would be a real piece of work \u2014 tell us if you need it.\u201d"],
        ["**\u201cCan it talk to our other systems?\u201d**", "\u201cThere is a REST API offering the same information, but nothing is connected because nobody has told us which system holds cases today. Name it and we will scope it.\u201d"],
        ["**\u201cCan it read our handwritten papers?\u201d**", "\u201cYes, with the AI model, in Telugu and English. It writes out each line as it is on the paper, marks what it is unsure of and what was struck out, and every figure in its English version is checked against the writing. It has been tried only on our made-up pages; your real handwriting will be harder, and a pilot would measure that. The officer checks everything before saving.\u201d"],
    ]),

    ("h2", "E.  Legal and formats"),
    ("table", [
        ["Question", "Answer"],
        ["**\u201cIs the FIR signed digitally?\u201d**", "\u201cNot yet. It is finalised and locked in u-FIR with a fingerprint in the audit trail, then printed and signed by hand. You said \u2018no manual signing\u2019 \u2014 so tell us which method, Aadhaar e-Sign or a DSC token, and it is two to three weeks.\u201d"],
        ["**\u201cDo the papers follow our formats?\u201d**", "\u201cAll of them, from both sets you sent. Two things to settle: your remand report and charge sheet still cite Cr.P.C. 50(A) and 41(A), so ours print the BNSS sections with a note for your legal cell; and the Arrest Card and Special Report are in our own layout until you send yours \u2014 marked as ours on the screen and on the paper.\u201d"],
        ["**\u201cAre the printouts exactly our forms?\u201d**", "\u201cYour paper size, font, wording and order, with ruled tables \u2014 but not pixel copies. No seal or emblem, and our column widths. If they must match line for line, say so; it is a day's work per document.\u201d"],
        ["**\u201cWho checked your list of legal sections?\u201d**", "\u201cWe did, against India Code and the AP Gazette, with the source URL stored for each of the 130. Your legal cell has not reviewed it, and the Assistant says so under every section answer. The open question is the notified quantity for AP Excise Act s.34(a) penalty tiers.\u201d"],
        ["**\u201cYou capture caste and religion.\u201d**", "\u201cBecause your FIR form asks for them. They are optional boxes, and they are never used in any scoring \u2014 not in risk, not in suggestions, nowhere.\u201d"],
    ]),

    ("h2", "F.  The awkward ones"),
    ("table", [
        ["Question", "Answer"],
        ["**\u201cHow long did this take?\u201d**", "\u201cUnder two weeks of build, and your 10 December formats went in the day they arrived.\u201d"],
        ["**\u201cDid you write this, or did an AI?\u201d**", "**Decide your own answer, but do not be evasive.** A defensible line: \u201cBuilt with AI assistance, like any modern team. What is ours is the judgement: deciding to backtest against a naive baseline, building the Telugu name matching, refusing to let a model invent a legal section, and choosing not to run the AI on your data without permission. That is the part that matters, and the part no tool gives you.\u201d"],
        ["**\u201cHow much will it cost us?\u201d**", "\u201cRunning it costs effectively nothing \u2014 it is offline, and the AI is optional with a hard spending cap. The cost is the pilot work: roughly 90 days to three districts, and I would rather scope that against your answers than quote you a number today.\u201d"],
        ["**\u201cWho owns the intellectual property?\u201d**", "\u201cAn open question we would want settled before a pilot, not after.\u201d **Know your own position before you walk in.**"],
        ["**\u201cWhat if you do not win?\u201d**", "\u201cThe prototype exists and your data is loaded either way. If you want it piloted, we are ready; if not, you have a data-quality report out of it \u2014 390 cases with no accused named, 338 with no village, and a total in your sheet that does not add up.\u201d"],
        ["**\u201cWhy should we trust a small team?\u201d**", "\u201cDo not trust us \u2014 check us. Every figure is on the Evaluation page inside the product, measured on your data against a baseline, including the places we lose. A vendor who shows you where their model fails is a vendor you can audit.\u201d"],
        ["**\u201cWhat is the weakest part?\u201d**", "\u201cThat the AI has never been run, so our extraction figures come from synthetic documents. I do not fully trust them, and neither should you until we re-measure on real records.\u201d **Answering this one crisply wins more credibility than any feature.**"],
    ]),

    ("h2", "The three sentences to fall back on"),
    ("p", "If you are tired, cornered, or the demo misbehaves:"),
    ("numbered", [
        "\u201cIt is your format, your data, and your own counts \u2014 reconciled exactly.\u201d",
        "\u201cWe measured it against the simplest rule you already use, and we tell you where we lose.\u201d",
        "\u201cNo AI model has ever run on this, because we wanted your permission first.\u201d",
    ]),
    ("spacer", 10),
    ("plain", "**End of brief.** Prepared 10 December 2026 against the live prototype: 72 passing tests, 5,098 department cases loaded, no paid API call ever made. Every figure quoted was read from the running system or its result files, not from earlier documents."),
]


# ===================== PART 9: ADDED ON 11 DECEMBER =====================
CONTENT += [
    ("pagebreak", None),
    ("h1", "Part 9 \u2014 Added on 11 December: six new things, and how to explain each"),
    ("p", "The demo moved to Monday, so these were added after the rest of this brief was written. Each one answers something the Deputy Commissioner asked for in the orientation call. **The first five use no AI model.** They count the register, or do arithmetic on the forecast that was already there. The sixth, reading handwritten and Telugu papers, uses the AI model, and says so on screen."),
    ("table", [
        ["New thing", "Which of his asks it answers", "Runs on", "Where"],
        ["**Review-meeting brief**", "\u201cWe want to conduct our review meetings on this.\u201d", "Department register", "Dashboard > Review-meeting brief"],
        ["**Season calendar**", "\u201cAt what part of the year, what crime is expected, in which area.\u201d", "Department register", "Reports > Season calendar"],
        ["**Patrol planner**", "\u201cWhere I should concentrate my force.\u201d", "Department register (the forecast)", "Hotspot map > Next month's forecast"],
        ["**\u201cWhat if this person is taken out?\u201d**", "Networks: who holds a group together", "Sample data only (names are masked in the register)", "A person's page > Connections"],
        ["**Maps without internet**", "A demo that cannot be spoiled by the venue's wifi", "Both", "Every map"],
        ["**Handwritten and Telugu papers**", "Most FIRs and statements are handwritten, many in Telugu", "Made-up pages, read by the AI model", "Read an FIR; Case papers"],
    ]),

    ("h2", "9.1  Review-meeting brief"),
    ("p", "**What it is.** The page a review meeting would open with: eight or nine short lines about the last 90 days, each one counted from the register, for whatever the signed-in officer may see (one station, one district, or everything)."),
    ("image", (DIA + "/07_review_brief.png", "The brief as SHO, Korukonda. Every line carries a stamp and says where to check it.")),
    ("bullets", [
        "**How it is made.** Fixed rules count the cases, compare with the 90 days before, and fill the figures into fixed sentences. The same counting as the Reports screen, so a figure in the brief can always be found there.",
        "**The one forecast line** is stamped \u201cForecast, not a count\u201d. Everything else is stamped \u201cCounted from the register\u201d.",
        "**New on 11 December:** a line \u201cSame month last year\u201d (for Korukonda: November 2025 had 17 cases), which links to the season calendar.",
        "**AI:** a button can reword the same lines with the AI model. It is off. When on, any figure in the AI text that is not in the counted lines is listed as a warning.",
    ]),
    ("p", "**Say:** \u201cEvery line is counted from your register and says where to check it. Nothing here is worded by AI.\u201d"),

    ("h2", "9.2  Season calendar"),
    ("p", "**What it is.** One table. Each row is a kind of crime (or a station, or a mandal). Each column is a month of the year. Each box shows the cases in that month in 2025 and in 2026, side by side."),
    ("image", (DIA + "/05_season_calendar.png", "The season calendar as SHO, Korukonda. June and (for jaggery wash) April were above usual in both years.")),
    ("h3", "How to read a box"),
    ("bullets", [
        "**\u201c52 \u00b7 38\u201d** means 52 cases in that month of 2025 and 38 in 2026.",
        "**Red** means above the row's usual level; **blue** means below. Light colour: in one year only. Strong colour: in both years.",
        "**A dark border and \u25b2** means above usual in **both** years. That is the only thing the screen calls a repeat.",
        "**\u201cUsual\u201d** is that row's own monthly average in the same year. Korukonda's usual was 36.4 cases a month in 2025 and 27.3 in 2026.",
        "**\u201cAbove usual\u201d** means at least a quarter above that average, and at least 3 cases more (so that 1 case against 0 is never called a pattern).",
        "Point at any box and the line under the table says it in words.",
    ]),
    ("h3", "What it found on the department's register (all verified on 11 December)"),
    ("table", [
        ["Where", "Month", "2025", "2026", "Usual a month (2025, 2026)"],
        ["All 14 stations, Public Consumption cases", "June", "70", "213", "25.2 and 35.5"],
        ["Chintalapudi station, all cases", "January", "56", "28", "41.0 and 21.9"],
        ["Korukonda station, all cases", "June", "52", "38", "36.4 and 27.3"],
        ["Rajamahendravaram (North), all cases", "June", "43", "41", "23.3 and 21.4"],
        ["Nuzvid station, all cases", "April", "29", "14", "20.8 and 9.2"],
        ["Nuzvid station, all cases", "June", "27", "22", "20.8 and 9.2"],
        ["Korukonda, Fermented Jaggery Wash", "April", "24", "18", "14.1 and 11.4"],
    ]),
    ("p", "**What it did not find matters as much.** Illicitly distilled liquor ran higher from January to May in 2025 (155, 116, 120, 152, 141 against a usual 98; above usual in January, April and May), but not in 2026. So the screen says \u201cno month was above usual in both years\u201d. Ten of the 14 stations show no repeat at all."),
    ("warn", "Do not call any of this a \u201cseason\u201d or a \u201cprediction\u201d. The register covers 22 months, so each month is seen twice at most, and November and December only once. Say: \u201cabove usual in both years: worth watching, not yet proven.\u201d The Deputy Commissioner himself said two years is not enough to predict; agreeing with him is the strong position."),
    ("p", "**Say:** \u201cYou asked at what part of the year, what crime, in which area. This is your register counted that way. Where two years agree, it is marked. Where they do not, we say so.\u201d"),
    ("table", [
        ["If asked", "Answer"],
        ["**\u201cIs this AI?\u201d**", "\u201cNo. It is counting. The forecast for next month is the part that uses a model, and that is tested on the Evaluation page.\u201d"],
        ["**\u201cWhy is June high?\u201d**", "\u201cThe register does not say why, and we will not guess. It may be a special drive: Public Consumption cases went from 7 in May to 213 in June 2026. You would know; the system only shows that it happened in both years.\u201d"],
        ["**\u201cWhy compare with the same year's average?\u201d**", "\u201c2026 had fewer cases overall than 2025. Comparing each month with its own year keeps a quiet year from hiding its busy month.\u201d"],
        ["**\u201cWhat happens with five years of data?\u201d**", "\u201cThe same screen, with each month seen five times. Then a repeat means something.\u201d"],
    ]),

    ("h2", "9.3  Patrol planner"),
    ("p", "**What it is.** On the forecast map, choose how many teams you have and how far each can cover. One click places them where they cover the most of next month's forecast, and three figures say what that plan covers."),
    ("image", (DIA + "/06_patrol_planner.png", "Five teams, 5 km each, for Korukonda station.")),
    ("bullets", [
        "**For Korukonda, 5 teams of 5 km:** 79 of the station's 103 villages; 76% of next month's forecast; and the places where 235 of the last 12 months' 318 cases happened.",
        "**How teams are placed.** The first team goes to the village whose 5 km circle holds the most forecast. The second goes where it adds the most that the first did not cover, and so on.",
        "**The third figure is a check, not a forecast:** it counts real cases of the last year inside the circles.",
        "Click a village on the map to add or remove a team by hand; the figures recount.",
    ]),
    ("warn", "It uses straight-line distance, not roads, and it knows nothing about staff, vehicles or the river. Say so first: \u201cIt is arithmetic on the forecast. Real patrol beats would replace the circles.\u201d Nothing is saved."),

    ("h2", "9.4  \u201cWhat if this person is taken out?\u201d"),
    ("p", "**What it is.** On a person's page, the Connections picture shows who is linked to whom (booked together, the same vehicle in two cases, the same phone number). One button removes that person from the picture and counts what is left."),
    ("bullets", [
        "**In the demo (SHO, Palasa, sample data, Kurra Ramesh):** he is linked to ten others. Without him the other ten stay linked, so arresting him alone does not break the group. The screen names who then sits between the most people: Nalla Mahesh.",
        "**A stronger example for head office (Commissioner's Office in the Sample box, person page of Lanka Ramana):** he is linked to 15 others; without him they fall into 9 separate groups, and 7 of them are left with no link at all.",
        "**It changes nothing.** No risk score moves and nothing is saved. It is counting on recorded links.",
    ]),
    ("warn", "This runs on made-up people only. The department masked the names in its register, so the same accused cannot be recognised across cases. Say it before anyone asks: \u201cThese are invented people. The method would run on your register once names are available.\u201d Never say it predicts what a gang will do after an arrest."),

    ("h2", "9.5  Maps without internet, and two ways to start"),
    ("bullets", [
        "**The map background is kept on the laptop** for East Godavari and Eluru (and the sample districts): about 910 map squares, 18 MB, downloaded once on 11 December from OpenStreetMap and credited on every map. Checked with the internet cut off: kept squares are served from the laptop, and closer views are enlarged from them.",
        "Zoomed in closer than a town, the background gets blurred instead of blank when there is no internet. With internet it is sharp, and whatever is viewed is kept for next time.",
        "**start_rehearsal.bat** (project folder): starts u-FIR on a fresh copy of the demo database. Practise as often as you like; the demo database is not touched.",
        "**start_demo.bat**: starts u-FIR on the demo database, for the day itself. The next crime number at Korukonda is **5080**.",
    ]),

    ("h2", "9.6  What changed in the numbers quoted elsewhere in this brief"),
    ("table", [
        ["Earlier in this brief", "Now"],
        ["72 passing tests", "91 passing tests (the new ones cover the brief, the season calendar, the \u201ctaken out\u201d view, the kept map squares, the spending limit and the reading of handwritten and Telugu papers)"],
        ["Next crime number 5077", "5080 (5077 to 5079 were used in testing; 5076 is an unfinished test case, do not open it)"],
        ["\u201cOnly the map background needs internet\u201d", "Nothing needs internet"],
        ["\u201cNo AI model has ever been run\u201d", "The AI model (Claude) was switched on by the owner on 11 December with a $2.00 spending limit. $0.34 was spent that day: a few Assistant questions and four test readings of made-up handwritten pages. The header chip shows the spend."],
    ]),

    ("h2", "9.7  Handwritten and Telugu papers, read by the AI model"),
    ("p", "**What it is.** On **Read an FIR** and **Case papers**, a box: **Handwritten or in Telugu: read with the AI model**. The page picture goes to the AI model (Claude), which returns every line as it is on the paper, in its own script (Telugu stays Telugu), the words it was unsure of, anything struck out and what was written instead, and an English version. The rest of u-FIR (the FIR reader, \u201cStart a case from this\u201d, the case brief) works on the English version, exactly as for a typed paper."),
    ("image", (DIA + "/08_handwriting_telugu.png", "Test picture 09: an FIR handwritten in Telugu, read by the AI model. Left, the page; right, the writing as read, the facts found, the figure check and the crossing-out.")),
    ("bullets", [
        "**The check that keeps it honest.** Every figure in the English version (dates, times, quantities, ages, vehicle and section numbers) is looked for in the writing as read; Telugu numerals count. Any figure found only in the English is shown in red and written to the audit trail. On all four test pages, none was.",
        "**What was tried (11 December, made-up pages only):** an FIR handwritten in Telugu, scanned (09) and photographed on a desk at an angle (10); an FIR in joined-up English handwriting (08); the second mediator\u2019s statement, handwritten in Telugu, in the sample case folder. All four were read correctly, including the struck-out 120 litres on the Telugu FIR. Each took 20 to 30 seconds and cost 7 to 11 US cents.",
        "**The comparison to show.** The offline reader, given the Telugu page, turns it into nonsense (it took \u201cm0o a\u201d for an accused\u2019s name). The AI model reads it.",
        "**In Case papers** the Telugu statement fills a gap the brief used to report (\u201csecond mediator\u2019s statement missing\u201d), names M. Satyam as mediator LW3, adds his statement to the timeline, and agrees with the 30 litres that paper 5 disputes.",
        "**Kept on the laptop.** The readings of the test pictures are kept, so showing them again is free and takes seconds, even without internet, as long as the AI model is switched on. Any new paper costs a fresh reading.",
        "**Without the AI model** the screen says why (switched off, limit reached, or not approved) and offers the offline reader, which reads printed English only.",
    ]),
    ("warn", "Say plainly: these are made-up pages written with handwriting-style fonts, clearer than a real officer\u2019s hand. Real papers will be harder, and how often the model is right on them is what a pilot would measure. A real paper sent to the model leaves the laptop: the department must agree before that happens. The officer checks every reading before anything is saved."),
    ("p", "The timed click path with the new steps is in **docs/demo_script.md** (steps marked **New**)."),
]


# Parts 2-5 and the dashboard walkthrough are appended in later passes.

# ---------- build ----------

def build(path):
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = BODY_FONT
    st.font.size = Pt(11)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
    st.paragraph_format.space_after = Pt(6)
    st.paragraph_format.line_spacing = 1.12

    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.left_margin = Cm(2.0)
    sec.right_margin = Cm(2.0)
    sec.top_margin = Cm(1.8)
    sec.bottom_margin = Cm(1.8)
    add_page_number_footer(sec)

    doc.core_properties.title = "u-FIR Presentation Preparation Brief"
    doc.core_properties.subject = "AP Prohibition & Excise Department hackathon"

    for kind, payload in CONTENT:
        RENDER[kind](doc, payload)

    doc.save(path)
    print("written:", path)


if __name__ == "__main__":
    import sys
    build(sys.argv[1])
