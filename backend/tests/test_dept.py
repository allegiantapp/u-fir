"""The department's register as its own data set, registering a case, its documents, follow-up and
reports. Every row here is made up for the test (the layout is that of the department's sheet)."""

from datetime import date

import pytest

from ufir import dept


def test_one_charge_however_it_is_spelt(world):
    spellings = [
        "u/s - r/w 7B r/w 8B of AP Prohibition Act, 1995",
        "u/s - r/w 7 (B) r/w 8(B) of AP Prohibition Act, 1995",
        "u/s 7-B r/w 8-B of AP Prohibition Act, 1995",
    ]
    assert {dept.parse_sections(s).text for s in spellings} == {"7-B r/w 8-B of AP Prohibition Act, 1995"}
    # A clause of section 8 stays a clause; a lettered section stays a section.
    ch = dept.parse_sections("u/s 7 r/w 8 (a) of AP Prohibition Act, 1995")
    assert ch.text == "7 r/w 8(a) of AP Prohibition Act, 1995"
    assert [(a, s) for a, s, _ in ch.sections] == [("APPA1995", "7"), ("APPA1995", "8(a)")]
    # '7-B r/w 8-A, 8-B' reads as two charges under the same head, in one fixed order.
    assert dept.parse_sections("u/s 7B r/w 8B, 8A of AP Prohibition Act, 1995").text == \
        "7-B r/w 8-A, 7-B r/w 8-B of AP Prohibition Act, 1995"
    # Two Acts, and a year in a rule's name is never read as a section.
    ch = dept.parse_sections("u/s 34(a) r/w 34(1)(i) of AP Excise Act, 1968 & Rule 13 of The Andhra Pradesh Excise "
                             "(Import, Export and Transport of Indian Made Foreign Liquor) Rules, 2005")
    assert [s for _, s, _ in ch.sections] == ["34(a)", "34(1)(i)"] and len(ch.rules) == 1


def test_accused_and_place_cells():
    acc, note = dept.parse_accused("A-1 - Test Accused-7, R/o Testpuram (V), Testmandal (M). "
                                   "A-2 - Test Accused-9, R/o Otherpalli (V), Testmandal (M).", "arrested")
    assert [(a.accused_no, a.name, a.village, a.mandal, a.status) for a in acc] == [
        (1, "Test Accused-7", "Testpuram", "Testmandal", "arrested"),
        (2, "Test Accused-9", "Otherpalli", "Testmandal", "arrested")]
    assert note is None
    assert dept.parse_accused("UDC", "arrested") == ([], "UDC")  # nobody is named; nothing is invented
    assert dept.parse_place("1-1, -, Canal Road, Testpuram, Testmandal") == ("Testpuram", "Testmandal")
    assert dept.parse_place("near the bridge, -, Testmandal") == (None, "Testmandal")
    items = dept.parse_items("Fermented Jaggery Wash : 600.000 Lts, Black Jaggery : 20.000 Kgs")
    assert [(i.item, i.quantity, i.std_unit) for i in items] == [
        ("Fermented Jaggery Wash", 600.0, "L"), ("Black Jaggery", 20.0, "kg")]


def _row(sno, station, district, crime, on, village, section, arrested, wanted, litres, lat=17.01, lon=81.5):
    return [sno, f"{station}\n{district} District", f"{crime}/{on.year}\n{on:%d-%m-%Y}",
            f"1-{sno}, -, Canal Road, {village}, Testmandal", "Illicitly Distilled - Liquor", section, f"SHO, {station}",
            arrested, wanted, f"{litres} ltrs of ID Liquor seized", f"Illicitly Distilled - Liquor : {litres:.3f} Lts",
            litres, 0, 0, 0, lat, lon]


@pytest.fixture(scope="session")
def dept_world(world, tmp_path_factory):
    """A made-up sheet in the department's layout: 8 cases at ALPHA (East Godavari), 5 at BETA (Eluru)."""
    import openpyxl

    from ufir.db import session_scope

    rows = []
    for i in range(1, 9):
        section = "u/s 7A r/w 8(e) of AP Prohibition Act, 1995" if i == 8 else (
            "u/s - r/w 7 (B) r/w 8(B) of AP Prohibition Act, 1995" if i % 2 else "u/s 7B r/w 8B of AP Prohibition Act, 1995")
        wanted = f"A-2 - Test Accused-{100 + i}, R/o Testpuram (V), Testmandal (M)." if i <= 3 else ""
        rows.append(_row(i, "ALPHA", "East Godavari", 10 + i, date(2026, 8, i), "Testpuram" if i < 7 else "Otherpalli",
                         section, f"A-1 - Test Accused-{i}, R/o Testpuram (V), Testmandal (M).", wanted, 5.0))
    for i in range(9, 14):
        rows.append(_row(i, "BETA", "Eluru", i, date(2026, 9, i), "Betapuram", "u/s 7 (A) r/w 8(e) of AP Prohibition Act, 1995",
                         "UDC" if i == 13 else f"A-1 - Test Accused-{i}, R/o Betapuram (V), Testmandal (M).", "", 2.5,
                         16.7, 81.1))
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["TEST DATA FOR THE PURPOSE OF DEMO"])
    ws.append([])
    ws.append(["S.No", "Station", "Crime No", "Place", "Nature", "Section", "Detected by", "Arrested", "To be arrested",
               "Description", "Itemized", "Ltrs", "Kgs", "No", "Vehicles", "Lat", "Lon"])
    for r in rows:
        ws.append(r)
    ws.append(["", "", "", "", "", "", "Total:-", "", "", "", "", 52.5, 0, 0, 0, "", ""])
    path = tmp_path_factory.mktemp("dept") / "TESTDATA.xlsx"
    wb.save(path)
    with session_scope() as s:
        return dept.load(s, path)


