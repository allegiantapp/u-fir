"""Summary, questions and next steps (ufir.guidance): every suggestion carries a reason that is true of the
record, the panel never breaks the screen it sits on, and a failing AI model leaves the rules' answer."""

from test_dept import dept_world  # noqa: F401  (the department fixture)
from test_papers import _typed_docs
from test_scan_kinds import _client_for


def _every_item_has_a_reason(g: dict) -> None:
    assert g["summary"]
    for item in g["questions"] + g["actions"]:
        assert item["text"].strip() and item["why"].strip(), item


def test_an_empty_record_gives_a_short_panel_not_an_error():
    from ufir import guidance

    g = guidance.advise(guidance.Facts())
    assert g["summary"] and isinstance(g["questions"], list) and isinstance(g["actions"], list)
    assert g["model"] is None


def test_the_fir_panel_gives_reasons_true_of_the_fir():
    from ufir import guidance
    from ufir.api import _reading
    from ufir.synth import sample_bundle as b

    g = guidance.for_reading(_reading(b.FIR_TEXT), b.FIR_TEXT)
    _every_item_has_a_reason(g)
    text = " ".join(i["text"] for i in g["questions"] + g["actions"])
    # Wash was seized, so where it was made is asked about ...
    assert "jaggery" in text
    # ... but the reason quotes what was seized, not a booking the FIR does not make.
    why = " ".join(i["why"] for i in g["questions"])
    assert "booked as illicit distillation" not in why
    # The vehicle in the FIR needs its owner before confiscation.
    assert any("registered owner" in i["text"] for i in g["actions"])


def test_the_papers_panel_says_each_missing_paper_once():
    from ufir import guidance, papers

    g = guidance.for_brief(papers.analyse(_typed_docs()[:3]))
    _every_item_has_a_reason(g)
    texts = [i["text"] for i in g["actions"]]
    assert len(texts) == len(set(texts))
    mediator_lines = [t for t in texts if "mediator" in t.lower() and "statement" in t.lower()]
    names = [t.split("mediator", 1)[1] for t in mediator_lines]
    assert len(names) == len(set(n.strip(" .") for n in names)), mediator_lines
    # The mahazar says samples were drawn, so the panel does not ask for one to be drawn.
    assert not any(t.startswith("Draw a sample") for t in texts)


def test_a_failing_model_leaves_the_rules_answer_with_a_note(monkeypatch):
    from ufir import guidance

    def boom(*a, **k):
        raise TimeoutError("network timed out")

    monkeypatch.setattr(guidance, "ai_advise", boom)
    f = guidance.Facts(seizures=[{"item": "ID liquor", "quantity": 40, "unit": "L"}])
    g = guidance.advise_both(f, ai=True)
    assert g["model"] is None and "network timed out" in g["note"]
    assert g["questions"]  # the rules' questions are still there


def test_the_api_carries_the_panel_and_the_ai_call_falls_back(dept_world):  # noqa: F811
    from ufir.synth import sample_bundle as b

    sho = _client_for("sho_eg01")
    r = sho.post("/api/documents/read-fir", json={"text": b.FIR_TEXT})
    assert r.status_code == 200 and r.json()["guidance"]["questions"]

    # The model is off in tests: the AI call answers with the rules' panel and says why.
    r = sho.post("/api/guidance/ai", json={"kind": "reading", "text": b.FIR_TEXT})
    assert r.status_code == 200, r.text
    assert r.json()["model"] is None and r.json()["note"]

    ids = []
    for name, text in (("01 FIR.txt", b.FIR_TEXT), ("02 Mahazar.txt", b.MAHAZAR)):
        ids.append(sho.post("/api/papers/read", files={"file": (name, text.encode(), "text/plain")}).json()["scan_id"])
    brief = sho.post("/api/papers/brief", json={"scan_ids": ids}).json()
    assert brief["guidance"]["actions"]
    # Another officer cannot have the model read papers they did not upload.
    assert _client_for("pc_skl01").post("/api/guidance/ai", json={"kind": "brief", "scan_ids": ids}).status_code in (403, 404)
    assert sho.post("/api/guidance/ai", json={"kind": "nonsense"}).status_code == 400


def test_a_case_file_has_its_panel(dept_world):  # noqa: F811
    from sqlalchemy import select

    from ufir.db import session_scope
    from ufir.db.models import Case

    with session_scope() as s:
        case_id = s.scalar(select(Case.id).where(Case.station_id == "EG-PS01").limit(1))
    sho = _client_for("sho_eg01")
    r = sho.get(f"/api/cases/{case_id}/guidance")
    assert r.status_code == 200, r.text
    _every_item_has_a_reason(r.json())
    # A case outside the officer's scope is not shown.
    assert _client_for("pc_skl01").get(f"/api/cases/{case_id}/guidance").status_code in (403, 404)


