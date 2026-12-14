# -*- coding: utf-8 -*-
"""Slide-ready diagrams for the u-FIR presentation (PyMuPDF, 1376x768 = 16:9)."""
import pymupdf, os, sys, math

W, H = 1376.0, 768.0
CREAM  = (0xF2/255, 0xEF/255, 0xDC/255)
MAROON = (0x5D/255, 0x0F/255, 0x27/255)
DEEP   = (0x4E/255, 0x08/255, 0x0F/255)
INK    = (0.16, 0.16, 0.16)
GREY   = (0.42, 0.42, 0.42)
LGREY  = (0.80, 0.80, 0.78)
PANEL  = (0.92, 0.91, 0.86)
BAR    = (0.87, 0.87, 0.85)
WHITE  = (1, 1, 1)
GREEN  = (0.07, 0.40, 0.24)
AMBER  = (0.70, 0.45, 0.04)
RED    = (0.64, 0.10, 0.10)

REG, BOLD, TELU = "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/gautami.ttf"
R = pymupdf.Rect


def new_page(doc):
    p = doc.new_page(width=W, height=H)
    p.insert_font(fontname="SUI", fontfile=REG)
    p.insert_font(fontname="SUB", fontfile=BOLD)
    p.insert_font(fontname="TEL", fontfile=TELU)
    s = p.new_shape(); s.draw_rect(R(0, 0, W, H)); s.finish(fill=CREAM, color=None); s.commit()
    return p


def box(p, r, fill=WHITE, line=LGREY, width=1.0, radius=0.07):
    s = p.new_shape()
    try: s.draw_rect(r, radius=radius)
    except TypeError: s.draw_rect(r)
    s.finish(fill=fill, color=line, width=width); s.commit()


def txt(p, r, text, size=12, color=INK, bold=False, align=0, lh=1.3, font=None):
    fn = font or ("SUB" if bold else "SUI")
    for sz in (size, size - 0.5, size - 1, size - 1.5, size - 2, size - 3):
        if p.insert_textbox(r, text, fontsize=sz, fontname=fn, color=color, align=align, lineheight=lh) >= 0:
            return sz
    p.insert_textbox(r, text, fontsize=size - 3.5, fontname=fn, color=color, align=align, lineheight=lh)


def arrow(p, x1, y1, x2, y2, color=MAROON, width=2.6, head=10):
    s = p.new_shape()
    s.draw_line(pymupdf.Point(x1, y1), pymupdf.Point(x2, y2)); s.finish(color=color, width=width)
    a = math.atan2(y2 - y1, x2 - x1)
    for sgn in (1, -1):
        b = a + sgn * 2.55
        s.draw_line(pymupdf.Point(x2, y2), pymupdf.Point(x2 + head*math.cos(b), y2 + head*math.sin(b)))
    s.finish(color=color, width=width); s.commit()


def tick(p, x, y, color=GREEN, sz=7, w=2.6):
    s = p.new_shape()
    s.draw_line(pymupdf.Point(x, y + sz*0.1), pymupdf.Point(x + sz*0.55, y + sz*0.75))
    s.draw_line(pymupdf.Point(x + sz*0.55, y + sz*0.75), pymupdf.Point(x + sz*1.5, y - sz*0.65))
    s.finish(color=color, width=w); s.commit()


def cross(p, x, y, color=RED, sz=7, w=2.6):
    s = p.new_shape()
    s.draw_line(pymupdf.Point(x, y - sz*0.6), pymupdf.Point(x + sz*1.3, y + sz*0.7))
    s.draw_line(pymupdf.Point(x + sz*1.3, y - sz*0.6), pymupdf.Point(x, y + sz*0.7))
    s.finish(color=color, width=w); s.commit()


def meter(p, x, y, w, v, h=9, fill=MAROON):
    s = p.new_shape()
    s.draw_rect(R(x, y, x + w, y + h)); s.finish(fill=BAR, color=None)
    s.draw_rect(R(x, y, x + w*v, y + h)); s.finish(fill=fill, color=None)
    s.commit()


def title(p, t, sub=None):
    txt(p, R(52, 34, W - 52, 80), t, size=27, color=MAROON, bold=True)
    if sub: txt(p, R(52, 84, W - 52, 122), sub, size=13.5, color=GREY)


