"""Relational schema. SQLite for the prototype; kept Postgres-compatible for the pilot."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


# --- Geography and organisation -----------------------------------------------------------


class District(Base):
    __tablename__ = "districts"
    id: Mapped[str] = mapped_column(String(8), primary_key=True)
    name_en: Mapped[str] = mapped_column(String(80))
    name_te: Mapped[str | None] = mapped_column(String(80))
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    dataset: Mapped[str] = mapped_column(String(12), default="sample", index=True)  # sample | dept


class Mandal(Base):
    __tablename__ = "mandals"
    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    district_id: Mapped[str] = mapped_column(ForeignKey("districts.id"))
    name_en: Mapped[str] = mapped_column(String(80))
    name_te: Mapped[str | None] = mapped_column(String(80))
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    border_state: Mapped[str | None] = mapped_column(String(40))


class Village(Base):
    __tablename__ = "villages"
    id: Mapped[str] = mapped_column(String(24), primary_key=True)
    mandal_id: Mapped[str] = mapped_column(ForeignKey("mandals.id"))
    name_en: Mapped[str] = mapped_column(String(80))
    name_te: Mapped[str | None] = mapped_column(String(80))
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    alt_names: Mapped[list | None] = mapped_column(JSON)


class Station(Base):
    __tablename__ = "stations"
    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    district_id: Mapped[str] = mapped_column(ForeignKey("districts.id"))
    mandal_id: Mapped[str | None] = mapped_column(ForeignKey("mandals.id"))
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    dataset: Mapped[str] = mapped_column(String(12), default="sample", index=True)  # sample | dept


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(40), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(24))  # constable | station_officer | district_officer | state_admin
    station_id: Mapped[str | None] = mapped_column(ForeignKey("stations.id"))
    district_id: Mapped[str | None] = mapped_column(ForeignKey("districts.id"))
    dataset: Mapped[str] = mapped_column(String(12), default="sample", index=True)  # sample | dept


# --- Raw records (immutable) ----------------------------------------------------------------


class Document(Base):
    """An original document exactly as received. Never modified after ingest."""

    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    external_id: Mapped[str] = mapped_column(String(80), unique=True)
    crime_key: Mapped[str] = mapped_column(String(48), index=True)
    case_id: Mapped[int | None] = mapped_column(ForeignKey("cases.id"), index=True)
    station_id: Mapped[str] = mapped_column(ForeignKey("stations.id"))
    doc_type: Mapped[str] = mapped_column(String(24))  # fir | case_diary | chargesheet
    doc_date: Mapped[date | None] = mapped_column(Date)
    language: Mapped[str] = mapped_column(String(8))  # en | te | mixed
    text: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(String(64))
    ingested_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    extracted_by: Mapped[str | None] = mapped_column(String(40))


# --- Structured case data -------------------------------------------------------------------


class Case(Base):
    __tablename__ = "cases"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    crime_key: Mapped[str] = mapped_column(String(48), unique=True)
    crime_no: Mapped[str] = mapped_column(String(24))
    year: Mapped[int] = mapped_column(Integer)
    station_id: Mapped[str] = mapped_column(ForeignKey("stations.id"), index=True)
    district_id: Mapped[str] = mapped_column(ForeignKey("districts.id"), index=True)
    registered_on: Mapped[date | None] = mapped_column(Date, index=True)
    offence_category: Mapped[str | None] = mapped_column(String(80), index=True)
    place_text: Mapped[str | None] = mapped_column(String(200))
    village_id: Mapped[str | None] = mapped_column(ForeignKey("villages.id"), index=True)
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)
    status: Mapped[str | None] = mapped_column(String(24))  # under_investigation | charge_sheeted | ...
    brief: Mapped[str | None] = mapped_column(Text)
    has_documents: Mapped[bool] = mapped_column(default=False)
    # Which data set the case belongs to. The department's test register and the made-up sample
    # world are never mixed: every read filters on this through `auth.case_scope`.
    dataset: Mapped[str] = mapped_column(String(12), default="sample", index=True)  # sample | dept
    origin: Mapped[str] = mapped_column(String(12), default="register")  # register (loaded) | portal (entered here)
    entry_status: Mapped[str | None] = mapped_column(String(12))  # portal cases: draft | final
    sections_text: Mapped[str | None] = mapped_column(String(600))  # section of law exactly as written
    charge_text: Mapped[str | None] = mapped_column(String(240), index=True)  # the same, in one standard spelling
    detected_by: Mapped[str | None] = mapped_column(String(120))
    vehicles_count: Mapped[int] = mapped_column(Integer, default=0)
    extra: Mapped[dict | None] = mapped_column(JSON)  # times, diary entry, beat, complainant, notes
    created_by: Mapped[str | None] = mapped_column(String(40))
    finalised_by: Mapped[str | None] = mapped_column(String(40))
    finalised_at: Mapped[datetime | None] = mapped_column(DateTime)

    station: Mapped[Station] = relationship()
    mentions: Mapped[list["PersonMention"]] = relationship(back_populates="case")
    seizures: Mapped[list["Seizure"]] = relationship(back_populates="case")
    sections: Mapped[list["CaseSection"]] = relationship(back_populates="case")
    vehicles: Mapped[list["CaseVehicle"]] = relationship(back_populates="case")
    documents: Mapped[list[Document]] = relationship()


class Person(Base):
    """A resolved real-world individual: a cluster of mentions believed to be the same person."""

    __tablename__ = "persons"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    display_name: Mapped[str] = mapped_column(String(160))
    father_name: Mapped[str | None] = mapped_column(String(160))
    birth_year: Mapped[int | None] = mapped_column(Integer)
    village_id: Mapped[str | None] = mapped_column(ForeignKey("villages.id"))
    gender: Mapped[str | None] = mapped_column(String(8))
    case_count: Mapped[int] = mapped_column(Integer, default=0)
    aliases: Mapped[list | None] = mapped_column(JSON)
    phones: Mapped[list | None] = mapped_column(JSON)
    network_id: Mapped[int | None] = mapped_column(Integer, index=True)
    centrality: Mapped[float | None] = mapped_column(Float)


class PersonMention(Base):
    """One appearance of a person in one record, exactly as written there."""

    __tablename__ = "person_mentions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    document_id: Mapped[int | None] = mapped_column(ForeignKey("documents.id"))
    external_ref: Mapped[str | None] = mapped_column(String(64), index=True)
    role: Mapped[str] = mapped_column(String(16))  # accused | witness | complainant
    accused_no: Mapped[int | None] = mapped_column(Integer)
    name_raw: Mapped[str] = mapped_column(String(200))
    alias_raw: Mapped[str | None] = mapped_column(String(120))
    father_raw: Mapped[str | None] = mapped_column(String(200))
    age: Mapped[int | None] = mapped_column(Integer)
    gender: Mapped[str | None] = mapped_column(String(8))
    village_raw: Mapped[str | None] = mapped_column(String(120))
    village_id: Mapped[str | None] = mapped_column(ForeignKey("villages.id"))
    phone_norm: Mapped[str | None] = mapped_column(String(16), index=True)
    span_start: Mapped[int | None] = mapped_column(Integer)
    span_end: Mapped[int | None] = mapped_column(Integer)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    source: Mapped[str] = mapped_column(String(16))  # register | rules | llm
    person_id: Mapped[int | None] = mapped_column(ForeignKey("persons.id"), index=True)
    match_score: Mapped[float | None] = mapped_column(Float)
    status: Mapped[str | None] = mapped_column(String(20))  # arrested | to_be_arrested | notice_issued
    extra: Mapped[dict | None] = mapped_column(JSON)  # occupation, full address, arrest date and place

    case: Mapped[Case] = relationship(back_populates="mentions")


class Vehicle(Base):
    __tablename__ = "vehicles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reg_norm: Mapped[str] = mapped_column(String(16), unique=True)
    kind: Mapped[str | None] = mapped_column(String(24))


class CaseVehicle(Base):
    __tablename__ = "case_vehicles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    document_id: Mapped[int | None] = mapped_column(ForeignKey("documents.id"))
    raw: Mapped[str | None] = mapped_column(String(60))
    span_start: Mapped[int | None] = mapped_column(Integer)
    span_end: Mapped[int | None] = mapped_column(Integer)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)

    case: Mapped[Case] = relationship(back_populates="vehicles")
    vehicle: Mapped[Vehicle] = relationship()


class Seizure(Base):
    __tablename__ = "seizures"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    document_id: Mapped[int | None] = mapped_column(ForeignKey("documents.id"))
    item: Mapped[str] = mapped_column(String(80))  # id_liquor | fermented_wash | ndpl | imfl | ganja | ...
    quantity: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str | None] = mapped_column(String(16))
    quantity_std: Mapped[float | None] = mapped_column(Float)
    std_unit: Mapped[str | None] = mapped_column(String(8))  # L | kg
    raw: Mapped[str | None] = mapped_column(String(200))
    span_start: Mapped[int | None] = mapped_column(Integer)
    span_end: Mapped[int | None] = mapped_column(Integer)
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    source: Mapped[str] = mapped_column(String(16), default="register")

    case: Mapped[Case] = relationship(back_populates="seizures")


class CaseSection(Base):
    __tablename__ = "case_sections"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    document_id: Mapped[int | None] = mapped_column(ForeignKey("documents.id"))
    act_id: Mapped[str] = mapped_column(String(16))
    section: Mapped[str] = mapped_column(String(24))
    raw: Mapped[str | None] = mapped_column(String(200))
    source: Mapped[str] = mapped_column(String(16))  # register | rules | llm | officer
    span_start: Mapped[int | None] = mapped_column(Integer)
    span_end: Mapped[int | None] = mapped_column(Integer)
    valid: Mapped[bool] = mapped_column(default=True)

    case: Mapped[Case] = relationship(back_populates="sections")


# --- Licensed outlets and decoy checks --------------------------------------------------------


class Outlet(Base):
    __tablename__ = "outlets"
    id: Mapped[str] = mapped_column(String(24), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(24))  # retail_shop | bar
    station_id: Mapped[str] = mapped_column(ForeignKey("stations.id"), index=True)
    village_id: Mapped[str | None] = mapped_column(ForeignKey("villages.id"))
    lat: Mapped[float | None] = mapped_column(Float)
    lon: Mapped[float | None] = mapped_column(Float)


class DecoyCheck(Base):
    __tablename__ = "decoy_checks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    external_ref: Mapped[str] = mapped_column(String(32), unique=True)
    outlet_id: Mapped[str] = mapped_column(ForeignKey("outlets.id"), index=True)
    check_date: Mapped[date] = mapped_column(Date, index=True)
    result: Mapped[str] = mapped_column(String(16))  # violation | clean
    violation_type: Mapped[str | None] = mapped_column(String(40))
    station_id: Mapped[str] = mapped_column(ForeignKey("stations.id"))


# --- What happens after registration ----------------------------------------------------------


class CaseEvent(Base):
    """One later step in a case: an arrest, remand, lab report, charge sheet, confiscation, auction."""

    __tablename__ = "case_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    event_date: Mapped[date] = mapped_column(Date)
    kind: Mapped[str] = mapped_column(String(32))
    accused_no: Mapped[int | None] = mapped_column(Integer)
    detail: Mapped[str | None] = mapped_column(Text)
    amount: Mapped[float | None] = mapped_column(Float)  # auction proceeds, in rupees
    created_by: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# --- Human review, AI outputs, audit ----------------------------------------------------------


class ReviewItem(Base):
    __tablename__ = "review_items"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))  # extraction | match
    station_id: Mapped[str | None] = mapped_column(ForeignKey("stations.id"), index=True)
    district_id: Mapped[str | None] = mapped_column(ForeignKey("districts.id"), index=True)
    ref_a: Mapped[int | None] = mapped_column(Integer)
    ref_b: Mapped[int | None] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(200))
    score: Mapped[float | None] = mapped_column(Float)
    payload: Mapped[dict | None] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(16), default="open", index=True)
    decided_by: Mapped[str | None] = mapped_column(String(40))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)


class Suggestion(Base):
    __tablename__ = "suggestions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    kind: Mapped[str] = mapped_column(String(24))  # section
    act_id: Mapped[str | None] = mapped_column(String(16))
    section: Mapped[str | None] = mapped_column(String(24))
    rank: Mapped[int | None] = mapped_column(Integer)
    score: Mapped[float | None] = mapped_column(Float)
    rationale: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[dict | None] = mapped_column(JSON)
    generated_by: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending | accepted | rejected
    decided_by: Mapped[str | None] = mapped_column(String(40))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Draft(Base):
    __tablename__ = "drafts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    kind: Mapped[str] = mapped_column(String(32))  # summary | case_diary | chargesheet | fir | ...
    text: Mapped[str] = mapped_column(Text)
    edited_text: Mapped[str | None] = mapped_column(Text)
    generated_by: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_by: Mapped[str | None] = mapped_column(String(40))
    updated_at: Mapped[datetime | None] = mapped_column(DateTime)


class RiskScore(Base):
    __tablename__ = "risk_scores"
    __table_args__ = (UniqueConstraint("entity_type", "entity_id"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(16))  # person | outlet | village
    entity_id: Mapped[str] = mapped_column(String(32))
    score: Mapped[float] = mapped_column(Float)
    band: Mapped[str] = mapped_column(String(8))  # high | medium | low
    reasons: Mapped[list | None] = mapped_column(JSON)
    model_version: Mapped[str] = mapped_column(String(40))
    as_of: Mapped[date] = mapped_column(Date)


class AuditLog(Base):
    """Append-only, hash-chained. Editing or deleting any row breaks the chain."""

    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime, index=True)
    actor: Mapped[str] = mapped_column(String(40), index=True)
    action: Mapped[str] = mapped_column(String(48), index=True)
    entity: Mapped[str | None] = mapped_column(String(24))
    entity_id: Mapped[str | None] = mapped_column(String(32))
    model: Mapped[str | None] = mapped_column(String(48))
    payload: Mapped[dict | None] = mapped_column(JSON)
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64))


Index("ix_mentions_case_role", PersonMention.case_id, PersonMention.role)