def test_a_case_to_do_list_is_kept_ticked_and_audited(dept_world):  # noqa: F811
    from sqlalchemy import select

    from test_dept import _entry, _user
    from ufir import register
    from ufir.db import session_scope
    from ufir.db.models import AuditLog

    with session_scope() as s:
        case_id = register.create(s, _user(s, "sho_eg01"), _entry()).id
        s.commit()
    sho, constable = _client_for("sho_eg01"), _client_for("pc_eg01")
    panel = sho.get(f"/api/cases/{case_id}/guidance").json()
    assert panel["todo"] is None
    items = [{"kind": "question", "text": q["text"], "why": q["why"]} for q in panel["questions"]] + \
            [{"kind": "action", "text": a["text"], "why": a["why"]} for a in panel["actions"]]

    # A constable reads the case but does not keep its list.
    assert constable.post(f"/api/cases/{case_id}/todo", json={"items": items}).status_code == 403
    made = sho.post(f"/api/cases/{case_id}/todo", json={"items": items, "made_from": "fixed rules"})
    assert made.status_code == 200, made.text
    todo = made.json()
    assert len(todo["items"]) == len(items) and not any(x["done"] for x in todo["items"])
    assert todo["items"][0]["why"]  # the reason goes onto the list with the item
    # A second list is refused rather than written over the first.
    assert sho.post(f"/api/cases/{case_id}/todo", json={"items": items}).status_code == 409

    ticked = sho.patch(f"/api/cases/{case_id}/todo/1", json={"done": True}).json()
    assert ticked["items"][0]["done"] and ticked["items"][0]["done_by"] == "sho_eg01" and ticked["items"][0]["done_at"]
    assert sho.patch(f"/api/cases/{case_id}/todo/999", json={"done": True}).status_code == 409

    # The list is returned with the panel, and survives an edit of the draft entry.
    with session_scope() as s:
        from ufir.db.models import Case
        register.update(s, _user(s, "sho_eg01"), s.get(Case, case_id), _entry(facts="Edited facts of the case."))
        s.commit()
    again = sho.get(f"/api/cases/{case_id}/guidance").json()["todo"]
    assert again and again["items"][0]["done"] is True

    unticked = sho.patch(f"/api/cases/{case_id}/todo/1", json={"done": False}).json()
    assert unticked["items"][0]["done"] is False and unticked["items"][0]["done_by"] is None
    assert sho.delete(f"/api/cases/{case_id}/todo").status_code == 200
    assert sho.get(f"/api/cases/{case_id}/guidance").json()["todo"] is None

    with session_scope() as s:
        actions = s.scalars(select(AuditLog.action).where(AuditLog.entity == "case", AuditLog.entity_id == str(case_id))).all()
    for a in ("todo_create", "todo_done", "todo_undone", "todo_remove"):
        assert a in actions, (a, actions)


def test_officers_feedback_is_kept_with_the_case(dept_world):  # noqa: F811
    from sqlalchemy import select

    from test_dept import _entry, _user
    from ufir import register
    from ufir.db import session_scope
    from ufir.db.models import AuditLog, Case

    with session_scope() as s:
        case_id = register.create(s, _user(s, "sho_eg01"), _entry()).id
        s.commit()
    sho, constable = _client_for("sho_eg01"), _client_for("pc_eg01")
    assert sho.get(f"/api/cases/{case_id}/feedback").json() == []
    assert sho.post(f"/api/cases/{case_id}/feedback", json={"text": "   "}).status_code == 400

    first = sho.post(f"/api/cases/{case_id}/feedback", json={"text": "Supplier question was useful."})
    assert first.status_code == 200, first.text
    # A constable who can open the case adds to it; the first entry is kept as it was.
    rows = constable.post(f"/api/cases/{case_id}/feedback", json={"text": "Mediators traced."}).json()
    assert [(r["id"], r["by"], r["text"]) for r in rows] == [
        (1, "sho_eg01", "Supplier question was useful."), (2, "pc_eg01", "Mediators traced.")]
    assert all(r["at"] for r in rows)
    # An officer of another station cannot see or add to it.
    assert _client_for("pc_skl01").post(f"/api/cases/{case_id}/feedback", json={"text": "x"}).status_code in (403, 404)

    with session_scope() as s:  # editing the draft entry keeps the feedback
        register.update(s, _user(s, "sho_eg01"), s.get(Case, case_id), _entry(facts="Edited."))
        s.commit()
    assert len(sho.get(f"/api/cases/{case_id}/feedback").json()) == 2
    with session_scope() as s:
        n = len(s.scalars(select(AuditLog).where(AuditLog.action == "case_feedback",
                                                 AuditLog.entity_id == str(case_id))).all())
    assert n == 2


