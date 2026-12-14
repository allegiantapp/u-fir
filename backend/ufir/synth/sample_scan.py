"""A made-up typed report, drawn as if scanned, for the "Use a sample scan" button.

Every name in it is invented and the paper says SAMPLE at the top and bottom, so a case saved from it
is marked as sample and never counted with the department's register.

    python -m ufir.synth.sample_scan ../frontend/public/sample-scan.jpg
    python -m ufir.synth.sample_scan --tests ../frontend/public/sample-scans

`--tests` writes a set of test pictures for the live scan view: a clean scan, a tilted photocopy, a photo
taken with a phone on a desk, a second made-up case, and a scanned PDF (a picture inside a PDF).
"""

from __future__ import annotations

import random
import sys

TEXT = """SAMPLE - MADE-UP DOCUMENT FOR DEMONSTRATION
FIRST INFORMATION REPORT
(Under Section 173 BNSS)
1. District East Godavari Police Station Korukonda Year 2026 FIR No. ____ Date 05-11-2026
2. Act A.P. Prohibition Act, 1995 Sections 7-B r/w 8-A
3. a. Occurrence of offence: Date 05-11-2026 Time 06:15 hrs
4. Type of Information Written
5. Place of Occurrence: b. Address Near the canal bund, Gadarada village, Korukonda Mandal
6. Complainant/Informant: a. Name K. Suresh, Excise Sub-Inspector, P&E Station, Korukonda
7. Details of known/suspected/unknown accused with full particulars.
i. Sample Person One S/o Sample Father, aged 42 yrs, R/o Gadarada
ii. Sample Person Two S/o Another Father, aged 31 yrs, R/o Burugupudi
9. Particulars of properties: 30 Ltrs of ID liquor in three plastic cans; 200 Ltrs of FJ wash;
   Hero Splendor motorcycle AP 05 CD 6789
12. FIR Contents: On 05-11-2026 at 06:15 hrs, while on patrol near the canal bund of Gadarada
village, the complainant and staff found the accused in possession of 30 Ltrs of ID liquor and
200 Ltrs of FJ wash, carried on the motorcycle, without any licence or permit.
A1 was arrested at the spot; A2 escaped.
13. Action Taken: Registered the case and took up the investigation.
SAMPLE - MADE-UP DOCUMENT FOR DEMONSTRATION"""


TEXT2 = """SAMPLE - MADE-UP DOCUMENT FOR DEMONSTRATION
FIRST INFORMATION REPORT
(Under Section 173 BNSS)
1. District East Godavari Police Station Korukonda Year 2026 FIR No. ____ Date 18-11-2026
2. Act A.P. Excise Act, 1968 Sections 34(a)
3. a. Occurrence of offence: Date 18-11-2026 Time 19:40 hrs
4. Type of Information Written
5. Place of Occurrence: b. Address Bus shelter on the main road, Kotikesavaram village, Korukonda Mandal
6. Complainant/Informant: a. Name P. Lakshmi, Excise Sub-Inspector, P&E Station, Korukonda
7. Details of known/suspected/unknown accused with full particulars.
i. Sample Driver Three S/o Sample Elder, aged 35 yrs, R/o Kotikesavaram
9. Particulars of properties: 4.32 Ltrs of NDP liquor (24 bottles of 180 ml);
   auto rickshaw AP 05 TB 4521
12. FIR Contents: On 18-11-2026 at 19:40 hrs, while checking vehicles near the bus shelter of
Kotikesavaram village, the complainant and staff stopped an auto rickshaw and found the accused
in possession of 4.32 Ltrs of NDP liquor (24 bottles of 180 ml) brought from another State,
without any permit. A1 was arrested at the spot.
13. Action Taken: Registered the case and took up the investigation.
SAMPLE - MADE-UP DOCUMENT FOR DEMONSTRATION"""

# File name, what it shows. Every picture says SAMPLE at the top and bottom.
TESTS = [
    ("01 FIR clean scan.jpg", "A clean scan, straight on the page"),
    ("02 FIR tilted photocopy.jpg", "A tilted, specked photocopy"),
    ("03 FIR phone photo.jpg", "A photo taken with a phone on a desk: at an angle, with a shadow"),
    ("04 FIR second case.jpg", "A different made-up case: liquor from another State in an auto rickshaw"),
    ("05 FIR scanned PDF.pdf", "A scanned PDF: the picture inside a PDF, read by the text reader"),
]


def make(path: str) -> None:
    draw(TEXT, path, centred_head=3)


