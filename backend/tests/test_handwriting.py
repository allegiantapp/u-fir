"""Handwritten and Telugu papers read by an AI model that sees pictures. No network: a stand-in model is used."""

import io
import json

import pytest
from fastapi.testclient import TestClient

from test_dept import dept_world  # noqa: F401  (the department fixture)

ORIGINAL = [
    ("SAMPLE - MADE-UP DOCUMENT FOR DEMONSTRATION", []),
    ("FIRST INFORMATION REPORT", []),
    ("1. District తూర్పు గోదావరి", []),
    ("Police Station ఆల్ఫా Year 2026 Date 08-12-2026", []),
    ("2. Act ఆం.ప్ర. మద్యనిషేధ చట్టం, 1995 సెక్షన్లు 7-B r/w 8-A", []),
    ("3. a. Occurrence of offence: Date 08-12-2026 సమయం 05:30 గంటలు", []),
    ("5. Place of Occurrence: టెస్ట్‌పురం గ్రామం, చెరువు గట్టు వద్ద", []),
    ("i. గుర్రం సత్తిబాబు, తండ్రి అప్పారావు, వయస్సు 38 సం., నివాసం టెస్ట్‌పురం", ["సత్తిబాబు"]),
    ("9. ౨౦ లీటర్ల నాటుసారా; 150 లీటర్ల బెల్లం ఊట", []),
    ("A1 ని అక్కడికక్కడే అరెస్టు చేయడమైనది.", []),
]
ENGLISH = [
    "SAMPLE - MADE-UP DOCUMENT FOR DEMONSTRATION",
    "FIRST INFORMATION REPORT",
    "1. District East Godavari",
    "Police Station Alpha Year 2026 Date 08-12-2026",
    "2. Act: A.P. Prohibition Act, 1995, Sections 7-B r/w 8-A",
    "3. a. Occurrence of offence: Date 08-12-2026 Time 05:30 hrs",
    "5. Place of Occurrence: Near the tank bund, Testpuram village",
    "i. Gurram Sattibabu S/o Apparao, aged 38 yrs, R/o Testpuram",
    "9. 20 Ltrs of ID liquor; 150 Ltrs of FJ wash",  # 20 is written in Telugu numerals on the paper
    "A1 was arrested on the spot. The motorcycle AP 05 BQ 1234 was seized.",  # not on the paper: must be flagged
]


class SeeingModel:
    """Stands in for the AI model: returns a fixed reading of any picture, and remembers what it was sent."""

    def __init__(self, answer="ok"):
        from ufir import llm

        class _M(llm.LLMProvider):
            name = "fake-vision"

            def model_for(self, tier):
                return "fake-vision-1"

            def structured(self, **kw):
                return None

            def text(self, **kw):
                return ""

            def read_image(inner, *, system, prompt, image, media_type, schema, **kw):
                inner.sent.append((system, image, media_type))
                if answer == "refuse":
                    return None
                return schema(readable=True, language="Telugu and English", handwritten=True,
                              original=[{"text": t, "unsure": u} for t, u in ORIGINAL],
                              struck_out=["120 struck out, 150 written"], english=ENGLISH,
                              note="Clear page; one figure corrected.")

        self.model = _M()
        self.model.sent = []


def _picture(size=(400, 560), fmt="JPEG") -> bytes:
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", size, (250, 248, 242)).save(buf, fmt)
    return buf.getvalue()


def _client_for(username: str) -> TestClient:
    from ufir.api import app

    c = TestClient(app)
    c.headers["Authorization"] = f"Bearer {c.post('/api/auth/login', json={'username': username}).json()['token']}"
    return c


@pytest.fixture()
def seeing():
    from ufir import llm

    fake = SeeingModel()
    llm.set_provider(fake.model)
    yield fake.model
    llm.set_provider(None)


def test_with_the_model_off_the_officer_is_told_and_nothing_is_kept(dept_world):  # noqa: F811
    from ufir import scan

    before = {p.name for p in scan.scans_dir().iterdir()}
    sho = _client_for("sho_eg01")
    for path in ("/api/documents/read-scan?ai=true", "/api/papers/read?ai=true"):
        r = sho.post(path, files={"file": ("telugu.jpg", _picture(), "image/jpeg")})
        assert r.status_code == 503, r.text
        assert "Handwriting and Telugu need the AI model" in r.json()["detail"]
        assert "offline reader can still try" in r.json()["detail"]
    assert {p.name for p in scan.scans_dir().iterdir()} == before


