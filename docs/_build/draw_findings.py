# -*- coding: utf-8 -*-
"""Opening slide: four things the department's register showed. Figures checked against data/ufir.db."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pymupdf
from draw_diagrams import *

def d5(doc):
    p = new_page(doc)
    title(p, "Four things your register told us",
          "Before anything we built: what 5,098 cases from 14 stations show when they are read together, not one at a time.")

    cards = [
        ("7", "ways to write one charge", MAROON,
         "The commonest charge is written seven different ways",
         "7-B r/w 8-B  \u00b7  7B r/w 8B  \u00b7  7(B) r/w 8(B)  \u00b7  7 (B) r/w 8(B)  \u2026\nacross 1,329 cases. Register-wide: 91 written forms for 73 charges.",
         "So a count by section is wrong until the spellings are brought together."),
        ("390", "cases name no accused", MAROON,
         "390 cases have no accused written in them",
         "That is about one case in every thirteen.\nSeparately, 338 cases have no village written.",
         "These cannot be linked to a person, or placed on a map, by anyone."),
        ("287", "of 365 at one station", AMBER,
         "One station charges the same offence differently",
         "For illicitly distilled liquor, thirteen stations charge 7-B r/w 8-B (1,291 of 1,416 cases).\nChintalapudi charges 7-A r/w 8(e) in 287 of its 365.",
         "288 of the 298 cases under that charge in the whole register are from this one station."),
        ("1,438", "accused still to be arrested", RED,
         "One accused in four has not been arrested",
         "1,438 of the 5,619 accused entered in the register\nare marked as still to be arrested.",
         "At Korukonda alone: 225 of 694."),
    ]
    cw, ch, gx, gy = 626.0, 200.0, 20.0, 18.0
    for i, (num, unit, col, head, body, note) in enumerate(cards):
        c, rw = i % 2, i // 2
        x, y = 52 + c*(cw + gx), 146 + rw*(ch + gy)
        box(p, R(x, y, x + cw, y + ch))
        s = p.new_shape(); s.draw_rect(R(x, y, x + 6, y + ch)); s.finish(fill=col, color=None); s.commit()
        p.insert_text(pymupdf.Point(x + 26, y + 92), num, fontsize=(50 if len(num) < 5 else 44), fontname="SUB", color=col)
        txt(p, R(x + 28, y + 108, x + 196, y + 160), unit, size=11, color=GREY, bold=True)
        s = p.new_shape(); s.draw_line(pymupdf.Point(x + 204, y + 26), pymupdf.Point(x + 204, y + ch - 26)); s.finish(color=LGREY, width=1); s.commit()
        txt(p, R(x + 224, y + 22, x + cw - 18, y + 50), head, size=15, color=MAROON, bold=True)
        txt(p, R(x + 224, y + 56, x + cw - 18, y + 132), body, size=11.5, color=INK, lh=1.4)
        txt(p, R(x + 224, y + 140, x + cw - 18, y + ch - 10), note, size=10.5, color=GREY, lh=1.35)

    band(p, 584, 648,
         "NONE OF THIS IS A CRITICISM   \u2014   there may be a good reason behind each one. The point is that nobody could see them "
         "while the register was a spreadsheet. u-FIR shows them the day the data is loaded.")
    foot(p, "Every figure on this page is a plain count from the register you gave us. Nothing here is a prediction or an estimate.", y=660)
    return p

if __name__ == "__main__":
    out = sys.argv[1]
    doc = pymupdf.open(); d5(doc)
    name = "00_what_your_register_told_us"
    doc.save(os.path.join(out, name + ".pdf"))
    pg = doc[0]
    pg.get_pixmap(matrix=pymupdf.Matrix(2.2, 2.2)).save(os.path.join(out, name + ".png"))
    open(os.path.join(out, name + ".svg"), "w", encoding="utf-8").write(pg.get_svg_image())
    print("made", name)