def band(p, y0, y1, text, fill=DEEP, color=CREAM, size=12.5):
    s = p.new_shape()
    try: s.draw_rect(R(52, y0, W - 52, y1), radius=0.14)
    except TypeError: s.draw_rect(R(52, y0, W - 52, y1))
    s.finish(fill=fill, color=None); s.commit()
    txt(p, R(74, y0 + 12, W - 74, y1 - 8), text, size=size, color=color, bold=True)


def foot(p, text, y=664):
    txt(p, R(52, y, W - 52, y + 54), text, size=11.5, color=GREY)


# ------------------------------------------------------------------ 1
def d1(doc):
    p = new_page(doc)
    title(p, "How u-FIR knows two records are the same man",
          "The same man is written differently at every station, and in two scripts. Matching on the name alone does not work.")

    cards = [("Cr. 12/2025  \u00b7  Palasa", "Kolla Venkata Ramana", None, "S/o Subba Rao   \u00b7   age 34   \u00b7   Palasa"),
             ("Cr. 87/2025  \u00b7  Palasa", "K. V. Ramana", None, "S/o Subbarao   \u00b7   35 yrs   \u00b7   Palasa"),
             ("Cr. 103/2026  \u00b7  Palasa", None, "\u0c15\u0c4b\u0c32\u0c4d\u0c32 \u0c35\u0c46\u0c02\u0c15\u0c1f \u0c30\u0c2e\u0c23", "S/o Subbarao   \u00b7   34   \u00b7   Palasa")]
    y = 142
    for head, name, tel, meta in cards:
        r = R(52, y, 374, y + 124)
        box(p, r)
        txt(p, R(70, y + 12, 358, y + 30), head, size=9.5, color=GREY, bold=True)
        if name: txt(p, R(70, y + 34, 358, y + 66), name, size=17, color=MAROON, bold=True)
        else:    txt(p, R(70, y + 30, 358, y + 72), tel, size=19, color=MAROON, font="TEL")
        txt(p, R(70, y + 78, 358, y + 102), meta, size=11.5, color=INK)
        arrow(p, 382, y + 62, 428, y + 62)
        y += 140

    r = R(436, 142, 744, 300); box(p, r, fill=PANEL, line=MAROON, width=1.5)
    txt(p, R(454, 156, 728, 180), "1.   Fold it to one key", size=14, color=MAROON, bold=True)
    txt(p, R(454, 188, 728, 290),
        "\u2022  Telugu script is turned into letters\n"
        "\u2022  Word order ignored \u2014 the family name\n     comes first here, and is often an initial\n"
        "\u2022  An initial may match a whole word\n"
        "\u2022  Very common parts count for little:\n     rao, babu, kumar, naidu, reddy", size=11, color=INK)

    r = R(436, 318, 744, 562); box(p, r)
    txt(p, R(454, 330, 728, 354), "2.   Weigh each piece of evidence", size=14, color=MAROON, bold=True)
    for i, (lab, v) in enumerate([("Name, after folding", .95), ("Father's name", .90),
                                  ("Age \u2192 year of birth", .72), ("Village", .58), ("Phone or alias", .30)]):
        yy = 366 + i * 32
        txt(p, R(454, yy, 606, yy + 16), lab, size=10.5, color=INK)
        meter(p, 610, yy + 3, 118, v)
    txt(p, R(454, 528, 728, 552), "Added together, they give a probability.", size=10.5, color=GREY)

    arrow(p, 752, 350, 798, 350)

    r = R(808, 142, W - 52, 562); box(p, r)
    txt(p, R(828, 156, W - 72, 180), "3.   What is done with it", size=14, color=MAROON, bold=True)
    for i, (a, b, col) in enumerate([("0.97 and above", "The same man. Merged, and recorded.", GREEN),
                                     ("0.60 to 0.97", "An officer decides. The decision is kept\nand honoured every time it runs again.", AMBER),
                                     ("below 0.60", "Left as two different people.", GREY)]):
        yy = 196 + i * 86
        s = p.new_shape(); s.draw_rect(R(828, yy, 836, yy + 66)); s.finish(fill=col, color=None); s.commit()
        txt(p, R(850, yy, W - 72, yy + 24), a, size=13.5, color=col, bold=True)
        txt(p, R(850, yy + 24, W - 72, yy + 66), b, size=11, color=INK)
    s = p.new_shape(); s.draw_line(pymupdf.Point(828, 464), pymupdf.Point(W - 72, 464)); s.finish(color=LGREY, width=1); s.commit()
    txt(p, R(828, 476, W - 72, 500), "On data where we know the true answer", size=10, color=GREY, bold=True)
    txt(p, R(828, 500, W - 72, 552),
        "98.5%  of the links it makes are right\n94.5%  of the links that exist are found\n97.1%  of repeat offenders are picked up", size=11.5, color=INK)

    band(p, 586, 652,
         "THE GUARD   \u2014   a merge is refused when the evidence says they are different men: another father, ages ten years apart, "
         "or two accused in the same case. Without it, A matches B and B matches C would quietly fold half a district into one person.")
    foot(p, "This is probabilistic record linkage, the method used for census and health records \u2014 with the evidence shown to the officer "
             "instead of hidden inside a score.", y=666)
    return p