def _user(s, username):
    from sqlalchemy import select

    from ufir.db.models import User

    return s.scalar(select(User).where(User.username == username))


def test_load_matches_the_sheet(dept_world):
    r = dept_world
    assert r["rows_read"] == r["cases_loaded"] == 13 and r["rows_not_loaded"] == []
    assert r["cases_by_station"] == {"Alpha, East Godavari": 8, "Beta, Eluru": 5}
    assert r["accused"] == {"entries": 15, "arrested": 12, "to_be_arrested": 3, "cases_with_nobody_named": 1}
    assert r["sections"]["ways_written"] == 4 and r["sections"]["after_tidying"] == 2
    assert r["sections"]["found_in_verified_list"] == r["sections"]["sections_read"]
    assert r["check_against_sheet_total"]["litres"] == {"sheet_total_row": 52.5, "sum_of_rows": 52.5, "match": True}


def test_the_two_data_sets_never_mix(dept_world):
    from sqlalchemy import func, select

    from ufir import reports
    from ufir.auth import case_scope
    from ufir.db import session_scope
    from ufir.db.models import Case, Person, PersonMention
    from ufir.search import search

    with session_scope() as s:
        count = lambda u: s.scalar(select(func.count()).select_from(Case).where(case_scope(_user(s, u))))  # noqa: E731
        assert count("commissioner") == 4 and count("commissioner_dept") == 13
        assert count("dpeo_eg") == 8 and count("sho_elr01") == 5 and count("pc_eg01") == 8
        # Masked labels are never turned into people.
        assert s.scalar(select(func.count()).select_from(PersonMention).join(Case).where(
            Case.dataset == "dept", PersonMention.person_id.is_not(None))) == 0
        assert search(s, _user(s, "commissioner"), "Test Accused")["cases"] == []
        assert len(search(s, _user(s, "commissioner_dept"), "Test Accused")["cases"]) > 0
        assert reports.village_profile(s, _user(s, "commissioner"), "EG-M01-V001") is None
        s.scalar(select(func.count()).select_from(Person))


def test_counts_for_a_review_meeting(dept_world):
    from ufir import reports
    from ufir.db import session_scope

    with session_scope() as s:
        admin = _user(s, "commissioner_dept")
        by_station = reports.summary(s, admin, reports.Filters(), "station")
        assert [(r["label"], r["cases"], r["to_be_arrested"]) for r in by_station["rows"]] == [
            ("Prohibition & Excise Station, Alpha", 8, 3), ("Prohibition & Excise Station, Beta", 5, 0)]
        assert by_station["totals"] == {"cases": 13, "accused": 15, "arrested": 12, "to_be_arrested": 3,
                                        "arrested_later": 0, "litres": 52.5, "kgs": 0, "vehicles": 0}
        by_charge = reports.summary(s, admin, reports.Filters(), "charge")
        assert {r["label"]: r["cases"] for r in by_charge["rows"]} == {
            "7-B r/w 8-B of AP Prohibition Act, 1995": 7, "7-A r/w 8(e) of AP Prohibition Act, 1995": 6}
        by_section = reports.summary(s, admin, reports.Filters(act_id="APPA1995", section="8-B"), "month")
        assert [(r["label"], r["cases"]) for r in by_section["rows"]] == [("Aug 2026", 7)]
        august = reports.summary(s, admin, reports.Filters(date_from=date(2026, 8, 1), date_to=date(2026, 8, 31)), "village")
        assert august["totals"]["cases"] == 8 and august["rows"][0]["label"] == "Testpuram, Testmandal"
        # A station officer's report covers the station only.
        assert reports.summary(s, _user(s, "sho_elr01"), reports.Filters(), "station")["totals"]["cases"] == 5
        pending = reports.pending_arrests(s, admin, reports.Filters())
        assert pending["total"] == 3 and pending["items"][0]["name"] == "Test Accused-101"
        prof = reports.village_profile(s, admin, by_station and august["rows"][0]["key"])
        assert prof["totals"]["cases"] == 6 and prof["by_nature"][0]["cases"] == 6 and prof["season_note"]


def test_assistant_counts_agree_with_the_report(dept_world):
    """The department's example question: cases at a station under a section of an Act."""
    from ufir import assistant
    from ufir.db import session_scope

    with session_scope() as s:
        admin = _user(s, "commissioner_dept")
        ask = lambda q: assistant.offline_answer(s, admin, q)[0]  # noqa: E731
        assert ask("How many cases under section 8-B?").startswith("7 case(s)")
        assert ask("How many cases u/s 7B of the Prohibition Act at Alpha station?").startswith("7 case(s)")
        assert ask("How many cases under section 8(e) at Beta in 2026?").startswith("5 case(s)")
        assert ask("How many cases under section 7-A?").startswith("6 case(s)")
        assert ask("How many cases in 2026?").startswith("13 case(s)")
        # A section nobody was charged under is said so, never answered with the total.
        assert ask("How many cases under section 34 of the Excise Act?").startswith("No case")


