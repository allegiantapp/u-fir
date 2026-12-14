"""The review-meeting brief, the season calendar, the 'taken out' view and the kept map squares.
Every row is made up for the test."""

from calendar import monthrange
from datetime import date, timedelta

import pytest
from sqlalchemy import select


@pytest.fixture(scope="module")
def register(world):
    """A small department-style register for one station: two years, with August busy in both.
    Its dates run past those of the other test files, which share the department data set."""
    from ufir import datasets
    from ufir.db import session_scope
    from ufir.db.models import Case, District, Mandal, PersonMention, Station, User, Village

    with session_scope() as s:
        s.add_all([
            District(id="TD", name_en="Testdistrict", dataset="dept"),
            Mandal(id="TD-01", district_id="TD", name_en="Testmandal"),
            Village(id="TD-01-01", mandal_id="TD-01", name_en="Testpuram", lat=17.0, lon=81.8),
            Village(id="TD-01-02", mandal_id="TD-01", name_en="Otherpalli", lat=17.1, lon=81.9),
            Station(id="TD-PS01", name="Prohibition & Excise Station, Testpuram", district_id="TD", dataset="dept"),
            User(username="sho_td01", full_name="SHO, Testpuram", role="station_officer", station_id="TD-PS01",
                 district_id="TD", dataset="dept"),
        ])
        s.flush()
        n = 0

        def day(year: int, month: int, i: int) -> date:
            # The first and last day of every month hold a case, so every month is a whole month of the register.
            return date(year, month, monthrange(year, month)[1]) if i == 1 else date(year, month, 1 + 2 * i)

        for year in (2026, 2027):
            for month in range(1, 13):
                # Liquor: 4 a month, 12 in August of both years. Wash: 3 a month, 9 in March 2026 only.
                liquor = 12 if month == 8 else 4
                wash = 9 if (year, month) == (2026, 3) else 3
                for kind, count in (("Illicitly Distilled - Liquor", liquor), ("Fermented Jaggery Wash", wash)):
                    for i in range(count):
                        n += 1
                        c = Case(crime_key=f"TD-PS01/{n}/{year}", crime_no=str(n), year=year, station_id="TD-PS01",
                                 district_id="TD", registered_on=day(year, month, i),
                                 offence_category=kind, village_id="TD-01-01" if i % 3 else "TD-01-02",
                                 dataset="dept", origin="register")
                        s.add(c)
                        s.flush()
                        s.add(PersonMention(case_id=c.id, role="accused", accused_no=1, name_raw=f"Test Accused-{n}",
                                            source="register", external_ref=f"REG:{c.crime_key}#A1",
                                            status="arrested" if n % 4 else "to_be_arrested"))
    datasets.reset_cache()
    return "sho_td01"


def _user(s, name):
    from ufir.db.models import User

    return s.scalar(select(User).where(User.username == name))


def test_season_calendar_calls_a_repeat_only_when_every_year_agrees(register):
    from ufir import reports, seasons
    from ufir.db import session_scope

    with session_scope() as s:
        cal = seasons.calendar(s, _user(s, register), reports.Filters())
    assert cal["years"] == [2026, 2027] and cal["period"]["months"] == 24
    rows = {r["label"]: r for r in cal["rows"]}
    liquor, wash = rows["Illicitly Distilled - Liquor"], rows["Fermented Jaggery Wash"]
    # Counts are the register's, month by month, year beside year.
    assert liquor["cells"][7]["by_year"] == {"2026": 12, "2027": 12} and liquor["total"] == 2 * (11 * 4 + 12)
    assert liquor["above_every_year"] == [8] and liquor["cells"][7]["pattern"] == "above_every_year"
    assert "August" in liquor["text"]
    # High in one year only is shown as that, never as a season.
    assert wash["above_every_year"] == [] and wash["cells"][2]["pattern"] == "above_some_years"
    assert wash["text"].startswith("No month")
    # The "All cases" row is the sum of the rows, and every case is counted once.
    assert cal["all"]["total"] == liquor["total"] + wash["total"]
    assert sum(sum(c["by_year"].values()) for c in cal["all"]["cells"]) == cal["all"]["total"]
    # The coming month is January (the day after the last entry); both earlier Januaries are listed.
    assert cal["coming"]["month"] == 1 and [y["year"] for y in cal["coming"]["years"]] == [2026, 2027]
    assert cal["coming"]["years"][0]["cases"] == 7