# ------------------------------------------------------------------ 2
def d2(doc):
    p = new_page(doc)
    title(p, "The model cannot invent a section of law",
          "A machine that makes up a section in a charge sheet would be a disaster in court. This is built so it cannot happen.")

    r = R(52, 142, 356, 500); box(p, r, fill=WHITE, line=MAROON, width=1.6)
    txt(p, R(72, 156, 338, 182), "A checked list, first", size=14.5, color=MAROON, bold=True)
    txt(p, R(72, 190, 338, 286),
        "130 sections across 5 Acts.\n\nEach one read from India Code or\nthe AP Gazette, with the link to the\nofficial text kept beside it.\n\n"
        "Where the law was unclear we wrote\nthe question down instead of guessing.", size=11.5, color=INK)
    for i, a in enumerate(["AP Excise Act, 1968", "AP Prohibition Act, 1995", "NDPS Act, 1985", "BNSS, 2023", "Cr.P.C., 1973"]):
        s = p.new_shape(); s.draw_rect(R(72, 300 + i*30, 338, 324 + i*30)); s.finish(fill=PANEL, color=None); s.commit()
        txt(p, R(82, 304 + i*30, 334, 324 + i*30), a, size=10.5, color=INK)
    txt(p, R(72, 462, 338, 490), "Nothing outside this list can ever be\nsuggested, by rules or by a model.", size=10.5, color=MAROON, bold=True)

    arrow(p, 364, 320, 408, 320)

    r = R(416, 142, 720, 500); box(p, r)
    txt(p, R(436, 156, 702, 182), "Then: what this station did before", size=14.5, color=MAROON, bold=True)
    txt(p, R(436, 188, 702, 226), "For this kind of crime, how often did earlier\ncases at this station carry each section?", size=11.5, color=INK)
    for i, (lab, v, note) in enumerate([("7-B r/w 8-B", .97, "312 of 322"), ("34(a) AP Excise", .21, "4 of 322"), ("7-A r/w 8(e)", .03, "1 of 322")]):
        yy = 240 + i * 62
        txt(p, R(436, yy, 600, yy + 18), lab, size=12, color=INK, bold=True)
        txt(p, R(596, yy, 702, yy + 18), note, size=10, color=GREY, align=2)
        meter(p, 436, yy + 22, 266, v, h=11)
    s = p.new_shape(); s.draw_line(pymupdf.Point(436, 436), pymupdf.Point(702, 436)); s.finish(color=LGREY, width=1); s.commit()
    txt(p, R(436, 448, 702, 490), "Evidence an officer can read and argue with \u2014\nnot a hunch, and not a guess.", size=11, color=GREY)

    arrow(p, 728, 320, 772, 320)

    r = R(780, 142, W - 52, 500); box(p, r, fill=PANEL)
    txt(p, R(800, 156, W - 72, 182), "Only then, what a model may do", size=14.5, color=MAROON, bold=True)
    rows = [(True, "Put those same candidates in a better order"),
            (True, "Explain, in plain words, why each one fits"),
            (False, "Add a section that is not on the list"),
            (False, "Change a penalty, or reword the law"),
            (False, "Decide. The officer always decides.")]
    for i, (ok, line) in enumerate(rows):
        yy = 198 + i * 50
        (tick if ok else cross)(p, 802, yy + 6)
        txt(p, R(826, yy - 2, W - 72, yy + 40), line, size=11.5, color=INK)
    s = p.new_shape(); s.draw_line(pymupdf.Point(800, 452), pymupdf.Point(W - 72, 452)); s.finish(color=LGREY, width=1); s.commit()
    txt(p, R(800, 462, W - 72, 492), "Whatever the officer chooses goes into the\naudit trail, with their name on it.", size=10.5, color=GREY)

    band(p, 524, 594,
         "ON YOUR OWN REGISTER   \u2014   the first suggestion was the section the officer actually used in 86.1% of 837 cases, and the "
         "section used was among the first three in 98.2%. Every case was judged using only the cases registered before it.")
    foot(p, "It also shows where stations disagree: Chintalapudi charges 7-A r/w 8(e) where most stations charge 7-B r/w 8-B for the same "
             "offence. A \u201cwrong\u201d suggestion is sometimes a station out of step \u2014 which is worth knowing in itself.", y=608)
    return p


