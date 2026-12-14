import pytest

from ufir.extract.rules import extract, parse_accused_field
from ufir.nlp.names import name_similarity
from ufir.nlp.parsers import (
    base_section,
    find_crime_no,
    find_quantities,
    find_sections,
    normalize_phone,
    normalize_vehicle,
    parse_date,
)
from ufir.nlp.telugu import romanize_name


@pytest.mark.parametrize("a,b", [
    ("Kolla Venkata Ramana", "K. V. Ramana"),
    ("Kolla Venkata Ramana", "Venkataramana K"),
    ("Kolla Venkata Ramana", "కొల్ల వెంకట రమణ"),
    ("Sreenivas Rao", "Srinivasa Rao"),
    ("Srinivasarao", "శ్రీనివాసరావు"),
    ("Bandaru Laxmi", "B. Lakshmi"),
    ("Satyanarayana", "Sathyanarayana"),
    ("T. Ramana", "Ramana T"),
    ("Boddu Ravi Kumar", "Boddu Ravikumar"),
    ("Ramana @ Chinna", "Chinna"),
])
def test_same_person_spellings_match(a, b):
    assert name_similarity(a, b) >= 0.9


@pytest.mark.parametrize("a,b", [
    ("Kolla Ramesh", "Kolla Suresh"),
    ("K. Ramesh", "P. Ramesh"),
    ("Pilla Ramu", "Pilla Ramesh"),
])
def test_different_people_do_not_match_strongly(a, b):
    assert name_similarity(a, b) < 0.8


def test_telugu_transliteration():
    assert romanize_name("కొల్ల వెంకట రమణ") == "Kolla Venkata Ramana"
    assert romanize_name("సింహాచలం").lower().startswith("simh")


def test_vehicle_and_phone_normalisation():
    assert normalize_vehicle("AP-39-AB-1234") == "AP39AB1234"
    assert normalize_vehicle("ap 5 tk 77") == "AP05TK0077"
    assert normalize_vehicle("no vehicle here") is None
    assert normalize_phone("Cell: 98490 12345") == "9849012345"


def test_quantities_and_units():
    q = {(x.unit, x.std_value) for x in find_quantities("20 ltrs ID liquor, 48 bottles of 180 ml, 2.5 kgs ganja, 500 gms")}
    assert ("L", 20.0) in q and ("bottles", 8.64) in q and ("kg", 2.5) in q and ("g", 0.5) in q


def test_sections_including_hyphenated_and_ndps_tiers():
    refs = {(r.act_id, r.section) for r in find_sections(
        "u/s 8(c) r/w 20(b)(ii)(B) of NDPS Act and u/s 8-A of AP Prohibition Act, 1995 and Sec. 34(a) APE Act")}
    assert refs == {("NDPS1985", "8(c)"), ("NDPS1985", "20(b)(ii)(B)"), ("APPA1995", "8-A"), ("APEA1968", "34(a)")}
    assert base_section("8-A") == "8-A" and base_section("34(a)") == "34"


def test_dates_and_crime_numbers():
    assert str(parse_date("on 12-03-2024")) == "2024-03-12"
    assert str(parse_date("dated 5th March 2023")) == "2023-03-05"
    assert find_crime_no("C.R.No.45 of 2024") == ("45", 2024)


def test_rule_extraction_english_fir():
    text = ("FIR - Cr.No.89/2026\nAccd:\nA1) K.V. Ramana @ Chinna s/o Appa Rao, aged 35 years, R/o Kotturu (V), "
            "Cell: 98490 12345\nFacts: caught accd with 15 Ltrs of I.D. Liquor and 400 ltrs of FJW along with "
            "Hero Splendor bearing No. AP-39-WY-326. Case regd u/s 8(e) of APP Act.")
    x = extract(text)
    p = x.persons[0]
    assert (p.accused_no, p.father, p.age, p.phone, p.alias) == (1, "Appa Rao", 35, "9849012345", "Chinna")
    assert {(s.item, s.quantity) for s in x.seizures} == {("id_liquor", 15.0), ("fermented_wash", 400.0)}
    assert [v.reg_norm for v in x.vehicles] == ["AP39WY0326"]
    assert [(s.act_id, s.section) for s in x.sections] == [("APPA1995", "8(e)")]
    # Every value points back to its exact place in the source text.
    assert text[p.span[0]:p.span[1]].startswith("K.V. Ramana")


def test_rule_extraction_telugu_fir():
    text = "నిందితులు:\nఎ1) గొల్లపల్లి రాజు, తండ్రి అప్పారావు, వయస్సు 26 సం., దిగువమాసపల్లె గ్రామం\nనిందితుల వద్ద 12 లీటర్ల నాటు సారా లభించాయి."
    x = extract(text)
    assert x.persons[0].accused_no == 1 and x.persons[0].age == 26
    assert [(s.item, s.quantity) for s in x.seizures] == [("id_liquor", 12.0)]


def test_register_accused_field():
    ps = parse_accused_field("A1: Gorle Appa Rao S/o Ramu, 40 yrs, R/o Palasa; A2: B. Lakshmi D/o Krishna, age 30, R/o Tekkali")
    assert [(p.accused_no, p.father, p.age) for p in ps] == [(1, "Ramu", 40), (2, "Krishna", 30)]