def test_suggestions_follow_earlier_practice_and_flag_station_habit(dept_world):
    from ufir import register
    from ufir.db import session_scope

    with session_scope() as s:
        alpha = register.suggest_charges(s, "dept", "Illicitly Distilled - Liquor", "EG-PS01")
        assert alpha[0]["charge"] == "7-B r/w 8-B of AP Prohibition Act, 1995"
        assert alpha[0]["station_cases"] == 8 and alpha[0]["all_cases"] == 13
        assert all(sec["verified"] for sec in alpha[0]["sections"]) and "consistency_note" not in alpha[0]
        beta = register.suggest_charges(s, "dept", "Illicitly Distilled - Liquor", "ELR-PS01")
        assert beta[0]["charge"] == "7-A r/w 8(e) of AP Prohibition Act, 1995"
        assert "most stations charge" in beta[0]["consistency_note"]
        # Only earlier cases count: before the first case there is nothing to go on.
        assert register.suggest_charges(s, "dept", "Illicitly Distilled - Liquor", "EG-PS01", before=date(2026, 8, 1)) == []


def _entry(**over):
    from ufir.register import AccusedIn, CaseIn, SeizureIn

    base = dict(
        nature="Illicitly Distilled - Liquor", place_text="Near the tank bund", village_text="Testpuram",
        mandal_text="Testmandal", registered_on=date(2026, 12, 1), occurrence_time="06:30 hrs",
        sections_text="7B r/w 8B of AP Prohibition Act, 1995", facts="Made-up facts for the test.",
        accused=[AccusedIn(name="Made-up Person One", father="Made-up Father", age=30, occupation="Coolie",
                           status="arrested", arrested_on="01-12-2026"),
                 AccusedIn(name="Made-up Person Two", status="to_be_arrested")],
        seizures=[SeizureIn(item="Illicitly Distilled - Liquor", quantity=10, unit="L")])
    base.update(over)
    return CaseIn(**base)


def test_register_edit_finalise_and_lock(dept_world):
    from sqlalchemy import select

    from ufir import casefile, register, reports
    from ufir.db import session_scope
    from ufir.db.models import AuditLog

    with session_scope() as s:
        sho, constable = _user(s, "sho_eg01"), _user(s, "pc_eg01")
        with pytest.raises(PermissionError):
            register.create(s, constable, _entry())
        with pytest.raises(register.RegisterError):
            register.create(s, sho, _entry(station_id="ELR-PS01"))  # another station
        case = register.create(s, sho, _entry())
        # The next number after the highest of the station for the year (18/2026 in the register).
        assert (case.crime_no, case.year, case.origin, case.entry_status, case.dataset) == ("19", 2026, "portal", "draft", "dept")
        assert case.charge_text == "7-B r/w 8-B of AP Prohibition Act, 1995" and case.village_id is not None
        assert register.create(s, sho, _entry()).crime_no == "20"

        fir = casefile.generate_draft(s, case, "fir", sho)
        assert "FIR No & Year             : 19/2026" in fir.text
        assert "Date & Time from       : 01-12-2026, 06:30 hrs" in fir.text
        assert "Acts & Sections           : 7-B r/w 8-B of AP Prohibition Act, 1995" in fir.text
        assert "Accused S.No           : A-1 (arrested)" in fir.text and "Name                   : Made-up Person One" in fir.text
        assert "Near the tank bund, Testpuram (V), Testmandal (M), East Godavari (D)" in fir.text
        assert not fir.text.startswith(casefile.SAMPLE_MARK)

        register.update(s, sho, case, _entry(occurrence_time="07:15 hrs"))
        assert "01-12-2026, 07:15 hrs" in casefile.generate_draft(s, case, "fir", sho).text

        with pytest.raises(register.RegisterError, match="facts of the case"):
            register.finalise(s, sho, register.create(s, sho, _entry(facts="")))
        locked = register.finalise(s, sho, case)
        assert case.entry_status == "final" and register.fir_locked(s, locked)
        with pytest.raises(register.RegisterError, match="finalised"):
            register.update(s, sho, case, _entry())
        last = s.scalar(select(AuditLog).where(AuditLog.action == "finalise_fir").order_by(AuditLog.id.desc()))
        assert last.payload["crime_key"] == "EG-PS01/19/2026" and len(last.payload["sha256"]) == 64

        # Register counts are unchanged; entered cases are shown beside them, and only on request inside.
        admin = _user(s, "commissioner_dept")
        plain = reports.summary(s, admin, reports.Filters(), "station")
        assert plain["totals"]["cases"] == 13 and plain["entered_in_ufir"] == {"final": 1, "draft": 2}
        assert reports.summary(s, admin, reports.Filters(include_entered=True), "station")["totals"]["cases"] == 14
        s.rollback()