def test_the_to_do_list_can_be_edited_added_to_and_trimmed(dept_world):  # noqa: F811
    from sqlalchemy import select

    from test_dept import _entry, _user
    from ufir import register
    from ufir.db import session_scope
    from ufir.db.models import AuditLog

    with session_scope() as s:
        case_id = register.create(s, _user(s, "sho_eg01"), _entry()).id
        s.commit()
    sho, constable = _client_for("sho_eg01"), _client_for("pc_eg01")
    sho.post(f"/api/cases/{case_id}/todo", json={"items": [
        {"kind": "question", "text": "Ask who supplied the liquor.", "why": "No supplier recorded."},
        {"kind": "action", "text": "Send the sample to the lab.", "why": "No report yet."}]})

    # New wording; the old is kept in the audit trail.
    t = sho.put(f"/api/cases/{case_id}/todo/1", json={"text": "Ask A1 who supplied the liquor and at what price.",
                                                      "why": "No supplier recorded."}).json()
    assert t["items"][0]["text"].startswith("Ask A1") and t["items"][0]["edited_by"] == "sho_eg01"
    assert sho.put(f"/api/cases/{case_id}/todo/1", json={"text": "  "}).status_code == 409

    # The officer's own item, with or without a reason.
    t = sho.post(f"/api/cases/{case_id}/todo/items", json={"kind": "action", "text": "Visit the still site again."}).json()
    mine = t["items"][-1]
    assert (mine["id"], mine["kind"], mine["added_by"], mine["done"]) == (3, "action", "sho_eg01", False)
    assert constable.post(f"/api/cases/{case_id}/todo/items", json={"kind": "action", "text": "x"}).status_code == 403

    t = sho.delete(f"/api/cases/{case_id}/todo/2").json()
    assert [x["id"] for x in t["items"]] == [1, 3]
    assert sho.delete(f"/api/cases/{case_id}/todo/2").status_code == 409

    with session_scope() as s:
        rows = s.scalars(select(AuditLog).where(AuditLog.entity == "case", AuditLog.entity_id == str(case_id))).all()
    by_action = {r.action: r for r in rows}
    assert {"todo_edit", "todo_add", "todo_remove_item"} <= set(by_action)
    assert by_action["todo_edit"].payload["before"]["text"] == "Ask who supplied the liquor."


def test_search_offers_examples_that_find_something(dept_world):  # noqa: F811
    """The search page suggests searches from the officer's own records, and each one finds something.
    On the department's data no person names are offered (the accused there are masked)."""
    sho = _client_for("sho_eg01")
    r = sho.get("/api/search/examples")
    assert r.status_code == 200, r.text
    examples = r.json()
    assert examples, "no examples offered"
    for e in examples:
        assert e["q"].strip() and e["label"].strip() and e["why"].strip(), e
        assert "name" not in e["label"].lower() and "network" not in e["label"].lower(), e
        found = sho.get("/api/search", params={"q": e["q"]}).json()
        assert any(found.get(k) for k in ("people", "cases", "vehicles", "phones")), e


def test_a_network_explains_how_it_was_found(dept_world):  # noqa: F811
    """The Networks screen says, in the network's own numbers, who is linked and by what, the rule it
    passes, its strongest links and its key person; the drawing knows which links were 'booked together'."""
    from types import SimpleNamespace

    import networkx as nx

    from ufir import graph
    from ufir.db import session_scope

    ids = [900001, 900002, 900003, 900004]
    people = {i: SimpleNamespace(display_name=f"Sample Person {i}", centrality=0.0, case_count=3) for i in ids}
    people[ids[0]].centrality = 0.2
    with session_scope() as s:
        sub = nx.Graph()
        sub.add_edge(ids[0], ids[1], weight=2.7, co_accused=2, shared_vehicle=True)
        sub.add_edge(ids[1], ids[2], weight=0.7, co_accused=0, shared_vehicle=True)
        sub.add_edge(ids[2], ids[3], weight=1.0, co_accused=1)
        sub.add_edge(ids[0], ids[3], weight=1.0, co_accused=0, shared_phone=True)
        sub.add_edge(ids[0], ids[2], weight=1.0, co_accused=1)
        e = graph.explain_network(s, sub, people)
    assert (e["people"], e["links"], e["links_per_person"]) == (4, 5, 1.2)
    assert (e["pairs_together"], e["pairs_vehicle"], e["pairs_phone"]) == (3, 2, 1)
    assert e["strongest"][0]["together"] == 2 and e["strongest"][0]["vehicle"] is True
    assert e["key_person"]["person_id"] == ids[0] and e["key_person"]["links"] == 3 and e["key_person"]["between"]