def test_paid_model_without_approval_is_refused_before_any_call(dept_world):  # noqa: F811
    from ufir import llm
    from ufir.config import Settings
    from ufir.llm.claude import ClaudeProvider

    llm.set_provider(ClaudeProvider(Settings()))  # approval is false in the test settings
    try:
        r = _client_for("sho_eg01").post("/api/documents/read-scan?ai=true", files={"file": ("t.jpg", _picture(), "image/jpeg")})
    finally:
        llm.set_provider(None)
    assert r.status_code == 503 and "approved" in r.json()["detail"]


def test_a_telugu_page_is_read_checked_kept_and_fills_the_form(dept_world, seeing):  # noqa: F811
    from sqlalchemy import select

    from ufir import scan
    from ufir.db import session_scope
    from ufir.db.models import AuditLog, Village

    sho = _client_for("sho_eg01")
    r = sho.post("/api/documents/read-scan?ai=true", files={"file": ("telugu fir.jpg", _picture(), "image/jpeg")})
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["how"] == "ai_vision" and res["confidence"] is None
    assert res["text"].splitlines() == ENGLISH  # the English version is what the FIR reader works on
    ai = res["ai"]
    assert ai["model"] == "fake-vision-1" and ai["handwritten"] is True
    assert "గుర్రం సత్తిబాబు" in ai["original_text"] and res["telugu_characters"] > 50
    assert ai["unsure"] == [{"line": ORIGINAL[7][0], "words": ["సత్తిబాబు"]}]
    assert ai["struck_out"] == ["120 struck out, 150 written"]
    # Figures checked against the writing: 20 is there in Telugu numerals; the vehicle number is not there at all.
    assert "20" not in ai["figures_not_on_paper"]
    assert ai["figures_not_on_paper"] == ["1234"]  # ("05" is in 05:30)
    # The replay shows the writing as on the paper; unsure lines are marked.
    lines = res["layout"][0]["lines"]
    assert [ln["text"] for ln in lines] == [t for t, _ in ORIGINAL] and lines[7]["score"] < 0.8 and lines[0]["box"] is None
    # The FIR reader finds the facts in the English version.
    found = res["reading"]
    assert [p["name"] for p in found["accused"]] == ["Gurram Sattibabu"]
    assert [(x["quantity"], x["unit"]) for x in found["seizures"]] == [(20.0, "L"), (150.0, "L")]

    # The picture went to the model once, as JPEG, with the reading rules.
    assert len(seeing.sent) == 1 and seeing.sent[0][2] == "image/jpeg"
    assert "Telugu stays in Telugu script" in seeing.sent[0][0] and "Write nothing that is not on the page" in seeing.sent[0][0]

    # Kept as received, noted as read by the AI model, with the writing as on the paper.
    meta = json.loads((scan.scans_dir() / f"{res['scan_id']}.json").read_text(encoding="utf-8"))
    assert meta["how"] == "ai_vision" and meta["model"] == "fake-vision-1" and "గుర్రం" in meta["original_text"]
    assert meta["text"] == res["text"]
    with session_scope() as s:
        entry = s.scalars(select(AuditLog).where(AuditLog.action == "read_scan").order_by(AuditLog.id.desc())).first()
        assert entry.payload["how"] == "ai_vision" and entry.payload["model"] == "fake-vision-1"
        assert entry.payload["figures_not_on_paper"] == ["1234"]

    # "Start a case from this": the form is filled from the English version, sections included.
    p = sho.post("/api/documents/prefill", json={"text": res["text"], "scan_id": res["scan_id"]})
    assert p.status_code == 200, p.text
    f = p.json()["form"]
    assert f["sections_text"].startswith("7-B r/w 8-A")
    assert f["occurrence_time"] == "05:30 hrs" and f["sample"] is True
    with session_scope() as s:
        assert s.get(Village, f["village_id"]).name_en == "Testpuram"


