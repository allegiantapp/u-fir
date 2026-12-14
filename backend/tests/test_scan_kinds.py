"""Scanned papers (read offline, start a case, kept with the case) and the kind of crime to expect per village."""

from fastapi.testclient import TestClient
from sqlalchemy import select

from test_dept import _user, dept_world  # noqa: F401  (the department fixture)


def _client_for(username: str) -> TestClient:
    from ufir.api import app

    c = TestClient(app)
    c.headers["Authorization"] = f"Bearer {c.post('/api/auth/login', json={'username': username}).json()['token']}"
    return c


def _paper() -> str:
    """The made-up sample paper, moved to a station and village that exist in the test register."""
    from ufir.synth.sample_scan import TEXT

    return (TEXT.replace("Gadarada", "Testpuram").replace("Korukonda Mandal", "Testmandal Mandal")
            .replace("Korukonda", "Alpha"))


def test_lines_are_rebuilt_from_word_boxes():
    from ufir import scan

    boxes = [[[300, 10], [400, 10], [400, 30], [300, 30]], [[10, 12], [200, 12], [200, 32], [10, 32]],
             [[10, 60], [150, 60], [150, 80], [10, 80]]]
    lines = scan._lines(boxes, ["Station", "Police", "FIR"], [0.99, 0.95, 0.5])
    assert [t for t, _ in lines] == ["Police Station", "FIR"]
    assert lines[1][1] == 0.5


def test_a_paper_fills_the_register_form_for_the_officer_to_check(dept_world):  # noqa: F811
    from ufir import scan
    from ufir.db import session_scope
    from ufir.db.models import Village

    with session_scope() as s:
        out = scan.prefill(s, _user(s, "sho_eg01"), _paper())
        f = out["form"]
        assert f["sample"] is True  # the paper says it is made up
        assert f["registered_on"] == "2026-11-05" and f["occurrence_time"] == "06:15 hrs"
        assert s.get(Village, f["village_id"]).name_en == "Testpuram"
        assert f["sections_text"].startswith("7-B r/w 8-A")
        assert [a["status"] for a in f["accused"]] == ["arrested", "to_be_arrested"]
        assert [(x["quantity"], x["unit"]) for x in f["seizures"]][:2] == [(30, "L"), (200, "L")]
        assert "AP 05 CD 6789" in str(f["vehicles"])
        assert "made-up document" not in (f["facts"] or "").lower()
        assert out["check"], "the officer is always told what to check"
        # The machine reading of a scan often gives "Al" for "A1".
        f2 = scan.prefill(s, _user(s, "sho_eg01"), _paper().replace("A1 was arrested", "Al was arrested"))["form"]
        assert [a["status"] for a in f2["accused"]] == ["arrested", "to_be_arrested"]
        s.rollback()


def test_scan_is_read_kept_and_only_its_uploader_or_case_readers_can_open_it(dept_world, tmp_path):  # noqa: F811
    from ufir import casefile, register
    from ufir.db import session_scope
    from ufir.db.models import Document
    from ufir.register import CaseIn
    from ufir.synth.sample_scan import make

    jpg = tmp_path / "paper.jpg"
    make(str(jpg))
    sho = _client_for("sho_eg01")
    r = sho.post("/api/documents/read-scan", files={"file": ("paper.jpg", jpg.read_bytes(), "image/jpeg")})
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["how"] == "ocr" and res["confidence"] > 0.9
    assert "FIRST INFORMATION REPORT" in res["text"] and "AP 05 CD 6789" in res["text"]
    sid = res["scan_id"]

    assert sho.get(f"/api/scans/{sid}").status_code == 200
    assert _client_for("pc_skl01").get(f"/api/scans/{sid}").status_code in (403, 404)
    assert sho.get("/api/scans/not-a-scan").status_code in (400, 404)

    pre = sho.post("/api/documents/prefill", json={"text": _paper(), "scan_id": sid}).json()
    assert pre["form"]["scan_id"] == sid

    with session_scope() as s:
        user = _user(s, "sho_eg01")
        case = register.create(s, user, CaseIn(**pre["form"]))
        doc = s.scalar(select(Document).where(Document.case_id == case.id, Document.doc_type == "scan"))
        assert doc is not None and doc.sha256 == sid and doc.extracted_by == "ocr"
        hl = casefile.highlights(s, doc)
        assert hl, "the scan text is marked up like any other paper"
        s.rollback()


def test_the_reading_pipeline_leaves_scans_alone():
    import inspect

    from ufir.extract import pipeline

    assert 'doc_type != "scan"' in inspect.getsource(pipeline.run)


def test_kind_of_crime_is_tested_against_a_simple_rule(dept_world):  # noqa: F811
    from ufir import kinds, reports
    from ufir.config import get_settings
    from ufir.db import session_scope

    with session_scope() as s:
        out = kinds.run(s, get_settings(), "test")
        assert "error" not in out, out
        for key in ("model_result", "simple_rule_result", "verdict", "limits", "expected_month"):
            assert key in out
        # The test register only ever had ID liquor booked. Its last month (September) is unfinished, so it is
        # not used: Betapuram, whose cases are all in September, honestly has nothing to go on.
        rows = {r["name"]: r for r in reports.villages(s, _user(s, "commissioner_dept"), limit=50)["items"]}
        assert rows["Testpuram"]["expected_kind"] == {"kind": "Illicitly Distilled - Liquor", "share": 1.0}
        assert rows["Betapuram"]["expected_kind"] is None
        e = kinds.expected(rows["Testpuram"]["village_id"])
        assert e["based_on_cases"] == 6 and e["month"] == "September 2026"
        # The sample data set never gets one.
        assert all(r["expected_kind"] is None for r in reports.villages(s, _user(s, "sho_skl01"))["items"])
