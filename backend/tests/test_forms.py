"""The department's own formats: reading the two official FIR forms and drafting from them."""

import pytest

from ufir.extract.fir_form import is_fir_form, parse_fir_form
from ufir.extract.rules import extract

# The blank FIR format as supplied by the department (November 2026).
BLANK_FIR = """FIRST INFORMATION REPORT
(Under Section 154 Cr.P.C)
1. District __________ Police Station________ Year________FIR No._____ Date_____
2. Act__________ Sections______________
3.
a. Occurrence of offence: Date ________Time Period____________
b. Information received at Police Station Date_________ Time_________
c. General Diary Reference: Entry No_________ Time____________
4. Type of Information Written/Oral
5. Place of Occurrence:
a. Direction and distance from P.S__________ Beat No_______
b. Address_____________________
c. In case., outside the limit of this P.S., then Name of Police Station_____________________ District______________
6. Complainant/Informant:
a. Name
b. Father's/Husband's Name_________________
c. Date/Year of Birth ___________
d. Nationality
e. Address_____________________
7. Details of known/suspected/unknown accused with full particulars.
i. ________________________________
ii. ________________________________
8. Reasons for delay in reporting by the complainant/informant
9. Particulars of properties stolen____________________
10. Total value of property stolen____________________
11. Inquest Report/U.D case NO., if any__________________
12. FIR Contents:
13. Action Taken: Since the above information reveals commission of offence(s) u/s as mentioned at Item No.2:
1. Registered the case and took up the investigation or
2. Directed/Entrusted (Name of I.O)__________ Rank_________ No___________ to take up the Investigation or
3. Refused investigation due to _____________ Or
4. Transferred to P.S____________ District___________ on point of jurisdiction.
FIR read over to the complainant/informant, admitted to be correctly recorded and a copy given to the complainant/informant, free of cost.
Signature of Officer in charge, Police Station
Name_____________________
Rank_________ No________
14. Signature/Thumb impression of the complainant/informant.
15. Date and time of dispatch to the court ___________________
"""

# The same format filled in by hand, the way an officer would type it (synthetic people).
FILLED_FIR = """FIRST INFORMATION REPORT
(Under Section 154 Cr.P.C)
1. District Srikakulam Police Station Palasa Year 2026 FIR No. 112 Date 14-08-2026
2. Act A.P. Prohibition Act, 1995 Sections 7-B r/w 8-A, 8-B
3.
a. Occurrence of offence: Date 14-08-2026 Time Period 06:30 hrs
b. Information received at Police Station Date 14-08-2026 Time 08:00 hrs
c. General Diary Reference: Entry No 14 Time 08:10 hrs
4. Type of Information Written
5. Place of Occurrence:
a. Direction and distance from P.S 12 km North Beat No 3
b. Address Outskirts of Garudabhadra village, Palasa Mandal
c. In case., outside the limit of this P.S., then Name of Police Station_____________________ District______________
6. Complainant/Informant:
a. Name B. Srinivasa Rao
b. Father's/Husband's Name B. Appanna
c. Date/Year of Birth 1984
d. Nationality Indian
e. Address P&E Station, Palasa
7. Details of known/suspected/unknown accused with full particulars.
i. Kolla Venkata Ramana S/o Appa Rao, aged 37 yrs, R/o Garudabhadra
ii. Pilla Ramu @ Chinna S/o Suri, aged 29 yrs, R/o Garudabhadra
8. Reasons for delay in reporting by the complainant/informant Nil
9. Particulars of properties stolen 20 Ltrs of ID liquor in two plastic cans; Bajaj Pulsar AP 39 AB 1234
10. Total value of property stolen Rs. 4,000
11. Inquest Report/U.D case NO., if any Nil
12. FIR Contents: On 14-08-2026 at 06:30 hrs, while conducting vehicular checking at the outskirts of
Garudabhadra village, the accused were caught transporting 20 Ltrs of ID liquor in two plastic cans on a
Bajaj Pulsar bearing No. AP 39 AB 1234.
13. Action Taken: Since the above information reveals commission of offence(s) u/s as mentioned at Item No.2:
1. Registered the case and took up the investigation or
2. Directed/Entrusted (Name of I.O)__________ Rank_________ No___________ to take up the Investigation or
14. Signature/Thumb impression of the complainant/informant.
15. Date and time of dispatch to the court 14-08-2026 11:00 hrs
"""