def test_season_calendar_rows_and_scope(register):
    from ufir import reports, seasons
    from ufir.db import session_scope

    with session_scope() as s:
        by_mandal = seasons.calendar(s, _user(s, register), reports.Filters(), "mandal")
        only_wash = seasons.calendar(s, _user(s, register), reports.Filters(nature="Fermented Jaggery Wash"), "mandal")
        other = seasons.calendar(s, _user(s, "commissioner"), reports.Filters())
        with pytest.raises(ValueError):
            seasons.calendar(s, _user(s, register), reports.Filters(), "person")
    assert [r["label"] for r in by_mandal["rows"]] == ["Testmandal"]
    assert only_wash["all"]["total"] == 2 * (11 * 3) + 9 + 3
    # An officer of the other data set sees none of these cases.
    assert all("Liquor" not in r["label"] or r["total"] != by_mandal["all"]["total"] for r in other["rows"])
    assert (other["all"] or {"total": 0})["total"] != by_mandal["all"]["total"]


def test_brief_is_built_from_the_same_counts_as_the_reports(register):
    from ufir import briefing, reports
    from ufir.db import session_scope

    with session_scope() as s:
        u = _user(s, register)
        out = briefing.build(s, u)
        end = date(2027, 12, 31)
        counted = reports.summary(s, u, reports.Filters(date_from=end - timedelta(days=89), date_to=end), "station")
    topics = [ln["topic"] for ln in out["lines"]]
    assert topics[0] == "Cases" and "Same month last year" in topics and out["answered_by"] == "rules"
    assert f"{counted['totals']['cases']} cases were registered in the last 90 days" in out["lines"][0]["text"]
    last_year = next(ln for ln in out["lines"] if ln["topic"] == "Same month last year")
    assert "January 2027" in last_year["text"] and "had 7 cases" in last_year["text"] and last_year["tab"] == "seasons"
    assert all(ln["check"] for ln in out["lines"])
    # One station in scope: no line comparing stations.
    assert "Stations" not in topics


def test_brief_ai_wording_is_refused_while_the_model_is_off(register):
    from ufir import briefing
    from ufir.db import session_scope
    from ufir.llm import LLMUnavailable

    with session_scope() as s:
        out = briefing.build(s, _user(s, register))
    with pytest.raises(LLMUnavailable):
        briefing.ai_wording(out)


def test_taken_out_counts_what_is_left(world):
    """A chain A - B - C - D and a pair B - E: without B, the group falls into {A}, {C, D}, {E}."""
    from ufir import whatif
    from ufir.db import session_scope
    from ufir.db.models import Case, Person, PersonMention

    with session_scope() as s:
        people = [Person(display_name=f"Sample Person {ch}") for ch in "ABCDE"]
        s.add_all(people)
        s.flush()
        ids = dict(zip("ABCDE", [p.id for p in people], strict=True))
        for n, pair in enumerate(("AB", "BC", "CD", "BE"), 1):
            c = Case(crime_key=f"SKL-PS01/9{n}/2025", crime_no=f"9{n}", year=2025, station_id="SKL-PS01",
                     district_id="SKL", registered_on=date(2025, 5, n), offence_category="ndpl_transport")
            s.add(c)
            s.flush()
            for k, ch in enumerate(pair, 1):
                s.add(PersonMention(case_id=c.id, role="accused", accused_no=k, name_raw=f"Sample Person {ch}",
                                    person_id=ids[ch], source="register", external_ref=f"REG:{c.crime_key}#A{k}"))
        s.flush()
        allowed = set(ids.values())
        out = whatif.without(s, ids["B"], allowed)
        edge = whatif.without(s, ids["A"], allowed)
        alone = whatif.without(s, ids["A"], {ids["A"]})
        s.rollback()
    assert out["linked"] and out["group"]["people"] == 5 and out["direct_links"] == 3
    assert sorted(p["size"] for p in out["pieces"]) == [1, 1, 2] and not out["holds_together"]
    assert len(out["cut_off"]) == 2 and out["largest_left"] == 2
    # Taking out someone at the edge leaves the rest in one piece.
    assert edge["holds_together"] and [p["size"] for p in edge["pieces"]] == [4]
    assert not alone["linked"]


