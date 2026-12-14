"""All the papers of one case read together into a brief (ufir.papers), on the made-up sample folder."""

import pytest
from sqlalchemy import select

from test_dept import _user, dept_world  # noqa: F401  (the department fixture)
from test_scan_kinds import _client_for


def _typed_docs():
    """The sample folder's papers as text (the two scans typed, so no text reader is needed here)."""
    from ufir.synth import sample_bundle as b

    return [
        {"name": "01 FIR (scanned).jpg", "text": b.FIR_TEXT.replace("A1 was arrested", "Al was arrested"), "how": "ocr"},
        {"name": "02 Seizure mahazar.pdf", "text": b.MAHAZAR, "how": "pdf_text"},
        {"name": "03 Arrest memo A1.docx", "text": "\n".join(b.ARREST_MEMO), "how": "docx"},
        {"name": "04 Statement LW1 complainant.docx", "text": "\n".join(b.STATEMENT_LW1), "how": "docx"},
        {"name": "05 Statement LW2 mediator (scanned).jpg", "text": b.STATEMENT_LW2, "how": "ocr"},
        {"name": "06 Chemical examiner report.pdf", "text": b.CHEMICAL, "how": "pdf_text"},
        {"name": "07 Property seized.xlsx", "text": "30 Ltrs of ID liquor (pr no.: PR 61/2026)\n200 Ltrs of FJ wash", "how": "xlsx"},
    ]


def test_each_paper_is_recognised_by_its_heading():
    from ufir import papers

    kinds = [papers.classify(d["text"], d["name"]) for d in _typed_docs()]
    assert kinds == ["fir", "mahazar", "arrest_memo", "statement", "statement", "chemical_report", "property_sheet"]
    assert papers.classify("Some letter about leave", "letter.pdf") == "other"


def test_the_brief_finds_what_disagrees_and_what_is_missing():
    from ufir import papers

    b = papers.analyse(_typed_docs())
    assert b["sample"] is True and "fixed rules" in b["answered_by"]
    people = {p["name"]: p for p in b["people"]}
    assert people["Sample Person One"]["label"] == "A1" and people["Sample Person One"]["status"] == "arrested"
    assert people["Sample Person Two"]["status"] == "to be arrested"
    assert people["K. Suresh"]["role"] == "complainant"
    assert {people["B. Ramu"]["role"], people["M. Satyam"]["role"]} == {"mediator"}
    assert len([p for p in b["people"] if p["role"] == "accused"]) == 2  # no half-names counted as more people

    liquor = next(s for s in b["seizures"] if s["item"] == "ID liquor")
    assert liquor["quantity"] == 30 and not liquor["agreed"]
    differs = [c["text"] for c in b["checks"] if c["level"] == "differs"]
    assert differs == ["ID liquor: paper 5 says 25 L, but papers 1, 2, 4, 7 say 30 L."]
    missing = {n["paper"] for n in b["needed_papers"] if not n["present"]}
    assert missing == {"Remand report", "Statement of mediator LW3 M. Satyam", "Vehicle owner details (RC)"}
    assert any("still to be arrested" in c["text"] for c in b["checks"] if c["level"] == "pending")

    assert [x["sample"] for x in b["lab"]] == ["A", "B"] and all(x["supports_case"] for x in b["lab"])
    assert b["timeline"][0] == {"date": "05-11-2026", "time": "06:15", "event": "Offence found", "papers": [1]}
    assert b["timeline"][-1]["event"] == "Chemical examiner's report issued"
    assert "Charged under 7-B r/w 8-A of AP Prohibition Act, 1995." in b["summary"]
    assert {"label": "Sections", "value": "7-B r/w 8-A of AP Prohibition Act, 1995", "papers": [1, 3]} in b["facts"]


def test_word_and_excel_papers_are_read(tmp_path):
    from ufir import papers
    from ufir.synth.sample_bundle import make

    make(str(tmp_path))
    memo = papers.read((tmp_path / "03 Arrest memo A1.docx").read_bytes(), "03 Arrest memo A1.docx")
    assert memo["kind"] == "arrest_memo" and memo["how"] == "docx" and "07:50 hrs" in memo["text"]
    sheet = papers.read((tmp_path / "07 Property seized.xlsx").read_bytes(), "07 Property seized.xlsx")
    assert sheet["kind"] == "property_sheet" and "30 Ltrs of ID liquor" in sheet["text"]
    with pytest.raises(papers.PaperError):
        papers.read(b"", "empty.txt")