FREE_TEXT_FIR = ("Prohibition & Excise Station, Palasa - Crime No. 89/2026\n\nOn 22.05.2026, the undersigned "
                 "apprehended Kurr Ramesh S/o late Satyanaraayana, 55 yrs, R/o Tarlakota (V). On search, 15 Ltrs of "
                 "illicitly distilled liquor was found. A case was registered u/sec. 8-B AP Prohibition Act, 1995.")


def test_blank_official_form_is_recognised_and_reported_incomplete():
    form = parse_fir_form(BLANK_FIR)
    assert form is not None
    assert all(v is None for v in form.fields.values())
    assert form.accused == [] and form.sections == []
    assert form.blank_items == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 15]
    assert len(form.missing_required) == 7


def test_filled_official_form_fields():
    form = parse_fir_form(FILLED_FIR)
    f = form.fields
    assert (f["district"], f["station"], f["year"], f["fir_no"], f["fir_date"]) == (
        "Srikakulam", "Palasa", "2026", "112", "14-08-2026")
    assert (f["occurrence_date"], f["occurrence_time"]) == ("14-08-2026", "06:30 hrs")
    assert (f["info_received_date"], f["info_received_time"]) == ("14-08-2026", "08:00 hrs")
    assert (f["gd_entry_no"], f["gd_time"]) == ("14", "08:10 hrs")
    assert f["info_type"] == "Written"
    assert (f["direction_distance"], f["beat_no"]) == ("12 km North", "3")
    assert f["address"] == "Outskirts of Garudabhadra village, Palasa Mandal"
    assert f["other_station"] is None
    assert (f["complainant_name"], f["complainant_father"], f["complainant_birth"], f["complainant_nationality"]) == (
        "B. Srinivasa Rao", "B. Appanna", "1984", "Indian")
    assert f["delay_reasons"] == "Nil" and f["property_value"] == "Rs. 4,000" and f["inquest"] == "Nil"
    assert f["dispatch_to_court"] == "14-08-2026 11:00 hrs"
    assert form.blank_items == [] and form.missing_required == []
    assert form.contents.startswith("On 14-08-2026 at 06:30 hrs")


def test_filled_official_form_through_the_extractor():
    ex = extract(FILLED_FIR)
    assert ex.form is not None
    assert ex.crime_no == ("112", 2026) and ex.doc_date == "2026-08-14"
    assert ex.place == "Outskirts of Garudabhadra village, Palasa Mandal"
    # Accused come from item 7, numbered in the order written, each linked to its place in the text.
    assert [(p.accused_no, p.name, p.father, p.age, p.village) for p in ex.persons] == [
        (1, "Kolla Venkata Ramana", "Appa Rao", 37, "Garudabhadra"),
        (2, "Pilla Ramu", "Suri", 29, "Garudabhadra"),
    ]
    assert ex.persons[1].alias == "Chinna"
    assert FILLED_FIR[ex.persons[0].span[0]:ex.persons[0].span[1]].startswith("Kolla Venkata Ramana S/o Appa Rao")
    # The complainant in item 6 is never taken for an accused.
    assert all("Srinivasa" not in p.name for p in ex.persons)
    assert {(s.act_id, s.section) for s in ex.sections} >= {("APPA1995", "7-B"), ("APPA1995", "8-A"), ("APPA1995", "8-B")}
    assert [(s.item, s.quantity_std) for s in ex.seizures] == [("id_liquor", 20.0)]
    assert [v.reg_norm for v in ex.vehicles] == ["AP39AB1234"]


def test_free_text_fir_is_not_treated_as_the_form():
    assert not is_fir_form(FREE_TEXT_FIR)
    ex = extract(FREE_TEXT_FIR)
    assert ex.form is None and ex.persons[0].name == "Kurr Ramesh" and ex.crime_no == ("89", 2026)


def test_names_only_accused_list():
    text = FILLED_FIR.replace("i. Kolla Venkata Ramana S/o Appa Rao, aged 37 yrs, R/o Garudabhadra", "i. Kolla Venkata Ramana") \
                     .replace("ii. Pilla Ramu @ Chinna S/o Suri, aged 29 yrs, R/o Garudabhadra", "ii. Unknown")
    form = parse_fir_form(text)
    assert [(p.accused_no, p.name) for p in form.accused] == [(1, "Kolla Venkata Ramana")]


def test_direction_and_distance():
    from ufir.forms import direction_and_distance

    assert direction_and_distance(18.0, 84.0, 18.2, 84.0) == "about 22 km North"
    assert direction_and_distance(18.0, 84.0, 18.0, 83.8).endswith("West")
    assert direction_and_distance(18.0, 84.0, 18.0, 84.0) == "within 1 km"
    assert direction_and_distance(None, 84.0, 18.0, 84.0) is None


