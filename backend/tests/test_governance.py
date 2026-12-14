"""Spending guard, audit tamper-evidence, role scoping, and entity resolution on a fixture."""

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import select, text

from ufir import audit
from ufir.config import Settings
from ufir.db import session_scope
from ufir.db.models import Case, Person, PersonMention, User
from ufir.llm import PaidCallNotApproved, cache
from ufir.llm.claude import ClaudeProvider


class Tiny(BaseModel):
    value: str


def test_paid_api_is_blocked_without_approval(world):
    p = ClaudeProvider(Settings())
    with pytest.raises(PaidCallNotApproved):
        p.structured(tier="bulk", system="s", prompt="never sent", schema=Tiny)
    with pytest.raises(PaidCallNotApproved):
        p.text(tier="reasoning", system="s", prompt="never sent")


def test_cached_answers_are_free_and_need_no_approval(world):
    p = ClaudeProvider(Settings())
    key = cache.cache_key(kind="structured", model=p.model_for("bulk"), system="s", prompt="cached",
                          schema=Tiny.model_json_schema(), effort="low")
    cache.put(key, {"value": "from cache"})
    assert p.structured(tier="bulk", system="s", prompt="cached", schema=Tiny).value == "from cache"


def test_audit_chain_detects_tampering(world):
    with session_scope() as s:
        for i in range(3):
            audit.record(s, actor="tester", action="test", payload={"i": i})
    with session_scope() as s:
        assert audit.verify_chain(s)["ok"]
        last = s.execute(text("SELECT max(id) FROM audit_log")).scalar()
        s.execute(text("UPDATE audit_log SET actor='intruder' WHERE id = :i"), {"i": last - 1})
    with session_scope() as s:
        r = audit.verify_chain(s)
        assert not r["ok"] and r["broken_at_id"] == last - 1
        s.execute(text("UPDATE audit_log SET actor='tester' WHERE id = :i"), {"i": last - 1})


def test_resolution_links_spellings_but_not_namesake(world):
    from ufir.resolve.engine import Resolver

    with session_scope() as s:
        Resolver(s).run()
    with session_scope() as s:
        skl = {m.person_id for m in s.scalars(select(PersonMention).join(Case).where(Case.station_id == "SKL-PS01"))}
        ntr = {m.person_id for m in s.scalars(select(PersonMention).join(Case).where(Case.station_id == "NTR-PS01"))}
        assert len(skl) == 1, "three spellings of one person should resolve to one person"
        assert skl.isdisjoint(ntr), "a namesake with a different father and age must stay separate"
        assert s.get(Person, skl.pop()).case_count == 3


def _client_for(username: str) -> TestClient:
    from ufir.api import app

    c = TestClient(app)
    token = c.post("/api/auth/login", json={"username": username}).json()["token"]
    c.headers["Authorization"] = f"Bearer {token}"
    return c


def test_constable_cannot_see_other_station_or_risk(world):
    c = _client_for("pc_skl01")
    with session_scope() as s:
        ntr_case = s.scalar(select(Case.id).where(Case.station_id == "NTR-PS01"))
        own_case = s.scalar(select(Case.id).where(Case.station_id == "SKL-PS01"))
    assert c.get(f"/api/cases/{own_case}").status_code == 200
    assert c.get(f"/api/cases/{ntr_case}").status_code == 404
    assert c.get("/api/risk/persons").status_code == 403
    assert c.get("/api/audit").status_code == 403
    assert all(i["station_id"] == "SKL-PS01" for i in c.get("/api/cases").json()["items"])


def test_assistant_tools_respect_scope(world):
    from ufir.assistant import tool_impl

    with session_scope() as s:
        constable = s.scalar(select(User).where(User.username == "pc_skl01"))
        admin = s.scalar(select(User).where(User.username == "commissioner"))
        ntr_case = s.scalar(select(Case.id).where(Case.station_id == "NTR-PS01"))
        assert "error" in tool_impl(s, constable, "get_case", {"case_id": ntr_case})
        assert "error" not in tool_impl(s, admin, "get_case", {"case_id": ntr_case})
        found = tool_impl(s, constable, "search_records", {"query": "Kolla Venkata Ramana"})
        assert all(p["cases"] >= 1 for p in found["people"])
        assert tool_impl(s, constable, "high_risk_people", {"limit": 5}) == {
            "error": "Risk scores are not available for your role"}