def test_a_handwritten_case_paper_is_read_by_the_model(dept_world, seeing):  # noqa: F811
    sho = _client_for("sho_eg01")
    r = sho.post("/api/papers/read?ai=true", files={"file": ("08 Statement.png", _picture(fmt="PNG"), "image/png")})
    assert r.status_code == 200, r.text
    assert r.json()["how"] == "ai_vision" and r.json()["kind"] == "fir" and r.json()["ai"]["model"] == "fake-vision-1"
    assert seeing.sent[-1][2] == "image/png"
    # A Word file is never sent to the model, even with the box ticked.
    from docx import Document as Docx

    buf = io.BytesIO()
    d = Docx()
    d.add_paragraph("STATEMENT UNDER SECTION 180 BNSS")
    d.save(buf)
    n = len(seeing.sent)
    r = sho.post("/api/papers/read?ai=true", files={"file": ("s.docx", buf.getvalue(), "application/octet-stream")})
    assert r.status_code == 200 and r.json()["how"] == "docx" and len(seeing.sent) == n


def test_a_declined_reading_is_a_plain_answer():
    from ufir import handwriting, llm

    fake = SeeingModel(answer="refuse")
    llm.set_provider(fake.model)
    try:
        with pytest.raises(llm.LLMUnavailable, match="did not return a reading"):
            handwriting.read(_picture(), "x.jpg")
    finally:
        llm.set_provider(None)


def test_pictures_are_made_fit_for_the_model():
    import pymupdf
    from PIL import Image

    from ufir import handwriting

    big = handwriting._pictures(_picture((3000, 1200), "PNG"), "big.png")
    assert len(big) == 1 and big[0][1] == "image/jpeg" and max(Image.open(io.BytesIO(big[0][0])).size) == handwriting.MAX_EDGE
    small = _picture()
    assert handwriting._pictures(small, "a.jpg") == [(small, "image/jpeg")]  # sent as it is
    tif = handwriting._pictures(_picture(fmt="TIFF"), "a.tif")
    assert tif[0][1] == "image/jpeg"
    doc = pymupdf.open()
    for _ in range(4):
        doc.new_page()
    with pytest.raises(ValueError, match="up to 3 pages"):
        handwriting._pictures(doc.tobytes(), "long.pdf")
    with pytest.raises(ValueError, match="could not be opened"):
        handwriting._pictures(b"not a picture", "x.jpg")


def test_telugu_numerals_count_as_the_same_figures():
    from ufir.handwriting import figures_not_on_paper

    assert figures_not_on_paper("20 Ltrs at 05:30 hrs on 08-12-2026", "౨౦ లీటర్లు 05:30 08-12-2026") == []
    assert figures_not_on_paper("25 Ltrs", "౨౦ లీటర్లు") == ["25"]


def test_english_versions_of_bilingual_forms_are_understood():
    """What an English version of a handwritten bilingual form looks like: the entry on the line below its
    label, and the Telugu label's gloss in brackets."""
    from ufir import papers
    from ufir.extract import rules

    from ufir.synth.sample_scan import TEXT

    same_line = "6. Complainant/Informant: a. Name K. Suresh, Excise Sub-Inspector, P&E Station, Korukonda"
    assert same_line in TEXT
    fir = TEXT.replace(same_line, "6. Complainant/Informant: a. Name\nK. Suresh, Excise Sub-Inspector, P&E Station, Korukonda")
    assert rules.extract(fir).form["fields"]["complainant_name"].startswith("K. Suresh, Excise Sub-Inspector")
    # A sub-item on the next line is a label of its own, not the entry.
    fir2 = TEXT.replace(same_line, "6. Complainant/Informant: a. Name\nb. Father's/Husband's Name")
    assert not rules.extract(fir2).form["fields"]["complainant_name"]

    stmt = ("STATEMENT UNDER SECTION 180 BNSS\n"
            "Statement of (witness) LW3 M. Satyam, S/o Venkanna, aged 45 yrs, R/o Gadarada (second mediator)\n"
            "Recorded on (date) 06-11-2026 at 10:30 hrs, at Korukonda station\n")
    b = papers.analyse([{"name": "08 Statement.jpg", "text": stmt, "how": "ai_vision", "kind": "statement", "scan_id": "x"}])
    assert ("06-11-2026", "10:30", "Statement of M. Satyam recorded") in [(e["date"], e["time"], e["event"]) for e in b["timeline"]]
    assert [(p["label"], p["role"]) for p in b["people"] if p["name"] == "M. Satyam"] == [("LW3", "mediator")]