def _page(text: str, seed: int, angle: float, specks: int):
    """The paper as a greyscale picture (not yet saved)."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    font = ImageFont.truetype("cour.ttf", 22)
    bold = ImageFont.truetype("courbd.ttf", 24)
    lines = text.splitlines()
    w, h = 1700, 90 + 42 * len(lines)
    img = Image.new("L", (w, h), 243)
    d = ImageDraw.Draw(img)
    y = 45
    for i, line in enumerate(lines):
        centred = i < 3 or i == len(lines) - 1
        f = bold if centred else font
        x = (w - d.textlength(line, font=f)) / 2 if centred else 60
        d.text((x, y), line, fill=30, font=f)
        y += 42
    rnd = random.Random(seed)
    px = img.load()
    for _ in range(specks):
        x, yy = rnd.randrange(w), rnd.randrange(h)
        px[x, yy] = max(0, px[x, yy] - rnd.randrange(40, 110))
    return img.rotate(angle, expand=True, fillcolor=243).filter(ImageFilter.GaussianBlur(0.6))


def _phone_photo(page):
    """The page lying on a desk, photographed at a slight angle, with a shadow across one side."""
    import numpy as np
    from PIL import Image, ImageFilter

    pw, ph = page.size
    W, H = pw + 260, ph + 260
    yy, xx = np.mgrid[0:H, 0:W]
    desk = np.stack([110 + 25 * xx / W, 78 + 18 * xx / W, 52 + 10 * yy / H], axis=-1)  # brown, lighter to the right
    desk += np.random.default_rng(3).normal(0, 6, desk.shape)
    out = Image.fromarray(desk.clip(0, 255).astype("uint8"), "RGB")
    paper = page.convert("RGB")
    out.paste(paper, (130, 130))
    # Where the page corners land in the photo (top edge a little narrower: the phone was tilted).
    src = [(0, 0), (W, 0), (W, H), (0, H)]
    dst = [(70, 40), (W - 30, 90), (W - 10, H - 20), (20, H - 60)]
    a = []
    for (x, y), (u, v) in zip(dst, src):
        a.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        a.append([0, 0, 0, x, y, 1, -v * x, -v * y])
    coeffs = np.linalg.solve(np.array(a, float), np.array([c for p in src for c in p], float))
    out = out.transform((W, H), Image.PERSPECTIVE, tuple(coeffs), Image.BICUBIC, fillcolor=(60, 45, 35))
    shade = np.ones((H, W), float)
    shade *= 0.72 + 0.28 * np.clip(xx / (W * 0.55), 0, 1)  # the phone's shadow on the left
    arr = (np.asarray(out, float) * shade[..., None]).clip(0, 255).astype("uint8")
    return Image.fromarray(arr, "RGB").filter(ImageFilter.GaussianBlur(0.9))


def make_tests(folder: str) -> list[dict]:
    """Write the test pictures and an index of them into `folder`."""
    import json
    from pathlib import Path

    d = Path(folder)
    d.mkdir(parents=True, exist_ok=True)
    pages = {
        TESTS[0][0]: _page(TEXT, seed=11, angle=0.0, specks=6000),
        TESTS[1][0]: _page(TEXT, seed=12, angle=-2.2, specks=45000),
        TESTS[2][0]: _phone_photo(_page(TEXT, seed=13, angle=0.0, specks=4000)),
        TESTS[3][0]: _page(TEXT2, seed=14, angle=0.9, specks=25000),
    }
    for name, img in pages.items():
        img.convert("RGB").save(d / name, quality=84)
    _page(TEXT, seed=15, angle=0.5, specks=20000).convert("RGB").save(d / TESTS[4][0], "PDF", resolution=150)
    index = [{"file": f, "about": a} for f, a in TESTS]
    (d / "index.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
    return index


def draw(text: str, path: str, centred_head: int = 3, seed: int = 4) -> None:
    """Draw typed text as a slightly skewed, specked photocopy. The first lines and the last are centred."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    font = ImageFont.truetype("cour.ttf", 22)
    bold = ImageFont.truetype("courbd.ttf", 24)
    lines = text.splitlines()
    w, h = 1700, 90 + 42 * len(lines)
    img = Image.new("L", (w, h), 243)
    d = ImageDraw.Draw(img)
    y = 45
    for i, line in enumerate(lines):
        centred = i < centred_head or i == len(lines) - 1
        f = bold if centred else font
        x = (w - d.textlength(line, font=f)) / 2 if centred else 60
        d.text((x, y), line, fill=30, font=f)
        y += 42
    rnd = random.Random(seed)
    px = img.load()
    for _ in range(30000):  # specks, as on a photocopy
        x, yy = rnd.randrange(w), rnd.randrange(h)
        px[x, yy] = max(0, px[x, yy] - rnd.randrange(40, 110))
    img = img.rotate(0.7, fillcolor=243).filter(ImageFilter.GaussianBlur(0.6))
    img.convert("RGB").save(path, quality=82)


if __name__ == "__main__":
    if sys.argv[1] == "--tests":
        make_tests(sys.argv[2])
    else:
        make(sys.argv[1])