def test_all_documents_in_one_go(dept_world):
    from ufir import casefile, register
    from ufir.db import session_scope

    with session_scope() as s:
        sho = _user(s, "sho_eg01")
        case = register.create(s, sho, _entry())
        out = register.generate_pack(s, case, sho)
        assert [d["label"] for d in out["created"]] == [
            "Special report (u-FIR layout)", "FIR (official format)", "Grounds of arrest, s.47(1) BNSS - A1",
            "Intimation of arrest, s.48(1) BNSS - A1", "Arrest card (u-FIR layout) - A1",
            "Remand report", "Letter of advice to the Chemical Examiner", "Case diary, Part I"]
        texts = {d["kind"]: d["text"] for d in out["created"]}
        assert "Date: 01-12-2026" in texts["arrest_grounds"] and "Made-up Person One" in texts["arrest_grounds"]
        # The remand report is for the accused in custody; the one still at large is not on it.
        assert texts["remand_report"].startswith("REMAND REPORT - DRAFT")
        assert "A1) Made-up Person One" in texts["remand_report"] and "Made-up Person Two" not in texts["remand_report"]
        assert "Provisional" not in "".join(texts.values())
        assert texts["lab_letter"].startswith("LETTER OF ADVICE - DRAFT")
        assert "10 L of Illicitly Distilled - Liquor" in texts["lab_letter"]
        assert texts["case_diary"].startswith("CASE DIARY PART - I - DRAFT")
        assert "A2 Made-up Person Two: not yet arrested" in texts["case_diary"]
        # An edited draft is kept; untouched ones are replaced, not duplicated.
        fir = next(d for d in out["created"] if d["kind"] == "fir")
        from ufir.db.models import Draft

        casefile.save_draft_edit(s, s.get(Draft, fir["id"]), fir["text"] + "\nChecked.", sho)
        again = register.generate_pack(s, case, sho)
        assert [k["label"] for k in again["kept"]] == ["FIR (official format)"] and len(again["created"]) == 7
        assert len(casefile.case_detail(s, case, sho)["drafts"]) == 8

        sheet = casefile.generate_draft(s, case, "chargesheet", sho)
        assert sheet.text.startswith("CHARGE SHEET - DRAFT") and sheet.generated_by == "template"
        assert "LIST OF WITNESSES AND MEMO OF EVIDENCE:" in sheet.text and "LIST OF MATERIAL OBJECTS:" in sheet.text
        assert "[A2 Made-up Person Two is shown in u-FIR as not yet arrested." in sheet.text
        # No vehicle was seized in this case, so there is nothing to propose for confiscation.
        with pytest.raises(ValueError, match="No vehicle"):
            casefile.generate_draft(s, case, "vehicle_confiscation", sho)
        s.rollback()


def test_later_arrest_is_tracked_without_changing_the_register_count(dept_world):
    from sqlalchemy import select

    from ufir import casefile, register, reports
    from ufir.db import session_scope
    from ufir.db.models import Case

    with session_scope() as s:
        sho, admin = _user(s, "sho_eg01"), _user(s, "commissioner_dept")
        case = s.scalar(select(Case).where(Case.crime_key == "EG-PS01/11/2026"))
        with pytest.raises(register.RegisterError):
            register.add_event(s, sho, case, register.EventIn(kind="arrest"))  # which accused?
        register.add_event(s, sho, case, register.EventIn(kind="arrest", accused_no=2, event_date=date(2026, 9, 1)))
        register.add_event(s, sho, case, register.EventIn(kind="auction", event_date=date(2026, 10, 1), amount=1500))
        register.add_event(s, sho, case, register.EventIn(kind="charge_sheet", event_date=date(2026, 10, 5)))
        detail = casefile.case_detail(s, case, sho)
        assert [a["status"] for a in detail["accused"]] == ["arrested", "arrested"]
        assert detail["case"]["status"] == "Charge sheet filed" and len(detail["events"]) == 3
        totals = reports.summary(s, admin, reports.Filters(), "station")["totals"]
        assert (totals["to_be_arrested"], totals["arrested_later"]) == (3, 1)  # the register said 3; 1 arrested since
        assert reports.pending_arrests(s, admin, reports.Filters())["total"] == 2
        follow = {r["kind"]: (r["count"], r["amount"]) for r in reports.followup(s, admin)["by_kind"]}
        assert follow["auction"] == (1, 1500.0) and follow["arrest"][0] == 1
        s.rollback()


def test_made_up_cases_are_marked_on_every_document(dept_world):
    from sqlalchemy import select

    from ufir import casefile, register
    from ufir.db import session_scope
    from ufir.db.models import Case

    with session_scope() as s:
        sho = _user(s, "sho_eg01")
        real = s.scalar(select(Case).where(Case.crime_key == "EG-PS01/11/2026"))
        assert not casefile.generate_draft(s, real, "fir", sho).text.startswith(casefile.SAMPLE_MARK)
        form = register.sample_entry(s, sho)
        assert form["sample"] is True and form["sections_text"] == "7-B r/w 8-B of AP Prohibition Act, 1995"
        made_up = register.create(s, sho, register.CaseIn(**form))
        pack = register.generate_pack(s, made_up, sho)["created"]
        assert all(d["text"].startswith(casefile.SAMPLE_MARK) for d in pack)
        # The made-up entry has a vehicle, so the pack also carries the confiscation proposal.
        texts = {d["kind"]: d["text"] for d in pack}
        assert "UNDER SECTION 13 of AP Prohibition Act, 1995" in texts["vehicle_confiscation"]
        assert "one black coloured motorcycle with Reg No AP05ZZ0000; value: Rs. 30,000" in texts["vehicle_confiscation"]
        assert "One bottle of 180 ml of Illicitly Distilled - Liquor taken as sample" in texts["fir"]
        assert "from Vehicles          : Rs. 30,000" in texts["fir"] and "Drawn 180 ml in a" in texts["case_diary"]
        assert "L.W.2  Sample Witness One" in casefile.generate_draft(s, made_up, "chargesheet", sho).text
        sample_case = s.scalar(select(Case).where(Case.crime_key == "SKL-PS01/3/2025"))
        assert casefile.generate_draft(s, sample_case, "case_diary", _user(s, "sho_skl01")).text.startswith(casefile.SAMPLE_MARK)
        s.rollback()