def test_cited_provisions_are_in_the_verified_catalogue():
    from ufir.legal import lookup

    for act, sec in [("BNSS2023", "35"), ("BNSS2023", "47"), ("BNSS2023", "48"), ("APPA1995", "23"), ("APEA1968", "59")]:
        entry = lookup(act, sec)
        assert entry and entry["verified"], (act, sec)


@pytest.fixture()
def case_and_user(world):
    from sqlalchemy import select

    from ufir.db import session_scope
    from ufir.db.models import Case, User

    with session_scope() as s:
        yield s, s.scalar(select(Case).where(Case.crime_key == "SKL-PS01/3/2025")), \
            s.scalar(select(User).where(User.username == "sho_skl01"))
        s.rollback()


def test_official_drafts_are_filled_from_the_case(case_and_user):
    from ufir import casefile

    s, case, user = case_and_user
    fir = casefile.generate_draft(s, case, "fir", user)
    assert fir.kind == "fir" and fir.generated_by == "template"
    assert "(Under Section 173 BNSS-2023)" in fir.text  # registered after 1 July 2024
    assert "District                  : Srikakulam" in fir.text and "FIR No & Year             : 3/2025" in fir.text
    assert "Name                   : Venkataramana Kolla" in fir.text
    assert "Guardian Name          : Appa Rao" in fir.text and "Age           : 37" in fir.text
    assert "Garudabhadra (V), Palasa (M), Srikakulam (D)" in fir.text

    # The draft FIR reads back as the department's typed form, with the same accused, number and date.
    ex = extract(fir.text)
    assert ex.form is not None and ex.crime_no == ("3", 2025) and ex.doc_date == "2025-03-01"
    assert [(p.accused_no, p.name, p.father, p.age) for p in ex.persons] == [(1, "Venkataramana Kolla", "Appa Rao", 37)]
    # This test case has no sections, complainant or narrative on record, and the reader says so.
    assert ex.form["missing_required"] == [
        "Item 2: Act and sections", "Item 6: Complainant / informant", "Item 12: FIR contents"]

    notice = casefile.generate_draft(s, case, "notice_35_3", user)
    assert notice.kind == "notice_35_3/A1"
    assert "[As per section 35(3) of BNSS, 2023]" in notice.text
    assert "Venkataramana Kolla, S/o Appa Rao," in notice.text and "Caste: ____" in notice.text
    assert casefile.draft_json(notice)["kind"] == "notice_35_3" and casefile.draft_json(notice)["accused_no"] == 1

    grounds = casefile.generate_draft(s, case, "arrest_grounds", user, accused_no=1)
    assert "r/w. 47(1) of BNSS-2023" in grounds.text and "Saturday" in grounds.text
    intimation = casefile.generate_draft(s, case, "arrest_intimation", user)
    assert "[u/s. 48(1) of BNSS, 2023]" in intimation.text
    assert "regarding the arrest of Venkataramana Kolla, S/o Appa Rao." in intimation.text

    with pytest.raises(ValueError):
        casefile.generate_draft(s, case, "notice_35_3", user, accused_no=9)


def test_older_cases_carry_a_note_about_the_earlier_law(case_and_user):
    from sqlalchemy import select

    from ufir import casefile
    from ufir.db.models import Case

    s, _, user = case_and_user
    old = s.scalar(select(Case).where(Case.crime_key == "SKL-PS01/1/2023"))
    assert "(Under Section 154 Cr.P.C)" in casefile.generate_draft(s, old, "fir", user).text
    assert "registered before 1 July 2024" in casefile.generate_draft(s, old, "notice_35_3", user).text