def test_map_squares_are_kept_and_enlarged_when_the_internet_is_away(monkeypatch):
    import io

    from PIL import Image

    from ufir import tiles

    calls = []
    monkeypatch.setattr(tiles, "_fetch", lambda z, x, y, timeout=6.0: calls.append((z, x, y)))  # no internet
    assert tiles.get(9, 371, 231) is None and calls == [(9, 371, 231)]
    buf = io.BytesIO()
    Image.new("RGB", (256, 256), (10, 120, 200)).save(buf, "PNG")
    p = tiles._path(9, 371, 231)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(buf.getvalue())
    assert tiles.get(9, 371, 231) == (buf.getvalue(), "kept")
    # Two zooms closer, with nothing kept and nothing fetched: the wider square is enlarged.
    png, source = tiles.get(11, 371 * 4 + 1, 231 * 4 + 2)
    assert source == "enlarged" and Image.open(io.BytesIO(png)).size == (256, 256)
    assert tiles.get(3, 99, 0) is None  # not a square that exists
    # Squares for a box: one at zoom 0, and the count grows with the zoom.
    assert tiles.squares((16.0, 80.0, 18.0, 83.0), range(0, 1)) == [(0, 0, 0)]
    assert len(tiles.squares((16.0, 80.0, 18.0, 83.0), range(9, 10))) > len(tiles.squares((16.0, 80.0, 18.0, 83.0), range(7, 8)))


def test_limit_reached_is_shown_and_the_rules_answer(register, monkeypatch):
    """With Claude chosen and approved but the limit used up: the header says so, and the Assistant answers by
    the fixed rules without any call to the model. Nothing here reaches the network: the guard stops it first."""
    import json

    from fastapi.testclient import TestClient

    from ufir import api, assistant, llm
    from ufir.config import get_settings
    from ufir.db import session_scope

    monkeypatch.setenv("UFIR_LLM_PROVIDER", "claude")
    monkeypatch.setenv("UFIR_PAID_API_APPROVED", "true")
    monkeypatch.setenv("UFIR_SPEND_LIMIT_USD", "2.00")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-not-a-real-key")
    log = get_settings().cache_dir / "usage.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    before = log.read_text(encoding="utf-8") if log.exists() else None
    from ufir.config import Settings
    from ufir.llm.claude import ClaudeProvider

    llm.set_provider(ClaudeProvider(Settings()))
    try:
        client = TestClient(api.app)
        tok = client.post("/api/auth/login", json={"username": register}).json()["token"]
        head = {"Authorization": f"Bearer {tok}"}

        log.write_text(json.dumps({"model": "claude-opus-5-5", "kind": "tools", "input_tokens": 100_000,
                                   "output_tokens": 30_000}) + "\n", encoding="utf-8")  # $1.00
        sys = client.get("/api/system", headers=head).json()
        assert sys["llm_provider"] == "claude" and sys["ai_limit_usd"] == 2.0 and sys["ai_spent_usd"] == 1.0
        assert sys["ai_stopped"] is False and sys["ai_stop_reason"] is None

        log.write_text(json.dumps({"model": "claude-opus-5-5", "kind": "tools", "input_tokens": 200_000,
                                   "output_tokens": 60_000}) + "\n", encoding="utf-8")  # $2.00
        sys = client.get("/api/system", headers=head).json()
        assert sys["ai_stopped"] is True and sys["ai_stop_reason"] == "limit"

        with session_scope() as s:
            r = assistant.ask(s, _user(s, register), [{"role": "user", "content": "Cases by month in 2026"}])
        assert r["answered_by"] == "fixed rules (no AI)" and "spending limit has been reached" in r["note"]

        # Below the limit again, but approval withdrawn: also stopped, for that reason.
        log.write_text("", encoding="utf-8")
        monkeypatch.setenv("UFIR_PAID_API_APPROVED", "false")
        assert client.get("/api/system", headers=head).json()["ai_stop_reason"] == "not_approved"
    finally:
        llm.set_provider(None)
        if before is None:
            log.unlink()
        else:
            log.write_text(before, encoding="utf-8")