def test_forecast_says_so_when_there_is_too_little_history(dept_world):
    from ufir import forecast
    from ufir.config import get_settings
    from ufir.db import session_scope

    with session_scope() as s:
        assert "complete months" in forecast.run(s, get_settings())["error"]


def test_extra_particulars_of_the_new_fir_form_are_kept_and_printed(dept_world):
    """The December 2026 FIR form asks for more about the accused; what is entered is printed, the rest stays blank."""
    from ufir import casefile, register
    from ufir.db import session_scope
    from ufir.extract.rules import extract
    from ufir.register import AccusedIn

    with session_scope() as s:
        sho = _user(s, "sho_eg01")
        entry = _entry(accused=[AccusedIn(name="Made-up Person One", father="Made-up Father", age=30, status="arrested",
                                          religion="Made-up religion", caste="Made-up caste", qualification="10th class",
                                          marks="A mole on the left cheek", door_no="1-23", pin="533001",
                                          email="madeup@example.invalid")],
                       delay_reason="No delay")
        case = register.create(s, sho, entry)
        saved = casefile.case_detail(s, case, sho)["accused"][0]
        assert (saved["caste"], saved["pin"], saved["marks"]) == ("Made-up caste", "533001", "A mole on the left cheek")
        text = casefile.generate_draft(s, case, "fir", sho).text
        assert "Caste                  : Made-up caste" in text and "Qualification : 10th class" in text
        assert "Identification Marks   : A mole on the left cheek" in text and "PIN Code      : 533001" in text
        assert "Reasons for delay in reporting, if any: No delay" in text
        assert "Date of Birth          : ____" in text  # not entered, so left for the officer

        # The draft reads back as the department's typed form.
        ex = extract(text)
        assert ex.form is not None and ex.crime_no == (case.crime_no, 2026) and ex.doc_date == "2026-12-01"
        assert [(p.accused_no, p.name, p.father, p.age) for p in ex.persons] == [(1, "Made-up Person One", "Made-up Father", 30)]
        assert {(x.act_id, x.section) for x in ex.sections} == {("APPA1995", "7-B"), ("APPA1995", "8-B")}
        # No complainant was entered for this test case, and the reader says so.
        assert ex.form["missing_required"] == ["Item 6: Complainant / informant"]
        assert ex.form["fields"]["delay_reasons"] == "No delay"
        s.rollback()


def test_destruction_proposal_lists_the_cases_of_one_station(dept_world):
    from ufir import reports
    from ufir.db import session_scope

    with session_scope() as s:
        sho, admin = _user(s, "sho_eg01"), _user(s, "commissioner_dept")
        period = reports.Filters(date_from=date(2026, 8, 1), date_to=date(2026, 8, 31))
        out = reports.destruction(s, sho, period)
        assert out["station"]["id"] == "EG-PS01" and len(out["rows"]) == 8 and out["total"] == 40.0
        assert out["rows"][0]["crime_no"] == "11/2026" and out["rows"][0]["sample_ml"] is None
        text = out["text"]
        assert "Confiscation Proposals of Illicitly Distilled Liquor in (8) Cases for the period from 01-08-2026 to 31-08-2026" in text
        assert "1 | 11/2026 Dt: 01.08.2026 | 7-B r/w 8-B of AP Prohibition Act, 1995 | 5 L of Illicitly Distilled Liquor | ____ | ____" in text
        assert "Total | | | 40 Ltrs | ____ | ____" in text and "CERTIFICATE" in text and "ORDER" in text
        assert not out["sample"] and "not recorded for every case" in text
        # A narrower period narrows the statement; nothing is estimated for the sample column.
        assert len(reports.destruction(s, sho, reports.Filters(date_from=date(2026, 8, 5), date_to=date(2026, 8, 6)))["rows"]) == 2
        # Someone who covers several stations must say which one.
        assert reports.destruction(s, admin, period)["text"] is None
        assert len(reports.destruction(s, admin, reports.Filters(station_id="ELR-PS01"))["rows"]) == 5