# The December 2026 form, typed out with made-up particulars: labelled lines, no item numbers.
TYPED_FIR = """FIRST INFORMATION REPORT
(Under Section 173 BNSS-2023)

District                  : Srikakulam
P&E Station               : Palasa
FIR No & Year             : 112/2026
Date & Time               : 14-08-2026, 08:00 hrs
Acts & Sections           : 7-B r/w 8-B of AP Prohibition Act, 1995

a) Occurrence of offence
   Day                    : Friday
   Date & Time from       : 14-08-2026, 06:30 hrs
   Date & Time to         : ____
b) Information received at P&E Station
   Date & Time            : 14-08-2026, 08:00 hrs
   GD Entry Ref. No       : 14
   GD Date & Time         : 14-08-2026, 08:10 hrs

Type of Information       : Oral
Place of occurrence
   Direction and Distance : about 12 km North from P&E Station
   Address                : Outskirts of Garudabhadra village, Palasa Mandal

Complainant / Informant / Detecting Officer
   Name                   : B. Srinivasa Rao
   Guardian Name          : S/o B. Appanna
   Nationality            : Indian
   Address                : P&E Station, Palasa

Details of known / suspected / unknown accused with full particulars (attach separate sheet if necessary):

   Accused S.No           : A-1
   Name                   : Kolla Venkata Ramana
   Aliases Name           : ____
   Guardian Name          : Appa Rao                    Gender        : Male
   Date of Birth          : ____                        Age           : 37
   Location               : ____                        Village       : Garudabhadra

   Accused S.No           : A-2
   Name                   : Pilla Ramu
   Aliases Name           : Chinna
   Guardian Name          : Suri                        Gender        : Male
   Date of Birth          : ____                        Age           : 29

Reasons for delay in reporting, if any: Nil
Particulars of properties involved (attach separate sheet, if necessary):
   1) 20 Ltrs of ID liquor in two plastic cans
Total value of the properties involved: Rs. 4,000
Inquest Report / U.D. Case No., if any: Nil
First Information Contents (attach separate sheets, if required):
On 14-08-2026 at 06:30 hrs the accused were caught transporting 20 Ltrs of ID liquor in two plastic cans.

Action taken: Since the above information reveals commission of offence(s) u/s as mentioned at item No. 2:
   Registered the case and took up the investigation; or
Date and time of dispatch to the court: 14-08-2026 11:00 hrs
"""


def test_typed_official_form_of_december_2026():
    form = parse_fir_form(TYPED_FIR)
    f = form.fields
    assert (f["district"], f["station"], f["year"], f["fir_no"], f["fir_date"]) == (
        "Srikakulam", "Palasa", "2026", "112/2026", "14-08-2026")
    assert (f["occurrence_date"], f["occurrence_time"]) == ("14-08-2026", "06:30 hrs")
    assert (f["gd_entry_no"], f["gd_time"], f["info_type"]) == ("14", "08:10 hrs", "Oral")
    assert f["direction_distance"] == "about 12 km North"
    assert (f["complainant_name"], f["complainant_father"]) == ("B. Srinivasa Rao", "B. Appanna")
    assert f["property"] == "1) 20 Ltrs of ID liquor in two plastic cans" and f["property_value"] == "Rs. 4,000"
    assert f["dispatch_to_court"] == "14-08-2026 11:00 hrs"
    assert [(p.accused_no, p.name, p.father, p.age, p.village, p.alias) for p in form.accused] == [
        (1, "Kolla Venkata Ramana", "Appa Rao", 37, "Garudabhadra", None), (2, "Pilla Ramu", "Suri", 29, None, "Chinna")]
    assert form.blank_items == [] and form.contents.startswith("On 14-08-2026 at 06:30 hrs")

    ex = extract(TYPED_FIR)
    assert ex.crime_no == ("112", 2026) and ex.doc_date == "2026-08-14"
    assert ex.place == "Outskirts of Garudabhadra village, Palasa Mandal"
    assert all("Srinivasa" not in p.name for p in ex.persons)  # the complainant is never taken for an accused
    assert {(s.act_id, s.section) for s in ex.sections} == {("APPA1995", "7-B"), ("APPA1995", "8-B")}
    assert TYPED_FIR[ex.persons[0].span[0]:ex.persons[0].span[1]] == "Kolla Venkata Ramana"


def test_a_typed_form_left_blank_is_reported_as_blank():
    blank = "\n".join(line.split(":")[0] + ": ____" if ":" in line and not line.startswith(("Action", "Details")) else line
                      for line in TYPED_FIR.splitlines()[:16])
    form = parse_fir_form(blank)
    assert form is not None and form.accused == [] and form.sections == []
    assert {1, 2, 3, 4, 5, 6, 7, 12} <= set(form.blank_items)
    assert extract(blank).place is None


def test_the_sample_bottle_is_not_read_as_a_second_seizure():
    text = TYPED_FIR.replace("   1) 20 Ltrs of ID liquor in two plastic cans",
                             "   1) 20 Ltrs of ID liquor in two plastic cans\n   2) One bottle of 180 ml of ID liquor taken as sample from the above")
    assert [(s.item, s.quantity_std) for s in extract(text).seizures] == [("id_liquor", 20.0)]
