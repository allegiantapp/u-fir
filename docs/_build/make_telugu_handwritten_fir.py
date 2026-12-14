# -*- coding: utf-8 -*-
"""Mock-up of a first information report HANDWRITTEN IN TELUGU, for testing the AI reading of handwriting.

The printed form is drawn in English with a small Telugu label; the entries are written by hand in Telugu.
Everything in it is made up. Telugu letters must be joined correctly, which the picture library used for the
English mock-up cannot do, so the page is drawn as a web page in Chrome and then made to look scanned or
photographed. Fonts: Timmana and Mallanna (Google Fonts, SIL Open Font Licence, in fonts/).

Run:  backend/.venv/Scripts/python.exe docs/_build/make_telugu_handwritten_fir.py   -> docs/_build/out/
"""
import html
import os
import random
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

random.seed(20261208)
HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe"
W, H = 1654, 2339                       # A4 at 200 dpi
INK = "#1c2a6e"                         # blue ballpoint
LH = 55                                 # line height


def hand(text: str, size: int = 33, strike: tuple[str, str] | None = None) -> str:
    """Words with small random tilts and offsets, so the writing does not look typeset."""
    out = []
    for word in text.split(" "):
        if not word:
            continue
        rot = random.uniform(-1.6, 1.6)
        dy = random.uniform(-2.5, 2.5)
        fs = size + random.choice([-1, 0, 0, 1, 2])
        sp = random.randint(8, 14)
        w = html.escape(word)
        if strike and word == strike[0]:
            # A figure struck out and rewritten beside it, as officers do.
            w = f'<s style="text-decoration-thickness:3px">{w}</s>&nbsp;{html.escape(strike[1])}'
        out.append(f'<span class="w" style="font-size:{fs}px;transform:translateY({dy:.1f}px) rotate({rot:.2f}deg);'
                   f'margin-right:{sp}px">{w}</span>')
    return "".join(out)


def row(label: str, te: str, value: str = "", indent: int = 0, **kw) -> str:
    lab = f'<span class="lab">{html.escape(label)}</span>' if label else ""
    tel = f'<span class="tel">{html.escape(te)}</span>' if te else ""
    val = f'<span class="val">{hand(value, **kw)}</span>' if value else ""
    return f'<div class="row" style="padding-left:{indent}px">{lab}{tel}{val}</div>'


def head(label: str, te: str) -> str:
    return f'<div class="row"><span class="lab">{html.escape(label)}</span><span class="tel">{html.escape(te)}</span></div>'


def page() -> str:
    narrative = [
        "08-12-2026 తేదీ ఉదయం 05:30 గంటలకు బూరుగుపూడి గ్రామ",
        "చెరువు గట్టు వద్ద గస్తీ నిర్వహిస్తుండగా, ఫిర్యాదుదారు మరియు",
        "సిబ్బంది, నిందితులు ఎటువంటి లైసెన్సు గాని పర్మిట్ గాని",
        "లేకుండా 20 లీటర్ల నాటుసారా మరియు 150 లీటర్ల బెల్లం",
        "ఊటను మోటార్ సైకిల్ పై తరలిస్తుండగా పట్టుకున్నారు.",
        "A1 ని అక్కడికక్కడే అరెస్టు చేయడమైనది; A2 పారిపోయాడు.",
    ]
    rows = [
        '<div class="sample">SAMPLE - MADE-UP DOCUMENT FOR DEMONSTRATION &nbsp;·&nbsp; నమూనా - కల్పిత పత్రం</div>',
        '<div class="title">FIRST INFORMATION REPORT</div>',
        '<div class="title-te">ప్రథమ సమాచార నివేదిక</div>',
        '<div class="sub">(Under Section 173 BNSS)</div>',
        row("1. District", "జిల్లా", "తూర్పు గోదావరి"),
        row("Police Station", "పోలీస్ స్టేషన్", "కోరుకొండ     Year 2026     FIR No. 5085     Date 08-12-2026", indent=30),
        row("2. Act", "చట్టం", "ఆం.ప్ర. మద్యనిషేధ చట్టం, 1995   సెక్షన్లు 7-B r/w 8-A"),
        row("3. a. Occurrence of offence: Date", "నేరం జరిగిన తేదీ", "08-12-2026   సమయం 05:30 గంటలు"),
        row("4. Type of Information", "సమాచార రకం", "వ్రాతపూర్వకం"),
        head("5. Place of Occurrence:", "సంఘటన స్థలం"),
        row("b. Address", "చిరునామా", "బూరుగుపూడి గ్రామం, చెరువు గట్టు వద్ద,", indent=30),
        row("", "", "కోరుకొండ మండలం", indent=60),
        head("6. Complainant / Informant: a. Name", "ఫిర్యాదుదారు"),
        row("", "", "కె. సురేష్, ఎక్సైజ్ సబ్-ఇన్స్‌పెక్టర్,", indent=60),
        row("", "", "ప్రొహిబిషన్ & ఎక్సైజ్ స్టేషన్, కోరుకొండ", indent=60),
        head("7. Details of known / suspected / unknown accused with full particulars:", "నిందితుల వివరాలు"),
        row("i.", "", "గుర్రం సత్తిబాబు, తండ్రి అప్పారావు, వయస్సు 38 సం.,", indent=30),
        row("", "", "నివాసం బూరుగుపూడి", indent=60),
        row("ii.", "", "కొండేటి నాగరాజు, తండ్రి సూర్యనారాయణ, వయస్సు 29 సం.,", indent=30),
        row("", "", "నివాసం గాదరాడ", indent=60),
        head("9. Particulars of properties:", "స్వాధీనం చేసిన ఆస్తి వివరాలు"),
        row("", "", "20 లీటర్ల నాటుసారా (రెండు ప్లాస్టిక్ క్యాన్లలో);", indent=30),
        row("", "", "120 లీటర్ల బెల్లం ఊట; బజాజ్ ప్లాటినా", indent=30, strike=("120", "150")),
        row("", "", "మోటార్ సైకిల్ నెం. AP 05 BQ 1234", indent=30),
        head("12. FIR Contents:", "ప్రథమ సమాచార వివరాలు"),
        *[row("", "", ln, indent=20) for ln in narrative],
        head("13. Action Taken:", "తీసుకున్న చర్య"),
        row("", "", "కేసు నమోదు చేసి దర్యాప్తు చేపట్టడమైనది.", indent=20),
        '<div class="sign"><div class="lab">Signature of the Officer / అధికారి సంతకం</div>'
        f'<div class="sig">{hand("కె. సురేష్", size=46)}</div>'
        '<div class="lab">S.I. of Excise, Korukonda</div></div>',
        '<div class="sample foot">SAMPLE - MADE-UP DOCUMENT FOR DEMONSTRATION &nbsp;·&nbsp; నమూనా - కల్పిత పత్రం</div>',
    ]
    return _html(rows)