def test_special_report_and_arrest_card_are_marked_as_our_own_layout(dept_world):
    from ufir import casefile, forms, register
    from ufir.db import session_scope

    with session_scope() as s:
        sho = _user(s, "sho_eg01")
        case = register.create(s, sho, _entry())
        made = {d["kind"]: d for d in register.generate_pack(s, case, sho)["created"]}
        # One arrest card, for the accused in custody; none for the one still at large.
        assert [d["accused_no"] for d in register.generate_pack(s, case, sho)["created"] if d["kind"] == "arrest_card"] == [1]
        for kind in ("special_report", "arrest_card"):
            assert kind in forms.OWN_LAYOUT and forms.OWN_LAYOUT_NOTE in made[kind]["text"]
        assert "SPECIAL REPORT - DRAFT" in made["special_report"]["text"]
        assert "registered as a case in Cr.No. " + case.crime_no in made["special_report"]["text"]
        assert "Name                   : Made-up Person One" in made["arrest_card"]["text"]
        assert "Date and time of arrest: 01-12-2026, ____" in made["arrest_card"]["text"]
        with pytest.raises(ValueError, match="not recorded as arrested"):
            casefile.generate_draft(s, case, "arrest_card", sho, accused_no=2)
        # The department's own formats carry no such note.
        assert forms.OWN_LAYOUT_NOTE not in made["fir"]["text"] and forms.OWN_LAYOUT_NOTE not in made["remand_report"]["text"]
        s.rollback()


def test_word_file_keeps_the_text_and_lays_it_out(dept_world):
    import io

    from docx import Document

    from ufir import register, reports, wordfile
    from ufir.db import session_scope

    with session_scope() as s:
        sho = _user(s, "sho_eg01")
        case = register.create(s, sho, register.CaseIn(**register.sample_entry(s, sho)))
        made = {d["kind"]: d["text"] for d in register.generate_pack(s, case, sho)["created"]}
        fir = Document(io.BytesIO(wordfile.to_docx(made["fir"], "fir")))
        cells = [c.text for t in fir.tables for r in t.rows for c in r.cells]
        assert "FIR No & Year" in cells and f"{case.crime_no}/2026" in cells and "Sample Accused One" in cells
        assert fir.styles["Normal"].font.name == "Times New Roman"
        # The remand report goes on legal paper in the font of the department's file.
        remand = Document(io.BytesIO(wordfile.to_docx(made["remand_report"], "remand_report")))
        assert remand.styles["Normal"].font.name == "Calibri" and round(remand.sections[0].page_height.inches) == 14
        # The destruction statement becomes a real table: a header, one row per case and a total.
        out = reports.destruction(s, sho, reports.Filters(date_from=date(2026, 8, 1), date_to=date(2026, 8, 31)))
        doc = Document(io.BytesIO(wordfile.to_docx(out["text"], "destruction")))
        statement = next(t for t in doc.tables if t.rows[0].cells[0].text.startswith("Sl.No"))
        assert len(statement.rows) == 10 and statement.rows[1].cells[1].text == "11/2026 Dt: 01.08.2026"
        assert statement.rows[-1].cells[0].text == "Total"
        # Every word of the draft is in the file.
        body = " ".join(p.text for p in remand.paragraphs) + " " + " ".join(
            c.text for t in remand.tables for r in t.rows for c in r.cells)
        for word in ("REMAND REPORT - DRAFT", "Sample Accused One", "Be pleased to consider.", "Arrest Card"):
            assert word in body
        assert wordfile.filename("Remand report", "EG-PS01/19/2026") == "Remand_report_EG-PS01_19_2026.docx"
        s.rollback()


def test_sample_drawn_typed_by_the_officer_fills_the_destruction_statement(dept_world):
    from sqlalchemy import select

    from ufir import register, reports
    from ufir.db import session_scope
    from ufir.db.models import AuditLog, Case

    with session_scope() as s:
        sho, constable = _user(s, "sho_eg01"), _user(s, "pc_eg01")
        aug = reports.Filters(date_from=date(2026, 8, 1), date_to=date(2026, 8, 31))
        before = reports.destruction(s, sho, aug)
        item = before["item"]
        case = s.scalar(select(Case).where(Case.crime_key == "EG-PS01/11/2026"))
        with pytest.raises(PermissionError):
            register.record_sample_drawn(s, constable, case, register.SampleDrawnIn(item=item, sample_ml=180))
        with pytest.raises(register.RegisterError):
            register.record_sample_drawn(s, sho, case, register.SampleDrawnIn(item="No such material", sample_ml=180))
        register.record_sample_drawn(s, sho, case, register.SampleDrawnIn(item=item, sample_ml=180))
        row = reports.destruction(s, sho, aug)["rows"][0]
        assert (row["sample_ml"], row["sample_entered_by"]) == (180, "sho_eg01")
        text = reports.destruction(s, sho, aug)["text"]
        assert "1 | 11/2026 Dt: 01.08.2026 | 7-B r/w 8-B of AP Prohibition Act, 1995 | 5 L of Illicitly Distilled Liquor | 180 ml | 4.82" in text
        assert "Total | | | 40 Ltrs | ____ | ____" in text  # seven cases are still blank, so no total is claimed
        for c in s.scalars(select(Case).where(Case.station_id == "EG-PS01", Case.origin == "register")):
            register.record_sample_drawn(s, sho, c, register.SampleDrawnIn(item=item, sample_ml=180))
        assert "Total | | | 40 Ltrs | 1.44 Ltrs | 38.56 Ltrs" in reports.destruction(s, sho, aug)["text"]
        # The register's own figures are untouched, and the entry is in the audit trail.
        assert before["total"] == reports.destruction(s, sho, aug)["total"] == 40.0
        last = s.scalar(select(AuditLog).where(AuditLog.action == "record_sample_drawn").order_by(AuditLog.id.desc()))
        assert last.payload["after_ml"] == 180
        register.record_sample_drawn(s, sho, case, register.SampleDrawnIn(item=item, sample_ml=None))
        assert reports.destruction(s, sho, aug)["rows"][0]["sample_ml"] is None
        s.rollback()