def test_papers_uploaded_become_a_case_with_every_paper_kept(dept_world, tmp_path):  # noqa: F811
    from ufir import register
    from ufir.db import session_scope
    from ufir.db.models import Document
    from ufir.register import CaseIn
    from ufir.synth import sample_bundle as b

    files = [("01 FIR.txt", b.FIR_TEXT.replace("Korukonda", "Alpha").replace("Gadarada", "Testpuram")),
             ("02 Mahazar.txt", b.MAHAZAR), ("03 Statement.txt", b.STATEMENT_LW2)]
    sho = _client_for("sho_eg01")
    ids = []
    for name, text in files:
        r = sho.post("/api/papers/read", files={"file": (name, text.encode(), "text/plain")})
        assert r.status_code == 200, r.text
        ids.append(r.json()["scan_id"])
    assert sho.post("/api/papers/brief", json={"scan_ids": ids}).json()["checks"]
    # Another officer cannot use papers they did not upload.
    assert _client_for("pc_skl01").post("/api/papers/brief", json={"scan_ids": ids}).status_code in (403, 404)
    # The AI version is refused in plain words while the model is off.
    r = sho.post("/api/papers/brief", json={"scan_ids": ids, "ai": True})
    assert r.status_code == 409 and "switched off" in r.json()["detail"]

    pre = sho.post("/api/papers/prefill", json={"scan_ids": ids}).json()
    assert pre["form"]["scan_id"] == ids[0] and pre["form"]["scan_ids"] == ids
    with session_scope() as s:
        case = register.create(s, _user(s, "sho_eg01"), CaseIn(**pre["form"]))
        kept = s.scalars(select(Document.sha256).where(Document.case_id == case.id, Document.doc_type == "scan")).all()
        assert sorted(kept) == sorted(ids)
        s.commit()
        case_id = case.id
    brief = sho.get(f"/api/cases/{case_id}/papers-brief").json()
    assert len(brief["papers"]) == 3 and brief["crime_key"].startswith("EG-PS01/")
    detail = sho.get(f"/api/cases/{case_id}").json()
    assert {d["title"] for d in detail["documents"]} >= {"FIR · 01 FIR.txt", "Seizure mahazar · 02 Mahazar.txt"}
    assert detail["case"]["sample"] is True
    # The case is marked Sample (the papers say so) and entered in u-FIR, so no register count changes.


def test_ai_brief_is_checked_against_the_papers():
    from ufir import llm, papers

    class FakeModel(llm.LLMProvider):
        name = "fake"

        def model_for(self, tier):
            return "fake-model-1"

        def structured(self, **kwargs):
            return None

        def text(self, *, system, prompt, **kwargs):
            self.seen = (system, prompt)
            return "On 05-11-2026 at 06:15 hrs, 30 L of ID liquor was seized [1]. The mediator says 40 L [5]."

    docs = _typed_docs()
    with pytest.raises(llm.LLMUnavailable, match="switched off"):
        papers.ai_brief(docs)
    fake = FakeModel()
    llm.set_provider(fake)
    try:
        out = papers.ai_brief(docs)
    finally:
        llm.set_provider(None)
    assert out["model"] == "fake-model-1" and out["figures_not_in_papers"] == ["40"]
    assert "Use only what the papers say" in fake.seen[0] and "[5] 05 Statement LW2" in fake.seen[1]


def test_the_same_paper_uploaded_by_two_officers_works_for_both(dept_world):  # noqa: F811
    """A paper is kept once by its content; a second officer who sends the same file may use it too,
    while an officer who never sent it still may not."""
    import uuid

    from test_scan_kinds import _client_for

    text = f"SEIZURE MAHAZAR\nPrepared at the spot. Reference {uuid.uuid4()}\n".encode()
    ids = {}
    for who in ("sho_eg01", "sho_skl01"):
        c = _client_for(who)
        r = c.post("/api/papers/read", files={"file": ("mahazar.txt", text, "text/plain")})
        assert r.status_code == 200, r.text
        ids[who] = r.json()["scan_id"]
        assert c.post("/api/papers/brief", json={"scan_ids": [ids[who]]}).status_code == 200, who
    assert ids["sho_eg01"] == ids["sho_skl01"]
    assert _client_for("pc_skl01").post("/api/papers/brief", json={"scan_ids": [ids["sho_eg01"]]}).status_code in (403, 404)
