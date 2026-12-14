"""Language-model extraction: same output as the rule engine, from any writing style or language.

Every extracted value must quote the exact source text, which is then located in the document
to give character offsets for highlighting and verification.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

from ufir.extract.rules import Extraction, XPerson, XSection, XSeizure, XVehicle
from ufir.nlp import parsers as P

SYSTEM = """You extract structured facts from Andhra Pradesh Prohibition & Excise Department case records \
(FIRs, case diaries, charge sheets). Records may be in English, Telugu, or a mix, and are written in \
inconsistent styles with abbreviations (Accd = accused, S/o = son of, R/o = resident of, ID liquor = \
illicitly distilled liquor, FJW = fermented jaggery wash, NDPL = non-duty-paid liquor, u/s = under section, \
r/w = read with).

Rules:
- Extract only what the text states. Never infer or invent names, numbers or sections.
- For every item, `quote` must be copied character-for-character from the record (the shortest span that \
contains the value). Keep Telugu text in Telugu script in quotes and names.
- Persons: include every accused, with accused number if written (A1, A-2, ఎ1). Use role "complainant" for the \
reporting officer and "witness" for named mediators or witnesses.
- Seizures: one entry per item and quantity; use unit "bottles" with bottle_ml when bottles are counted.
- Sections: one entry per section number exactly as cited, e.g. "7(a)" or "20(b)(ii)(B)"; map the act to \
APEA1968 (AP Excise Act), NDPS1985 (NDPS Act), BNSS2023, or OTHER.
- referenced_cases: other crime numbers mentioned (e.g. earlier cases of an accused), as written."""


class LPerson(BaseModel):
    role: Literal["accused", "witness", "complainant"]
    accused_no: int | None = Field(None, description="Number after A / ఎ, if written")
    name: str
    alias: str | None = None
    father_name: str | None = None
    age: int | None = None
    residence: str | None = Field(None, description="Village / place of residence as written")
    phone: str | None = None
    quote: str


class LSeizure(BaseModel):
    item: Literal["id_liquor", "fermented_wash", "ndpl", "imfl", "ganja", "other"]
    quantity: float
    unit: Literal["L", "ml", "kg", "g", "bottles"]
    bottle_ml: int | None = None
    destroyed: bool = False
    quote: str


class LVehicle(BaseModel):
    registration: str
    description: str | None = None
    quote: str


class LSection(BaseModel):
    act: Literal["APEA1968", "NDPS1985", "BNSS2023", "OTHER"]
    section: str
    quote: str


class LDocument(BaseModel):
    crime_number: str | None = None
    document_date: str | None = Field(None, description="dd-mm-yyyy as written or normalised")
    place_of_occurrence: str | None = None
    persons: list[LPerson]
    seizures: list[LSeizure]
    vehicles: list[LVehicle]
    sections: list[LSection]
    referenced_cases: list[str]


def prompt_for(text: str) -> str:
    return f"<record>\n{text}\n</record>\n\nExtract the facts from this record."


def locate(text: str, quote: str) -> tuple[int, int] | None:
    if not quote:
        return None
    i = text.find(quote)
    if i >= 0:
        return i, i + len(quote)
    # Whitespace may differ; retry with a whitespace-insensitive pattern.
    pat = r"\s+".join(re.escape(w) for w in quote.split())
    m = re.search(pat, text)
    return (m.start(), m.end()) if m else None


def to_extraction(text: str, doc: LDocument) -> Extraction:
    ex = Extraction(extractor="llm")
    for p in doc.persons:
        span = locate(text, p.quote)
        ex.persons.append(XPerson(
            name=p.name, father=p.father_name, age=p.age, village=p.residence,
            phone=P.normalize_phone(p.phone) if p.phone else None, alias=p.alias, accused_no=p.accused_no,
            role=p.role, span=span, confidence=0.9 if span else 0.55,
        ))
    for s in doc.seizures:
        if s.item == "other":
            continue
        span = locate(text, s.quote)
        unit = s.unit
        std, su = P.to_standard(s.quantity, unit, s.bottle_ml)
        ex.seizures.append(XSeizure(s.item, s.quantity, unit, std, su, s.quote, span or (0, 0),
                                    0.9 if span else 0.5))
    for v in doc.vehicles:
        norm = P.normalize_vehicle(v.registration)
        if norm:
            span = locate(text, v.quote)
            ex.vehicles.append(XVehicle(norm, v.registration, span or (0, 0), 0.95 if span else 0.6))
    for s in doc.sections:
        if s.act == "OTHER":
            continue
        span = locate(text, s.quote)
        ex.sections.append(XSection(s.act, s.section.replace(" ", ""), s.quote, span or (0, 0),
                                    0.9 if span else 0.5))
    ex.place = doc.place_of_occurrence
    if doc.crime_number:
        cn = P.find_crime_no("Cr.No." + doc.crime_number) or P.find_crime_no(doc.crime_number)
        ex.crime_no = cn
    d = P.parse_date(doc.document_date or "")
    ex.doc_date = d.isoformat() if d else None
    ex.prior_cases = doc.referenced_cases
    return ex