def test_ai_account_is_off_by_default_marked_and_fact_checked(dept_world):
    from ufir import casefile, llm, register
    from ufir.db import session_scope

    class FakeModel(llm.LLMProvider):
        name = "fake"

        def __init__(self, reply):
            self.reply, self.prompts = reply, []

        def model_for(self, tier):
            return "fake-model-1"

        def structured(self, **kwargs):
            return None

        def text(self, *, system, prompt, **kwargs):
            self.prompts.append((system, prompt))
            return self.reply

    with session_scope() as s:
        sho = _user(s, "sho_eg01")
        case = register.create(s, sho, _entry())
        # Offline (the default): the request is refused in plain words and nothing is drafted.
        with pytest.raises(llm.LLMUnavailable, match="switched off"):
            casefile.generate_draft(s, case, "chargesheet", sho, ai=True)
        # The FIR is the informant's statement: never AI-written, whatever is switched on.
        good = FakeModel("On 01-12-2026 at 06:30 hrs A1 Made-up Person One was found with 10 L of Illicitly Distilled - "
                         "Liquor near the tank bund at Testpuram. A2 Made-up Person Two was not arrested.")
        llm.set_provider(good)
        try:
            with pytest.raises(ValueError, match="only for the charge sheet"):
                casefile.generate_draft(s, case, "fir", sho, ai=True)
            sheet = casefile.generate_draft(s, case, "chargesheet", sho, ai=True)
            assert sheet.generated_by == "fake-model-1" and good.reply in sheet.text
            assert "drafted by an AI model (fake-model-1)" in sheet.text and "[CHECK:" not in sheet.text
            assert "LIST OF WITNESSES AND MEMO OF EVIDENCE:" in sheet.text  # the rest is still the department's format
            # The model is given the entry and nothing else: no other case, no other person.
            system, prompt = good.prompts[0]
            assert "use ONLY the facts" in system and '"crime_no": "%s/2026"' % case.crime_no in prompt
            assert "Made-up Person Two" in prompt and "Test Accused" not in prompt
            # A figure the entry does not hold is pointed out to the officer.
            llm.set_provider(FakeModel("On 01-12-2026 the accused was found with 25 L of liquor in vehicle AP 09 XY 4321."))
            bad = casefile.generate_draft(s, case, "case_diary", sho, ai=True)
            assert "[CHECK: these figures are in the AI text but not in the entry: 25, 09, 4321." in bad.text
        finally:
            llm.set_provider(None)
        assert casefile.unsupported_figures("at 06:30 hrs on 01-12-2026, 2,000 ml", {"a": "01-12-2026", "t": "06:30", "v": 2000}) == []
        s.rollback()