# ------------------------------------------------------------------ 3
def d3(doc):
    p = new_page(doc)
    title(p, "How it was tested: the past teaches, the future marks the paper",
          "Nothing is scored on months the model was allowed to learn from \u2014 and everything is set against the rule an officer already uses.")

    x0, x1, y = 52.0, W - 52.0, 178.0
    split = x0 + (x1 - x0) * 0.74
    s = p.new_shape()
    s.draw_rect(R(x0, y, split, y + 56)); s.finish(fill=MAROON, color=None)
    s.draw_rect(R(split, y, x1, y + 56)); s.finish(fill=(0.58, 0.60, 0.58), color=None)
    s.commit()
    txt(p, R(x0 + 18, y + 17, split - 10, y + 48), "LEARNS ONLY FROM THESE MONTHS", size=13, color=CREAM, bold=True)
    txt(p, R(split + 14, y + 17, x1 - 12, y + 48), "NEVER SEEN THESE", size=13, color=WHITE, bold=True)
    txt(p, R(x0, y + 62, split, y + 80), "January 2025  \u2192  June 2026", size=11, color=GREY)
    txt(p, R(split, y + 62, x1, y + 80), "July \u2013 October 2026", size=11, color=GREY, align=2)
    txt(p, R(x0, y - 24, x1, y - 4), "Your register \u2014 5,098 cases, 14 stations, 22 months", size=11.5, color=GREY)

    txt(p, R(52, 286, W - 52, 312),
        "Then the question that matters: is it better than the simplest thing an officer would do anyway?", size=14, color=MAROON, bold=True)

    cols = [(52, 470), (486, 904), (920, W - 52)]
    data = [("Which section to charge", "837 cases it had not seen", "86.1%",
             "the first suggestion was the\nsection actually used", "98.2% within the first three", GREEN, "CLEARLY BETTER"),
            ("What kind of crime to expect", "795 cases it had not seen", "54.6%",
             "right first time, against 36.7%\nfor the simple rule", "almost 18 points better", GREEN, "CLEARLY BETTER"),
            ("Which village, next month", "1,300 villages, 4 months", "43.3%",
             "of the top tenth of villages had\na case \u2014 3.8 times chance", "but the simple rule wins on\nthe worst twenty villages", AMBER, "PARTLY BETTER")]
    for (cx0, cx1), (cap, n, big, sub, note, col, badge) in zip(cols, data):
        r = R(cx0, 330, cx1, 566); box(p, r)
        s = p.new_shape(); s.draw_rect(R(cx0, 330, cx1, 337)); s.finish(fill=col, color=None); s.commit()
        txt(p, R(cx0 + 20, 350, cx1 - 20, 376), cap, size=14, color=MAROON, bold=True)
        txt(p, R(cx0 + 20, 378, cx1 - 20, 396), "tested on " + n, size=10, color=GREY)
        txt(p, R(cx0 + 20, 404, cx1 - 20, 452), big, size=34, color=col, bold=True)
        txt(p, R(cx0 + 20, 456, cx1 - 20, 500), sub, size=11.5, color=INK)
        s = p.new_shape(); s.draw_line(pymupdf.Point(cx0 + 20, 508), pymupdf.Point(cx1 - 20, 508)); s.finish(color=LGREY, width=1); s.commit()
        txt(p, R(cx0 + 20, 516, cx1 - 20, 548), note, size=10.5, color=GREY)
        txt(p, R(cx0 + 20, 544, cx1 - 20, 562), badge, size=9.5, color=col, bold=True)

    band(p, 590, 656,
         "WE PUBLISH THE ONE WE LOSE   \u2014   for the twenty worst villages, \u201cmost cases in the last three months\u201d does as well as our model. "
         "That sentence is on the Evaluation page inside the product, not buried in an appendix.")
    foot(p, "The right answers come from your records themselves \u2014 a later case, a later arrest \u2014 so the very same test runs unchanged "
             "on real data, with no answer key needed.", y=668)
    return p