def _html(rows: list[str]) -> str:
    fonts = (HERE / "fonts").as_uri()
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family: Hand; src: url('{fonts}/Timmana-Regular.ttf'); }}
@font-face {{ font-family: Hand2; src: url('{fonts}/Mallanna-Regular.ttf'); }}
html, body {{ margin: 0; background: #faf8f2; }}
.page {{ width: {W}px; height: {H}px; box-sizing: border-box; padding: 100px 140px 0; position: relative;
        font-family: 'Courier New', monospace; color: #18181a; }}
.sample {{ text-align: center; font-weight: bold; font-size: 25px; }}
.foot {{ position: absolute; left: 0; right: 0; bottom: 70px; }}
.title {{ text-align: center; font-weight: bold; font-size: 36px; margin-top: 18px; }}
.title-te {{ text-align: center; font-family: 'Nirmala UI', Gautami, sans-serif; font-size: 27px; }}
.sub {{ text-align: center; font-size: 27px; margin-bottom: 22px; }}
.row {{ height: {LH}px; display: flex; align-items: flex-end; border-bottom: 1.5px solid #c4c1b8; white-space: nowrap; }}
.lab {{ font-size: 25px; margin-right: 8px; padding-bottom: 8px; }}
.tel {{ font-family: 'Nirmala UI', Gautami, sans-serif; font-size: 19px; color: #333; margin-right: 18px; padding-bottom: 9px; }}
.tel::before {{ content: '('; }} .tel::after {{ content: ')'; }}
.val {{ font-family: Hand, Hand2, sans-serif; color: {INK}; padding-bottom: 4px; padding-left: 6px; }}
.w {{ display: inline-block; }}
.sign {{ margin: 18px 0 0 auto; width: 660px; }}
.sig {{ font-family: Hand, sans-serif; color: {INK}; height: 64px; padding-left: 40px; }}
</style></head><body><div class="page">{''.join(rows)}</div></body></html>"""


def statement() -> str:
    """Statement of LW3, the second mediator of the sample case folder (Korukonda, 05-11-2026), written by hand
    in Telugu on plain ruled paper. It agrees with the other papers of that made-up case."""
    lines = [
        "05-11-2026 తేదీ ఉదయం సుమారు 06:15 గంటలకు ఎక్సైజ్ సబ్-ఇన్స్‌పెక్టర్",
        "కె. సురేష్ గారు నన్ను మరియు బి. రాము ను మధ్యవర్తులుగా",
        "గాదరాడ గ్రామం కాలువ గట్టు వద్దకు పిలిచారు. అక్కడ A1 మరియు",
        "A2 ఒక మోటార్ సైకిల్ AP 05 CD 6789 పై మూడు ప్లాస్టిక్",
        "క్యాన్లలో 30 లీటర్ల నాటుసారా మరియు 200 లీటర్ల బెల్లం",
        "ఊట తో ఉన్నారు. మా సమక్షంలో 06:30 నుండి 07:45 గంటల",
        "వరకు జప్తు పంచనామా వ్రాశారు. నేను దాని పై సంతకం చేశాను.",
        "A1 ని 07:50 గంటలకు అరెస్టు చేశారు. A2 పారిపోయాడు.",
        "నేను చెప్పినది చదివి వినిపించగా సరిగా ఉన్నది.",
    ]
    rows = [
        '<div class="sample">SAMPLE - MADE-UP DOCUMENT FOR DEMONSTRATION &nbsp;·&nbsp; నమూనా - కల్పిత పత్రం</div>',
        '<div class="title">STATEMENT UNDER SECTION 180 BNSS</div>',
        '<div class="title-te">వాంగ్మూలం</div>',
        '<div class="sub">P&amp;E Station, Korukonda</div>',
        row("Statement of", "సాక్షి", "LW3 ఎం. సత్యం, తండ్రి వెంకన్న, వయస్సు 45 సం.,"),
        row("", "", "నివాసం గాదరాడ (రెండవ మధ్యవర్తి)", indent=60),
        row("Recorded on", "తేదీ", "06-11-2026   10:30 గంటలకు, కోరుకొండ స్టేషన్ లో"),
        head("Statement:", "వాంగ్మూలం"),
        *[row("", "", ln, indent=20) for ln in lines],
        '<div class="sign"><div class="lab">Signature of the witness / సాక్షి సంతకం</div>'
        f'<div class="sig">{hand("ఎం. సత్యం", size=46)}</div>'
        '<div class="lab">Recorded by: K. Suresh, S.I. of Excise</div></div>',
        '<div class="sample foot">SAMPLE - MADE-UP DOCUMENT FOR DEMONSTRATION &nbsp;·&nbsp; నమూనా - కల్పిత పత్రం</div>',
    ]
    return _html(rows)


def render(doc=None) -> Image.Image:
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "page.html"
        src.write_text((doc or page)(), encoding="utf-8")
        png = Path(tmp) / "page.png"
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
                        f"--user-data-dir={tmp}/prof", f"--window-size={W},{H}", f"--screenshot={png}", src.as_uri()],
                       check=True, capture_output=True, timeout=60)
        return Image.open(png).convert("RGB").copy()


def scan(img: Image.Image, rotate=0.0, blur=0.5, noise=9) -> Image.Image:
    if rotate:
        img = img.rotate(rotate, resample=Image.BICUBIC, expand=False, fillcolor=(250, 248, 242))
    img = img.filter(ImageFilter.GaussianBlur(blur))
    px = img.load()
    for _ in range(int(W * H * 0.010)):
        x, y = random.randrange(W), random.randrange(H)
        v = random.randint(-noise, noise)
        r, g, b = px[x, y]
        px[x, y] = (max(0, min(255, r + v)), max(0, min(255, g + v)), max(0, min(255, b + v)))
    return img


def _coeffs(src, dst):
    """Perspective coefficients mapping the output corners `dst` back to the input corners `src`."""
    import numpy as np

    m = []
    for (x, y), (u, v) in zip(dst, src):
        m.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        m.append([0, 0, 0, x, y, 1, -v * x, -v * y])
    a = np.array(m, dtype=float)
    b = np.array([c for p in src for c in p], dtype=float)
    return np.linalg.solve(a, b).tolist()


def phone_photo(img: Image.Image) -> Image.Image:
    """The page on a desk, photographed at a slight angle, with a shadow across one side."""
    cw, ch = 1500, 2000
    desk = Image.new("RGB", (cw, ch), (92, 74, 58))
    page_w, page_h = 1290, 1824
    small = img.resize((page_w, page_h), Image.LANCZOS)
    corners = [(118, 96), (1392, 132), (1420, 1930), (86, 1898)]  # where the page's corners land in the photo
    pts = [(0, 0), (page_w, 0), (page_w, page_h), (0, page_h)]
    warped = small.transform((cw, ch), Image.PERSPECTIVE, _coeffs(pts, corners), Image.BICUBIC)
    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).polygon(corners, fill=255)
    desk.paste(warped, (0, 0), mask)
    shade = Image.new("L", (cw, ch), 0)
    d = ImageDraw.Draw(shade)
    for i in range(420):  # darker towards the right edge
        d.line([(cw - 420 + i, 0), (cw - 420 + i, ch)], fill=int(i * 0.16))
    desk = Image.composite(Image.new("RGB", (cw, ch), (0, 0, 0)), desk, shade)
    return desk.filter(ImageFilter.GaussianBlur(0.8))


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    base = render()
    scan(base.copy()).save(OUT / "09 FIR handwritten Telugu.jpg", quality=86, dpi=(200, 200))
    phone_photo(scan(base.copy(), rotate=0.0, blur=0.3, noise=6)).save(OUT / "10 FIR handwritten Telugu phone photo.jpg", quality=80)
    st = render(statement)
    scan(st, rotate=-0.6, blur=0.6, noise=10).save(OUT / "08 Statement LW3 mediator (handwritten Telugu).jpg", quality=84, dpi=(200, 200))
    print("written:", sorted(p.name for p in OUT.iterdir()))