def test_officers_saving_at_the_same_moment_get_different_crime_numbers(dept_world):
    """Eight cases saved at the same instant at one station: every one is saved, no number is given twice,
    and the numbers run on without a gap."""
    import threading

    from sqlalchemy import select

    from ufir import register
    from ufir.db import session_scope
    from ufir.db.models import Case

    n, gate, got, failed = 8, threading.Barrier(8), [], []

    def save():
        try:
            with session_scope() as s:
                sho = _user(s, "sho_eg01")
                gate.wait(timeout=10)
                got.append(int(register.create(s, sho, _entry(registered_on=date(2024, 3, 1))).crime_no))
        except Exception as e:  # noqa: BLE001 - the test reports whatever went wrong
            failed.append(repr(e)[:200])

    threads = [threading.Thread(target=save) for _ in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    assert not failed, failed
    assert sorted(got) == list(range(1, n + 1))
    with session_scope() as s:
        stored = s.scalars(select(Case.crime_no).where(Case.station_id == "EG-PS01", Case.year == 2024)).all()
    assert sorted(int(x) for x in stored) == list(range(1, n + 1))


def test_chat_answers_questions_about_cases_sections_and_places(dept_world):
    """The chat's fixed rules: one case by number, a section explained, arrests pending, a place it
    does not know is said so (never answered with the total), and two months compared."""
    from ufir import assistant
    from ufir.db import session_scope

    with session_scope() as s:
        admin = _user(s, "commissioner_dept")
        ask = lambda q: assistant.offline_answer(s, admin, q)  # noqa: E731
        text, calls = ask("Tell me about case 12/2026")
        assert calls[0]["tool"] == "find_case" and "12/2026" in text and "Alpha" in text
        text, calls = ask("What is the punishment under section 8-B of the Prohibition Act?")
        assert calls[0]["tool"] == "explain_section" and "legal cell" in text
        # Spelt as the register does, '8B' is section 8-B; a small '8b' could be 8-B or clause 8(b), so it asks.
        assert ask("Explain section 8B")[0] == ask("Explain section 8-B")[0]
        assert "Did you mean" in ask("Explain section 8b")[0]
        text, calls = ask("Accused still to be arrested")
        assert calls[0]["tool"] == "pending_arrests" and "Test Accused-101" in text
        text, calls = ask("How many cases at Xyzpuram?")
        assert "do not recognise" in text and not text.startswith("13")
        text, calls = ask("Compare September 2026 with August 2026")
        assert calls[0]["tool"] == "compare_periods" and "5" in text and "8" in text
        assert "How this was worked out" in ask("How many cases in 2026 at Beta?")[0]
        # A station officer sees only the station: the other station's case is not found.
        sho = _user(s, "sho_elr01")
        text, _ = assistant.offline_answer(s, sho, "Tell me about case 12/2026")
        assert "Alpha" not in text


def test_chat_tools_stay_within_the_strict_mode_limits():
    """The API refuses a request whose strict tool schemas hold more than 20 tools, 24 optional parameters or
    16 union-typed parameters in all (a real 400 seen on 11 Dec 2026: 57 union-typed parameters). Tools with
    optional properties are therefore sent without strict mode."""
    from ufir.assistant import TOOL_WORDS, TOOLS

    strict = []
    for t in TOOLS:
        sch = t.input_schema
        assert sch["type"] == "object" and sch["additionalProperties"] is False, t.name
        assert set(sch["required"]) <= set(sch["properties"]), t.name
        assert t.name in TOOL_WORDS, t.name
        for name, prop in sch["properties"].items():
            assert "anyOf" not in prop and not isinstance(prop.get("type"), list), (t.name, name)
            assert not any(k.startswith("x-") for k in prop), (t.name, name)
        if set(sch["required"]) == set(sch["properties"]):
            strict.append(t.name)
    assert 0 < len(strict) <= 20
    # The filters are optional: a count needs none of them.
    count = next(t for t in TOOLS if t.name == "count_cases").input_schema
    assert count["required"] == [] and "section" in count["properties"]
    assert next(t for t in TOOLS if t.name == "find_case").input_schema["required"] == ["crime_no"]
    from ufir.assistant import _checked

    assert _checked("count_cases", {"year": "2026", "section": "7-B", "station": None, "month": ""}) == \
        {"year": 2026, "section": "7-B"}
    with pytest.raises(ValueError):
        _checked("count_cases", {"year": "this year"})


def test_chat_with_an_ai_model_uses_the_same_lookups_and_falls_back_to_rules(dept_world):
    """A stand-in for Claude (no API call): it asks for a count, and the answer is labelled as the
    AI's. When the model fails, the fixed rules answer and the screen says so."""
    from ufir import assistant, llm
    from ufir.assistant import FILTERS
    from ufir.db import session_scope
    from ufir.llm.base import LLMProvider, ToolCall, ToolRunResult

    class FakeChat(LLMProvider):
        name, is_offline = "fake", False

        def __init__(self, fail=False):
            self.fail, self.seen = fail, []

        def structured(self, **kw):
            return None

        def text(self, **kw):
            return ""

        def run_tools(self, *, tier, system, messages, tools, execute, max_turns=8):
            if self.fail:
                raise RuntimeError("network down")
            args = {k: None for k in FILTERS} | {"section": "8-B"}  # unused filters may also come as null
            out = execute("count_cases", args)
            self.seen.append(out)
            return ToolRunResult(text="7 cases were charged under 8-B.", model="fake-model-1",
                                 tool_calls=[ToolCall("count_cases", args, out)])

    with session_scope() as s:
        admin = _user(s, "commissioner_dept")
        fake = FakeChat()
        llm.set_provider(fake)
        try:
            r = assistant.ask(s, admin, [{"role": "user", "content": "How many cases under 8-B?"}])
            assert r["answered_by"] == "AI model fake-model-1" and r["steps"] == ["counted the cases"]
            assert '"cases": 7' in fake.seen[0] and r["note"] is None
            llm.set_provider(FakeChat(fail=True))
            r = assistant.ask(s, admin, [{"role": "user", "content": "How many cases under section 8-B?"}])
            assert r["answered_by"] == "fixed rules (no AI)" and "network down" in r["note"]
            assert r["answer"].startswith("7 case(s)")
        finally:
            llm.set_provider(None)
        s.rollback()


def test_spending_limit_stops_paid_calls(monkeypatch):
    """Even with approval given, no call is made once the logged spend reaches the limit."""
    import json

    from ufir.config import get_settings
    from ufir.llm import PaidCallNotApproved
    from ufir.llm.claude import require_paid_approval

    monkeypatch.setenv("UFIR_PAID_API_APPROVED", "true")
    monkeypatch.setenv("UFIR_SPEND_LIMIT_USD", "0.50")
    log = get_settings().cache_dir / "usage.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    before = log.read_text(encoding="utf-8") if log.exists() else None
    try:
        log.write_text("", encoding="utf-8")
        require_paid_approval()  # nothing spent yet: allowed
        log.write_text(json.dumps({"model": "claude-opus-5-5", "kind": "tools", "input_tokens": 50_000,
                                   "output_tokens": 20_000}) + "\n", encoding="utf-8")  # $0.60
        with pytest.raises(PaidCallNotApproved, match="spending limit"):
            require_paid_approval()
    finally:
        if before is None:
            log.unlink()
        else:
            log.write_text(before, encoding="utf-8")
