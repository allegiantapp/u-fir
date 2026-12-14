"""The live scan view: where each line sits on the page, the test pictures, PDF pages as pictures, and the
brief so far while the papers of a case are still being read."""

from sqlalchemy import func, select

from test_dept import dept_world  # noqa: F401  (the department fixture)
from test_scan_kinds import _client_for


def test_lines_keep_where_they_sit_on_the_page():
    from ufir import scan

    boxes = [[[100, 50], [300, 50], [300, 80], [100, 80]],   # "Station" (left)
             [[320, 52], [500, 52], [500, 82], [320, 82]],   # "Police" (same line, right)
             [[100, 150], [260, 150], [260, 180], [100, 180]]]
    lines = scan._group(boxes, ["Station", "Police", "FIR"], [0.99, 0.6, 0.9], 1000, 200)
    assert [ln["text"] for ln in lines] == ["Station Police", "FIR"]
    assert lines[0]["box"] == [0.1, 0.25, 0.5, 0.41] and lines[0]["score"] == 0.6
    assert lines[1]["box"] == [0.1, 0.75, 0.26, 0.9]
    assert scan._lines(boxes, ["Station", "Police", "FIR"], [0.99, 0.6, 0.9]) == [("Station Police", 0.6), ("FIR", 0.9)]


def test_the_test_pictures_are_read_and_placed(tmp_path):
    """Two of the five: the phone photo (at an angle, with a shadow) and the scanned PDF."""
    from ufir import scan
    from ufir.extract import rules
    from ufir.synth.sample_scan import TESTS, make_tests

    index = make_tests(str(tmp_path))
    assert [x["file"] for x in index] == [f for f, _ in TESTS] and all((tmp_path / f).exists() for f, _ in TESTS)
    for name in ("03 FIR phone photo.jpg", "05 FIR scanned PDF.pdf"):
        res = scan.read((tmp_path / name).read_bytes(), name)
        assert res["how"] == "ocr" and res["confidence"] > 0.9
        lines = res["layout"][0]["lines"]
        assert len(lines) == res["lines"] and lines[0]["text"].startswith("SAMPLE")
        assert all(0 <= v <= 1 for ln in lines for v in ln["box"])
        tops = [ln["box"][1] for ln in lines]
        assert tops == sorted(tops) and tops[-1] - tops[0] > 0.5  # top to bottom, spread down the page
        ex = rules.extract(res["text"])
        assert [p.name for p in ex.persons] == ["Sample Person One", "Sample Person Two"]
        assert {(x.item, x.quantity_std) for x in ex.seizures} == {("id_liquor", 30.0), ("fermented_wash", 200.0)}


def test_pdf_pages_and_layout_through_the_api(dept_world, tmp_path):  # noqa: F811
    from ufir.db import session_scope
    from ufir.db.models import AuditLog
    from ufir.synth.sample_bundle import make

    make(str(tmp_path))
    sho = _client_for("sho_eg01")
    pdf = sho.post("/api/papers/read", files={"file": ("02 Seizure mahazar.pdf", (tmp_path / "02 Seizure mahazar.pdf").read_bytes(), "application/pdf")})
    assert pdf.status_code == 200, pdf.text
    p = pdf.json()
    assert p["kind"] == "mahazar" and p["how"] == "pdf_text"
    assert p["layout"][0]["lines"][0]["box"] is not None and "MAHAZAR" in p["layout"][0]["lines"][1]["text"]
    page = sho.get(f"/api/scans/{p['scan_id']}/page/1")
    assert page.status_code == 200 and page.headers["content-type"] == "image/png" and page.content[:4] == b"\x89PNG"
    assert sho.get(f"/api/scans/{p['scan_id']}/page/9").status_code == 404
    assert _client_for("pc_skl01").get(f"/api/scans/{p['scan_id']}/page/1").status_code == 404

    memo = sho.post("/api/papers/read", files={"file": ("03 Arrest memo A1.docx", (tmp_path / "03 Arrest memo A1.docx").read_bytes(),
                                                        "application/octet-stream")}).json()
    assert memo["layout"][0]["lines"][0]["box"] is None and memo["layout"][0]["lines"][0]["text"]
    assert sho.get(f"/api/scans/{memo['scan_id']}/page/1").status_code == 400  # a Word file has no pages to draw

    def briefs():
        with session_scope() as s:
            return s.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.action == "papers_brief"))

    before = briefs()
    sofar = sho.post("/api/papers/brief", json={"scan_ids": [p["scan_id"]], "partial": True})
    assert sofar.status_code == 200 and sofar.json()["papers"][0]["kind"] == "mahazar"
    assert briefs() == before  # the brief so far is not recorded; each paper's reading already is
    sho.post("/api/papers/brief", json={"scan_ids": [p["scan_id"], memo["scan_id"]]})
    assert briefs() == before + 1


def test_words_run_together_on_photos_get_their_spaces_back():
    from ufir import scan

    assert scan.tidy("FIRSTINFORMATIONREPORT") == "FIRST INFORMATION REPORT"
    assert scan.tidy("Sections 7-Br/w 8-A") == "Sections 7-B r/w 8-A"
    assert scan.tidy("FIR No. Date05-11-2026 Time06:15") == "FIR No. Date 05-11-2026 Time 06:15"
    assert scan.tidy("Sections 7-B r/w 8-A of the Act") == "Sections 7-B r/w 8-A of the Act"  # already right: unchanged