# ------------------------------------------------------------------ 4
def d4(doc):
    p = new_page(doc)
    title(p, "What sits behind each part of u-FIR",
          "No part of this is a black box. Every answer can be traced back to the record, the Act, or the count it came from.")

    items = [
        ("Reading a record", "Patterns written for the way excise papers\nare actually worded, in English and Telugu", "Every value links to the words it came from"),
        ("Telugu names", "Script turned to letters, word order ignored,\nan initial allowed to match a whole word", "\u201cK. V. Ramana\u201d = \u201cKolla Venkata Ramana\u201d"),
        ("The same person", "Evidence weighed into a probability, with\nmerges refused when the evidence disagrees", "0.97 merges \u00b7 0.60 goes to an officer"),
        ("Criminal networks", "A map of who is booked together, shares a\nvehicle, or shares a telephone number", "Finds the man who joins two separate groups"),
        ("Sections of law", "A checked list of 130 sections, and what this\nstation charged in earlier cases like it", "A model may re-order; it may never invent"),
        ("Who may offend again", "Trained on the earlier years, then marked on\na year that was held back", "Gives its three strongest reasons, in words"),
        ("Next month's villages", "Eight plain counts: last month, last three,\nlast six, how long since, the mandal's trend", "Each reason printed in words, not a score"),
        ("What crime to expect", "The village's own last twelve months; failing\nthat its earlier cases; failing that its mandal", "Right first time 54.6%, against 36.7%"),
        ("Finding anything", "Full-text search across the records, plus the\nsame Telugu name matching", "Filtered to what that officer is allowed to see"),
        ("Reading scanned paper", "A reader that runs on this laptop.\nNothing is sent anywhere", "Printed English today. The officer checks it"),
        ("The audit trail", "Each entry carries a fingerprint of the one\nbefore it, so the chain breaks if one changes", "It detects a change. It does not prevent one"),
        ("Who sees what", "The officer's limits are put into the query\nitself, and into every tool the assistant has", "Not a setting in the screen that can be bypassed"),
    ]
    cw, ch, gx, gy = 305.5, 126.0, 16.0, 16.0
    for i, (head, how, note) in enumerate(items):
        c, rw = i % 4, i // 4
        x, y = 52 + c*(cw + gx), 146 + rw*(ch + gy)
        box(p, R(x, y, x + cw, y + ch))
        s = p.new_shape(); s.draw_rect(R(x, y, x + 5, y + ch)); s.finish(fill=MAROON, color=None); s.commit()
        txt(p, R(x + 18, y + 11, x + cw - 12, y + 32), head, size=12.5, color=MAROON, bold=True)
        txt(p, R(x + 18, y + 36, x + cw - 12, y + 88), how, size=10, color=INK)
        txt(p, R(x + 18, y + 94, x + cw - 12, y + ch - 8), note, size=9.5, color=GREY)

    band(p, 578, 646,
         "AND ALL OF IT RUNS ON ONE LAPTOP, FREE   \u2014   no AI model has ever been switched on. When you permit one, it may only re-order "
         "and explain what the rules have already found, and it can run on your machines instead of anybody's cloud.")
    foot(p, "72 automated tests cover name matching, the parsers, extraction in both languages, the spending guard, detection of a tampered "
             "audit trail, record linkage, and who is allowed to see what.", y=658)
    return p


def main(outdir):
    os.makedirs(outdir, exist_ok=True)
    names = ["01_same_person", "02_cannot_invent_section", "03_how_it_was_tested", "04_what_sits_behind"]
    for fn, name in zip((d1, d2, d3, d4), names):
        doc = pymupdf.open(); fn(doc); page = doc[0]
        doc.save(os.path.join(outdir, name + ".pdf"))
        page.get_pixmap(matrix=pymupdf.Matrix(2.2, 2.2)).save(os.path.join(outdir, name + ".png"))
        open(os.path.join(outdir, name + ".svg"), "w", encoding="utf-8").write(page.get_svg_image())
        doc.close(); print("made", name)


if __name__ == "__main__":
    main(sys.argv[1])
