# -*- coding: utf-8 -*-
"""Mock-up of a HANDWRITTEN first information report, for demonstrating the
scan reader's limits. Content is the same made-up case as the typed sample scans."""
import os, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter

random.seed(20261211)

DPI = 200
W, H = int(8.27 * DPI), int(11.69 * DPI)        # A4 at 200 dpi
PAPER = (250, 248, 242)
PRINT = (24, 24, 26)
INK = (26, 40, 104)                              # blue ballpoint
MARGIN = int(0.75 * DPI)

F_PRINT = "C:/Windows/Fonts/cour.ttf"
F_PRINTB = "C:/Windows/Fonts/courbd.ttf"
F_HAND = "C:/Windows/Fonts/segoepr.ttf"
F_SIGN = "C:/Windows/Fonts/Inkfree.ttf"

def font(path, size):
    return ImageFont.truetype(path, size)

def w_of(d, text, f):
    return d.textbbox((0, 0), text, font=f)[2]

def printed(d, x, y, text, size=26, bold=False, color=PRINT):
    f = font(F_PRINTB if bold else F_PRINT, size)
    d.text((x, y), text, font=f, fill=color)
    return w_of(d, text, f)

def hand(d, x, y, text, size=30, color=INK, jitter=1.0, font_path=F_HAND):
    """Draw word by word with small random offsets so it does not look stamped."""
    cx = x
    for word in text.split(" "):
        if not word:
            cx += int(size * 0.34)
            continue
        fs = size + random.randint(-1, 1)
        f = font(font_path, fs)
        dy = random.uniform(-1.6, 1.6) * jitter
        dx = random.uniform(-0.6, 0.9) * jitter
        d.text((cx + dx, y + dy), word, font=f, fill=color)
        cx += w_of(d, word, f) + int(size * 0.30) + random.randint(-1, 2)
    return cx

def rule(d, x0, y, x1, color=(150, 150, 150), w=1):
    d.line([(x0, y), (x1, y)], fill=color, width=w)

def wrap(d, text, f, maxw):
    out, line = [], ""
    for word in text.split():
        t = (line + " " + word).strip()
        if w_of(d, t, f) <= maxw:
            line = t
        else:
            out.append(line); line = word
    if line: out.append(line)
    return out

def build():
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    x0, x1 = MARGIN, W - MARGIN
    y = MARGIN

    # ---- pre-printed form ----
    t = "SAMPLE - MADE-UP DOCUMENT FOR DEMONSTRATION"
    f = font(F_PRINTB, 25)
    d.text(((W - w_of(d, t, f)) / 2, y), t, font=f, fill=PRINT); y += 46

    t = "FIRST INFORMATION REPORT"
    f = font(F_PRINTB, 34)
    d.text(((W - w_of(d, t, f)) / 2, y), t, font=f, fill=PRINT); y += 46

    t = "(Under Section 173 BNSS)"
    f = font(F_PRINT, 27)
    d.text(((W - w_of(d, t, f)) / 2, y), t, font=f, fill=PRINT); y += 56

    LH = 56  # line height

    def field(label, value, size=29, label_size=26):
        nonlocal y
        lw = printed(d, x0, y + 3, label, size=label_size)
        hx = x0 + lw + 14
        hand(d, hx, y - 6, value, size=size)
        rule(d, hx - 6, y + 40, x1, color=(190, 188, 182))
        y += LH

    field("1. District", "East Godavari")
    field("   Police Station", "Korukonda      Year  2026      FIR No. 5077      Date 05-11-2026")
    field("2. Act", "A.P. Prohibition Act, 1995      Sections  7-B r/w 8-A")
    field("3. a. Occurrence of offence: Date", "05-11-2026     Time 06:15 hrs")
    field("4. Type of Information", "Written")
    field("5. Place of Occurrence:", "")
    field("   b. Address", "Near the canal bund, Gadarada village,")
    field("", "Korukonda Mandal")
    field("6. Complainant / Informant: a. Name", "")
    field("", "K. Suresh, Excise Sub-Inspector,")
    field("", "P&E Station, Korukonda")

    printed(d, x0, y + 3, "7. Details of known / suspected / unknown accused with full particulars:", size=25)
    y += LH
    field("   i.", "Sample Person One S/o Sample Father,")
    field("", "aged 42 yrs, R/o Gadarada")
    field("   ii.", "Sample Person Two S/o Another Father,")
    field("", "aged 31 yrs, R/o Burugupudi")

    printed(d, x0, y + 3, "9. Particulars of properties:", size=25)
    y += LH
    field("", "30 Ltrs of ID liquor in three plastic cans;")
    field("", "200 Ltrs of FJ wash; Hero Splendor")
    field("", "motorcycle AP 05 CD 6789")

    printed(d, x0, y + 3, "12. FIR Contents:", size=25)
    y += LH
    narrative = ("On 05-11-2026 at 06:15 hrs, while on patrol near the canal bund of Gadarada "
                 "village, the complainant and staff found the accused in possession of 30 Ltrs "
                 "of ID liquor and 200 Ltrs of FJ wash, carried on the motorcycle, without any "
                 "licence or permit. A1 was arrested at the spot; A2 escaped.")
    fh = font(F_HAND, 29)
    for line in wrap(d, narrative, fh, x1 - x0 - 20):
        hand(d, x0 + 10, y - 6, line, size=29)
        rule(d, x0, y + 40, x1, color=(190, 188, 182))
        y += LH

    printed(d, x0, y + 3, "13. Action Taken:", size=25)
    y += LH
    field("", "Registered the case and took up the")
    field("", "investigation.")

    y += 18
    printed(d, x1 - 330, y, "Signature of the Officer", size=22)
    y += 30
    hand(d, x1 - 300, y, "K. Suresh", size=46, jitter=2.2, font_path=F_SIGN)
    y += 62
    printed(d, x1 - 330, y, "S.I. of Excise, Korukonda", size=22)

    t = "SAMPLE - MADE-UP DOCUMENT FOR DEMONSTRATION"
    f = font(F_PRINTB, 25)
    d.text(((W - w_of(d, t, f)) / 2, H - MARGIN - 20), t, font=f, fill=PRINT)
    return img

def scanify(img, rotate=0.0, blur=0.6, noise=10, quality=82, darken=1.0):
    if rotate:
        img = img.rotate(rotate, resample=Image.BICUBIC, expand=False, fillcolor=PAPER)
    img = img.filter(ImageFilter.GaussianBlur(blur))
    px = img.load()
    w, h = img.size
    for _ in range(int(w * h * 0.010)):
        x, y = random.randrange(w), random.randrange(h)
        v = random.randint(-noise, noise)
        r, g, b = px[x, y]
        px[x, y] = (max(0, min(255, int(r * darken) + v)),
                    max(0, min(255, int(g * darken) + v)),
                    max(0, min(255, int(b * darken) + v)))
    return img, quality

if __name__ == "__main__":
    os.makedirs("out", exist_ok=True)
    base = build()
    a, q = scanify(base.copy(), rotate=0.0, blur=0.5, noise=9, quality=86)
    a.save("out/06 FIR handwritten.jpg", quality=q, dpi=(DPI, DPI))
    b, q = scanify(base.copy(), rotate=-1.4, blur=0.9, noise=14, quality=74, darken=0.97)
    b.save("out/07 FIR handwritten phone photo.jpg", quality=q, dpi=(DPI, DPI))
    print("written", os.listdir("out"))
