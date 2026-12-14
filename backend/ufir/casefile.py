"""Assemble the complete picture of one case: structured facts, source-highlighted documents,
linked people and cases, a timeline, a summary, and draft documents."""

from __future__ import annotations

import difflib
import json
import re
from collections import Counter
from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ufir import audit, datasets, forms
from ufir.auth import can, mask_phone
from ufir.db.models import (
    Case,
    CaseEvent,
    CaseSection,
    CaseVehicle,
    District,
    Document,
    Draft,
    Person,
    PersonMention,
    RiskScore,
    Seizure,
    Station,
    Suggestion,
    User,
    Vehicle,
    Village,
)
from ufir.legal import ACT_SHORT, lookup
from ufir.llm import LLMUnavailable, get_provider
from ufir.synth.world import CATEGORIES

ITEM_LABEL = {"id_liquor": "ID liquor", "fermented_wash": "fermented jaggery wash", "ndpl": "non-duty-paid liquor",
              "imfl": "IMFL", "ganja": "ganja"}
STATUS_LABEL = {"under_investigation": "Under investigation", "charge_sheeted": "Charge sheet filed",
                "closed": "Closed"}
ACCUSED_STATUS = {"arrested": "Arrested", "to_be_arrested": "To be arrested", "notice_issued": "Notice issued, s.35(3)"}
SAMPLE_MARK = "[SAMPLE DATA - a made-up case, not a real person or record]"
ACCUSED_MORE = ("mandal", "dob", "nationality", "religion", "caste", "qualification", "marks", "door_no", "street",
                "locality", "district", "state", "pin", "email")
EVENT_KINDS = {
    "arrest": "Accused arrested", "notice_served": "Notice u/s 35(3) served", "remand": "Remanded to judicial custody",
    "bail": "Released on bail", "lab_sent": "Samples sent to the Chemical Examiner",
    "lab_report": "Chemical Examiner's report received", "charge_sheet": "Charge sheet filed",
    "confiscation": "Property confiscated", "auction": "Property auctioned", "disposal": "Case disposed by the court",
    "note": "Note",
}


def category_label(cat: str | None) -> str:
    return CATEGORIES.get(cat or "", {}).get("label", cat or "Unclassified")


def is_sample(case: Case) -> bool:
    """Made-up data: the whole sample data set, and any case entered with 'Fill a sample case'."""
    return (case.dataset or "sample") == "sample" or bool((case.extra or {}).get("sample"))


def qty_text(s: Seizure) -> str:
    if s.quantity is None:
        return ITEM_LABEL.get(s.item, s.item)
    if s.unit == "bottles":
        extra = f" (~{s.quantity_std:g} L)" if s.quantity_std else ""
        return f"{s.quantity:g} bottles of {ITEM_LABEL.get(s.item, s.item)}{extra}"
    return f"{s.quantity:g} {s.unit} of {ITEM_LABEL.get(s.item, s.item)}"


def person_risk(session: Session, person_id: int) -> dict | None:
    r = session.scalar(select(RiskScore).where(RiskScore.entity_type == "person",
                                               RiskScore.entity_id == str(person_id)))
    return {"score": r.score, "band": r.band, "reasons": r.reasons} if r else None


def accused_of(session: Session, case: Case, user: User) -> list[dict]:
    rows = list(session.scalars(select(PersonMention).where(
        PersonMention.case_id == case.id, PersonMention.role == "accused").order_by(PersonMention.accused_no)))
    by_person: dict[int, list[PersonMention]] = {}
    for m in rows:
        by_person.setdefault(m.person_id or -m.id, []).append(m)
    out = []
    for pid, ms in by_person.items():
        p = session.get(Person, pid) if pid > 0 else None
        reg = next((m for m in ms if m.source == "register"), ms[0])
        village = session.get(Village, p.village_id) if p and p.village_id else None
        x = reg.extra or {}
        out.append({
            "person_id": p.id if p else None,
            "mention_id": reg.id,
            "accused_no": reg.accused_no,
            "display_name": p.display_name if p else reg.name_raw,
            "names_in_records": sorted({m.name_raw for m in ms}),
            "alias": reg.alias_raw,
            "father": reg.father_raw,
            "age": reg.age,
            "gender": reg.gender,
            "village": village.name_en if village else reg.village_raw,
            "address": x.get("address"),
            "occupation": x.get("occupation"),
            "phone": mask_phone(reg.phone_norm, user),
            "status": reg.status,
            "status_label": ACCUSED_STATUS.get(reg.status or ""),
            "arrested_on": x.get("arrested_on"),
            "arrested_time": x.get("arrested_time"),
            "arrested_place": x.get("arrested_place"),
            "relative": x.get("relative"),
            # Further particulars the FIR form asks for; held only when an officer entered them.
            **{k: x.get(k) for k in ACCUSED_MORE},
            "case_count": p.case_count if p else 1,
            "network_id": p.network_id if p else None,
            "risk": person_risk(session, p.id) if (p and can(user, "view_risk")) else None,
        })
    return sorted(out, key=lambda a: a["accused_no"] or 99)


def highlights(session: Session, doc: Document) -> list[dict]:
    """Character spans of extracted values, for highlighting in the original text."""
    if doc.doc_type == "scan":
        return scan_highlights(doc.text)
    out = []
    for m in session.scalars(select(PersonMention).where(PersonMention.document_id == doc.id)):
        if m.span_start is not None:
            out.append({"start": m.span_start, "end": m.span_end, "kind": "person",
                        "label": f"A{m.accused_no}" if m.accused_no else m.role, "person_id": m.person_id,
                        "confidence": m.confidence})
    for s in session.scalars(select(Seizure).where(Seizure.document_id == doc.id)):
        if s.span_end:
            out.append({"start": s.span_start, "end": s.span_end, "kind": "seizure",
                        "label": ITEM_LABEL.get(s.item, s.item), "confidence": s.confidence})
    for cv, reg in session.execute(select(CaseVehicle, Vehicle.reg_norm).join(Vehicle).where(
            CaseVehicle.document_id == doc.id)):
        if cv.span_end:
            out.append({"start": cv.span_start, "end": cv.span_end, "kind": "vehicle", "label": reg,
                        "confidence": cv.confidence})
    for cs in session.scalars(select(CaseSection).where(CaseSection.document_id == doc.id)):
        if cs.span_end:
            out.append({"start": cs.span_start, "end": cs.span_end, "kind": "section",
                        "label": f"{ACT_SHORT.get(cs.act_id, cs.act_id)} s.{cs.section}", "valid": cs.valid})
    return sorted(out, key=lambda h: h["start"])


def paper_title(doc: Document) -> str | None:
    """For an uploaded paper: what kind of paper it is and its file name."""
    if doc.doc_type != "scan":
        return None
    from ufir import papers, scan

    meta = scan.info(doc.sha256) or {}
    kind = meta.get("kind") or papers.classify(doc.text, meta.get("filename", ""))
    return f"{papers.KINDS[kind]} · {meta.get('filename', 'paper')}"


def scan_highlights(text: str) -> list[dict]:
    """For a scanned paper: where the reader found each fact. Worked out on the fly from the text, so no
    person record is ever made from a scan (the officer's entry is the record)."""
    from ufir.extract import rules

    ex = rules.extract(text)
    out = [{"start": p.span[0], "end": p.span[1], "kind": "person", "label": f"A{p.accused_no or i}",
            "person_id": None, "confidence": p.confidence} for i, p in enumerate(ex.persons, 1) if p.span]
    out += [{"start": x.span[0], "end": x.span[1], "kind": "seizure", "label": ITEM_LABEL.get(x.item, x.item),
             "confidence": x.confidence} for x in ex.seizures]
    out += [{"start": v.span[0], "end": v.span[1], "kind": "vehicle", "label": v.reg_norm, "confidence": v.confidence}
            for v in ex.vehicles]
    return sorted(out, key=lambda h: h["start"])


def linked_cases(session: Session, case: Case, user: User) -> list[dict]:
    from ufir.auth import case_scope

    out: dict[int, dict] = {}
    pids = [p for p in session.scalars(select(PersonMention.person_id).where(
        PersonMention.case_id == case.id, PersonMention.role == "accused", PersonMention.person_id.is_not(None)))]
    for c, pid, name in session.execute(
        select(Case, Person.id, Person.display_name).join(PersonMention, PersonMention.case_id == Case.id)
        .join(Person, Person.id == PersonMention.person_id)
        .where(PersonMention.person_id.in_(pids), Case.id != case.id, case_scope(user)).distinct()
    ):
        e = out.setdefault(c.id, {"case_id": c.id, "crime_key": c.crime_key, "date": c.registered_on,
                                   "category": category_label(c.offence_category), "via": []})
        e["via"].append({"type": "person", "label": name, "person_id": pid})
    vids = list(session.scalars(select(CaseVehicle.vehicle_id).where(CaseVehicle.case_id == case.id)))
    for c, reg in session.execute(
        select(Case, Vehicle.reg_norm).join(CaseVehicle, CaseVehicle.case_id == Case.id)
        .join(Vehicle, Vehicle.id == CaseVehicle.vehicle_id)
        .where(CaseVehicle.vehicle_id.in_(vids), Case.id != case.id, case_scope(user)).distinct()
    ):
        e = out.setdefault(c.id, {"case_id": c.id, "crime_key": c.crime_key, "date": c.registered_on,
                                   "category": category_label(c.offence_category), "via": []})
        if not any(v["type"] == "vehicle" and v["label"] == reg for v in e["via"]):
            e["via"].append({"type": "vehicle", "label": reg})
    return sorted(out.values(), key=lambda e: e["date"] or date.min, reverse=True)


def timeline(session: Session, case: Case) -> list[dict]:
    ev = [{"date": case.registered_on, "event": "Case registered", "kind": "fir"}]
    for d in session.scalars(select(Document).where(Document.case_id == case.id).order_by(Document.doc_date)):
        label = {"fir": "FIR recorded", "case_diary": "Case diary entry", "chargesheet": "Charge sheet filed",
                 "scan": "Scanned paper attached"}.get(d.doc_type, d.doc_type)
        detail = None
        if d.doc_type == "case_diary":
            if re.search(r"absconding", d.text, re.I):
                detail = "Accused absconding"
            elif re.search(r"arrested", d.text, re.I):
                detail = "Accused arrested and remanded"
            m = re.search(r"previously involved in (Cr\.No\.\s*\S+)", d.text)
            if m:
                detail = (detail + "; " if detail else "") + f"earlier case found: {m.group(1)}"
        ev.append({"date": d.doc_date, "event": label, "detail": detail, "document_id": d.id, "kind": d.doc_type})
    for e in session.scalars(select(CaseEvent).where(CaseEvent.case_id == case.id).order_by(CaseEvent.id)):
        detail = e.detail
        if e.accused_no:
            detail = f"A{e.accused_no}" + (f": {detail}" if detail else "")
        if e.amount:
            detail = (detail + "; " if detail else "") + f"Rs. {e.amount:,.0f}"
        ev.append({"date": e.event_date, "event": EVENT_KINDS.get(e.kind, e.kind), "detail": detail,
                   "kind": "followup", "event_id": e.id, "by": e.created_by})
    return sorted(ev, key=lambda e: e["date"] or date.min)


def events_of(session: Session, case: Case) -> list[dict]:
    return [{"id": e.id, "date": e.event_date, "kind": e.kind, "label": EVENT_KINDS.get(e.kind, e.kind),
             "accused_no": e.accused_no, "detail": e.detail, "amount": e.amount, "by": e.created_by}
            for e in session.scalars(select(CaseEvent).where(CaseEvent.case_id == case.id)
                                     .order_by(CaseEvent.event_date, CaseEvent.id))]


def gaps(session: Session, case: Case, docs: list[Document]) -> list[str]:
    out = []
    today = datasets.today_for(session, case.dataset) if case.origin == "register" else date.today()
    if case.status == "under_investigation" and case.registered_on and (today - case.registered_on).days > 60:
        out.append(f"No charge sheet {(today - case.registered_on).days} days after registration")
    if any(re.search(r"absconding", d.text, re.I) for d in docs) and not any(
            re.search(r"arrested", d.text, re.I) for d in docs):
        out.append("An accused is still absconding")
    wanted = session.scalar(select(func.count()).select_from(PersonMention).where(
        PersonMention.case_id == case.id, PersonMention.role == "accused", PersonMention.status == "to_be_arrested"))
    if wanted:
        out.append(f"{wanted} accused still to be arrested")
    if case.origin == "portal" and case.entry_status == "draft":
        out.append("The entry is still a draft: check it and finalise the FIR")
    if case.dataset == "dept" and not case.village_id:
        out.append("No village recorded for the place of offence")
    if case.origin == "portal" and not case.charge_text:
        out.append("No section of law could be read from the entry")
    if not session.scalar(select(func.count()).select_from(Seizure).where(Seizure.case_id == case.id)) \
            and not (case.extra or {}).get("nos"):
        out.append("No seizure recorded")
    secs = list(session.scalars(select(CaseSection).where(CaseSection.case_id == case.id)))
    if any(not s.valid for s in secs):
        out.append("A cited section was not found in the verified catalogue")
    return out


def case_detail(session: Session, case: Case, user: User) -> dict:
    station = session.get(Station, case.station_id)
    district = session.get(District, case.district_id)
    village = session.get(Village, case.village_id) if case.village_id else None
    docs = list(session.scalars(select(Document).where(Document.case_id == case.id).order_by(Document.doc_date)))
    seizures = list(session.scalars(select(Seizure).where(Seizure.case_id == case.id).order_by(Seizure.id)))
    reg_seizures = [s for s in seizures if s.document_id is None] or seizures
    extra = case.extra or {}
    # Sample drawn and container, entered with the case; kept beside the seizures, in the same order.
    seizure_more = extra.get("seizure_more") or []
    vehicle_more = extra.get("vehicle_more") or {}
    vehicles = []
    for reg, vid, vkind in session.execute(select(Vehicle.reg_norm, Vehicle.id, Vehicle.kind).join(CaseVehicle).where(
            CaseVehicle.case_id == case.id).distinct()):
        n = session.scalar(select(func.count(func.distinct(CaseVehicle.case_id))).where(CaseVehicle.vehicle_id == vid))
        more = vehicle_more.get(reg) or {}
        vehicles.append({"registration": reg, "cases_with_this_vehicle": n, "kind": more.get("kind") or vkind,
                         **{k: more.get(k) for k in ("colour", "owner", "owner_address", "value")}})
    sections = []
    seen = set()
    for cs in session.scalars(select(CaseSection).where(CaseSection.case_id == case.id)):
        if cs.act_id in ("BNSS2023", "CRPC1973") or (cs.act_id, cs.section) in seen:
            continue
        seen.add((cs.act_id, cs.section))
        e = lookup(cs.act_id, cs.section) or {}
        sections.append({"act_id": cs.act_id, "act": ACT_SHORT.get(cs.act_id, cs.act_id), "section": cs.section,
                         "title": e.get("title"), "source": cs.source, "valid": cs.valid,
                         "source_url": e.get("source_url")})
    register_dept = case.dataset == "dept" and case.origin == "register"
    return {
        "case": {
            "id": case.id, "crime_key": case.crime_key, "crime_no": f"{case.crime_no}/{case.year}",
            "station": station.name, "station_id": station.id, "district": district.name_en,
            "registered_on": case.registered_on, "category": case.offence_category,
            "category_label": category_label(case.offence_category), "place_text": case.place_text,
            "village": {"id": village.id, "name": village.name_en, "name_te": village.name_te,
                        "lat": village.lat, "lon": village.lon} if village else None,
            "status": STATUS_LABEL.get(case.status or "", case.status)
            or ("Not recorded in the register" if register_dept else None),
            "brief": case.brief,
            "dataset": datasets.describe(case.dataset), "origin": case.origin, "entry_status": case.entry_status,
            "sample": is_sample(case), "sections_text": case.sections_text, "charge_text": case.charge_text,
            "detected_by": case.detected_by, "vehicles_count": case.vehicles_count or 0,
            "lat": case.lat, "lon": case.lon, "rules": extra.get("rules"), "accused_note": extra.get("accused_note"),
            "volumes": {k: extra.get(k) for k in ("litres", "kgs", "nos")} if "litres" in extra else None,
            "entry": {k: extra.get(k) for k in ("occurrence", "gd", "info_type", "beat_no", "complainant", "io",
                                                "property_value", "value_liquor", "value_vehicles", "delay_reason",
                                                "court", "lab", "witnesses", "village_text", "mandal_text")}
            if case.origin == "portal" else None,
            "created_by": case.created_by, "finalised_by": case.finalised_by, "finalised_at": case.finalised_at,
            "can_edit_entry": case.origin == "portal" and case.entry_status == "draft" and can(user, "register_case"),
        },
        "events": events_of(session, case),
        "accused": accused_of(session, case, user),
        "seizures": [{"item": ITEM_LABEL.get(s.item, s.item), "text": qty_text(s), "quantity": s.quantity,
                      "unit": s.unit, "quantity_std": s.quantity_std, "std_unit": s.std_unit,
                      "sample_ml": (seizure_more[i] or {}).get("sample_ml") if i < len(seizure_more) else None,
                      "container": (seizure_more[i] or {}).get("container") if i < len(seizure_more) else None}
                     for i, s in enumerate(reg_seizures)],
        "vehicles": vehicles,
        "sections": sections,
        "documents": [{"id": d.id, "external_id": d.external_id, "doc_type": d.doc_type, "doc_date": d.doc_date,
                       "language": d.language, "text": d.text, "extracted_by": d.extracted_by, "sha256": d.sha256,
                       "title": paper_title(d), "highlights": highlights(session, d)} for d in docs],
        "suggestions": [suggestion_json(s) for s in session.scalars(
            select(Suggestion).where(Suggestion.case_id == case.id).order_by(Suggestion.rank))],
        "drafts": [draft_json(d) for d in session.scalars(
            select(Draft).where(Draft.case_id == case.id).order_by(Draft.created_at.desc()))],
        "timeline": timeline(session, case),
        "gaps": gaps(session, case, docs),
        "linked_cases": linked_cases(session, case, user)[:25],
    }


def suggestion_json(s: Suggestion) -> dict:
    ev = s.evidence or {}
    return {"id": s.id, "act_id": s.act_id, "act": ev.get("act") or ACT_SHORT.get(s.act_id or "", s.act_id),
            "section": s.section, "rank": s.rank, "score": s.score, "rationale": s.rationale,
            "title": ev.get("title"), "summary": ev.get("summary"), "penalty": ev.get("penalty"),
            "source_url": ev.get("source_url"), "evidence": ev.get("evidence"), "notes": ev.get("notes"),
            "consistency_note": ev.get("consistency_note"), "status": s.status, "decided_by": s.decided_by,
            "generated_by": s.generated_by}


def draft_json(d: Draft) -> dict:
    kind, _, acc = d.kind.partition("/A")
    return {"id": d.id, "kind": kind, "accused_no": int(acc) if acc else None,
            "text": d.edited_text or d.text, "original": d.text,
            "edited": d.edited_text is not None, "generated_by": d.generated_by, "created_at": d.created_at,
            "updated_by": d.updated_by}


# --- Summaries and drafts ---------------------------------------------------------------------------


def summary_text(detail: dict) -> str:
    """Rule-based summary; a language model rewrites it when one is enabled."""
    c = detail["case"]
    acc = detail["accused"]
    parts = [f"Cr.No. {c['crime_no']} of {c['station']} ({c['district']}), registered "
             f"{c['registered_on']:%d %b %Y}: {c['category_label']} at "
             f"{(c['village'] or {}).get('name') or c['place_text']}."]
    if acc:
        bits = []
        for a in acc:
            b = f"A{a['accused_no'] or '?'} {a['display_name']}"
            if a["case_count"] and a["case_count"] > 1:
                b += f" ({a['case_count'] - 1} other case(s) on record"
                b += ", member of a detected network)" if a["network_id"] else ")"
            bits.append(b)
        parts.append("Accused: " + "; ".join(bits) + ".")
    if detail["seizures"]:
        parts.append("Seized: " + "; ".join(s["text"] for s in detail["seizures"]) + ".")
    if detail["vehicles"]:
        parts.append("Vehicles: " + ", ".join(
            v["registration"] + (f" (seen in {v['cases_with_this_vehicle']} cases)" if v["cases_with_this_vehicle"] > 1 else "")
            for v in detail["vehicles"]) + ".")
    if detail["sections"]:
        parts.append("Sections: " + ", ".join(f"{s['act']} s.{s['section']}" for s in detail["sections"]) + ".")
    if c.get("charge_text") and not detail["sections"]:
        parts.append(f"Sections: {c['charge_text']}.")
    if c.get("detected_by"):
        parts.append(f"Detected by: {c['detected_by']}.")
    wanted = sum(1 for a in acc if a.get("status") == "to_be_arrested")
    if wanted:
        parts.append(f"{wanted} of {len(acc)} accused still to be arrested.")
    if c["status"]:
        parts.append(f"Status: {c['status']}.")
    if detail["gaps"]:
        parts.append("Needs attention: " + "; ".join(detail["gaps"]) + ".")
    if detail["linked_cases"]:
        parts.append(f"Linked to {len(detail['linked_cases'])} other case(s) through the same people or vehicles.")
    return " ".join(parts)


SUMMARY_SYSTEM = (
    "You summarise Andhra Pradesh Prohibition & Excise case files for investigating officers. Write a "
    "brief, factual summary in plain English (6-10 sentences): what happened, who is accused and their "
    "history, what was seized, the legal sections, investigation status, and what needs attention. Use only "
    "the facts given. Do not speculate about guilt. Mention case numbers where relevant."
)


def generate_summary(session: Session, case: Case, user: User) -> Draft:
    detail = case_detail(session, case, user)
    base = summary_text(detail)
    provider = get_provider()
    text, by = base, "template"
    if not provider.is_offline:
        try:
            docs = "\n\n".join(f"[{d['doc_type']} {d['doc_date']}]\n{d['text']}" for d in detail["documents"])[:12000]
            text = provider.text(tier="reasoning", system=SUMMARY_SYSTEM,
                                 prompt=f"Structured facts:\n{base}\n\nOriginal documents:\n{docs}") or base
            by = provider.model_for("reasoning")
        except LLMUnavailable as e:
            text, by = base + f"\n\n(AI summary unavailable: {e})", "template"
    d = Draft(case_id=case.id, kind="summary", text=text, generated_by=by)
    session.add(d)
    session.flush()
    audit.record(session, actor=user.username, action="generate_summary", entity="case", entity_id=case.id,
                 model=by)
    return d


DRAFT_KINDS = tuple(forms.FORM_KINDS)
DRAFT_LABELS = {"summary": "Summary", **{k: v[0] for k, v in forms.FORM_KINDS.items()}}


# The documents whose account of the case a language model may draft, when the officer asks.
# Never the FIR: its contents are the informant's own statement.
AI_KINDS = ("chargesheet", "case_diary")

NARRATIVE_SYSTEM = (
    "You draft the account of the case for an Andhra Pradesh Prohibition & Excise charge sheet or case diary. "
    "You are given the facts of one case as JSON. Write ONE paragraph of 90 to 170 words, in formal English, "
    "third person, past tense, in the order: when and where, who detected it, what was found and with whom, "
    "what was seized and how it was kept, the sample drawn, who was arrested and who was not, and what has "
    "happened since. Refer to each accused by number and name (A1 Name). "
    "Rules you must not break: use ONLY the facts in the JSON; do not add any name, number, date, time, place, "
    "quantity, vehicle, section of law or event that is not there; where a fact needed for the sentence is "
    "missing, write ____ in its place; do not say the accused is guilty; do not give legal opinion. "
    "Output the paragraph only, with no heading and no notes."
)


def narrative_facts(detail: dict, ctx: dict) -> dict:
    """What the language model is given: the structured entry, nothing else."""
    c = detail["case"]
    occ = ctx.get("occurrence") or {}
    return {
        "crime_no": c["crime_no"], "station": c["station"], "district": c["district"],
        "date_of_registration": f"{c['registered_on']:%d-%m-%Y}",
        "date_of_offence": occ.get("date") or f"{c['registered_on']:%d-%m-%Y}", "time_of_offence": occ.get("time"),
        "place": forms._place(detail, ctx), "kind_of_offence": c.get("category_label") or c.get("category"),
        "sections": forms.charge_text(detail["sections"], ctx),
        "detected_by": forms._officer(ctx) or ctx.get("detected_by"),
        "investigating_officer": ", ".join(x for x in ((ctx.get("io") or {}).get("name"), (ctx.get("io") or {}).get("rank")) if x) or None,
        "accused": [{"no": f"A{a['accused_no']}", "name": a["display_name"], "father": a.get("father"), "age": a.get("age"),
                     "resident_of": forms._home(a), "status": forms.STATUS_WORDS.get(a.get("status") or "", a.get("status")),
                     "arrested_on": a.get("arrested_on")} for a in detail["accused"]],
        "seized": [{"what": s["text"], "kept_in": s.get("container"),
                    "sample_drawn_ml": s.get("sample_ml")} for s in detail["seizures"]],
        "vehicles": [forms._vehicle_text(v) for v in detail["vehicles"]],
        "witnesses": forms._witnesses(ctx),
        "after_registration": [{"date": f"{e['date']:%d-%m-%Y}", "what": e["label"], "accused": e["accused_no"] and f"A{e['accused_no']}",
                                "detail": e["detail"]} for e in detail.get("events", [])],
        "officer_note": ctx.get("fir_text") or c.get("brief"),
    }


RE_FIGURE = re.compile(r"\d[\d,]*(?:[.:/-]\d+)*")


def _figure_parts(figure: str) -> list[str]:
    """'06:30' -> ['6', '30']; '10-12-2026' -> ['10', '12', '2026']; '2,000' -> ['2000']."""
    return [part.lstrip("0") or "0" for part in re.split(r"[.:/-]", figure.replace(",", "")) if part]


def unsupported_figures(text: str, facts: dict) -> list[str]:
    """Figures (numbers, dates, times, quantities, vehicle and section numbers) that appear in the
    model's text but nowhere in the facts it was given. Anything listed is shown to the officer."""
    source = json.dumps(facts, ensure_ascii=False, default=str)
    known = {part for f in RE_FIGURE.findall(source) for part in _figure_parts(f)}
    out = []
    for f in RE_FIGURE.findall(text):
        if not all(part in known for part in _figure_parts(f)) and f not in out:
            out.append(f)
    return out


def ai_narrative(detail: dict, ctx: dict) -> tuple[str, str, list[str]]:
    """(paragraph with its notes to the officer, model name, figures not found in the entry).
    Raises LLMUnavailable when no model is switched on or a paid call is not approved."""
    provider = get_provider()
    if provider.is_offline:
        raise LLMUnavailable("The AI model is switched off (offline mode), so the account cannot be drafted by AI. "
                             "The document can still be made from the entry.")
    facts = narrative_facts(detail, ctx)
    text = (provider.text(tier="reasoning", system=NARRATIVE_SYSTEM,
                          prompt=json.dumps(facts, ensure_ascii=False, default=str, indent=1), max_tokens=1200) or "").strip()
    if not text:
        raise LLMUnavailable("The AI model returned no text")
    text = re.sub(r"\s*\n\s*", " ", text)
    model = provider.model_for("reasoning") or provider.name
    missing = unsupported_figures(text, facts)
    note = f"[The paragraph above was drafted by an AI model ({model}) from the case entry. Officer to check every fact before signing.]"
    if missing:
        note += ("\n[CHECK: these figures are in the AI text but not in the entry: " + ", ".join(missing[:12])
                 + ". Correct or remove them.]")
    return text + "\n" + note, model, missing


def generate_draft(session: Session, case: Case, kind: str, user: User, accused_no: int | None = None,
                   ai: bool = False) -> Draft:
    """One draft, in the department's format (ufir.forms). The department's wording is kept exactly
    and filled from the case. Forms addressed to one accused are stored per accused. Drafts of made-up
    cases carry a line saying so.

    With ai=True (charge sheet and case diary only) the one paragraph that tells the account of the
    case is drafted by the language model from the structured entry; everything else stays the format.
    The paragraph is marked as AI-drafted, and any figure in it that is not in the entry is listed."""
    if kind not in forms.FORM_KINDS:
        raise ValueError("kind must be one of: " + ", ".join(forms.FORM_KINDS))
    if ai and kind not in AI_KINDS:
        raise ValueError("AI drafting is offered only for the charge sheet and the case diary")
    detail = case_detail(session, case, user)
    accepted = [{"act": ACT_SHORT.get(s.act_id or "", s.act_id), "section": s.section} for s in session.scalars(
        select(Suggestion).where(Suggestion.case_id == case.id, Suggestion.status == "accepted"))]
    # A section accepted in more than one round of suggestions is cited once.
    accepted = list({(a["act"], a["section"]): a for a in accepted}.values())
    stored_kind = kind
    per_accused = forms.FORM_KINDS[kind][1]
    if per_accused and detail["accused"]:
        accused_no = accused_no or detail["accused"][0]["accused_no"]
        stored_kind = f"{kind}/A{accused_no}"
    ctx = forms.form_context(session, case)
    if accepted:
        ctx["charge"] = None  # the officer has since accepted sections: cite those
    by, unsupported = "template", None
    if ai:
        ctx["narrative"], by, unsupported = ai_narrative(detail, ctx)
    text = forms.build(kind, detail, accepted or detail["sections"], ctx, accused_no if per_accused else None)
    if is_sample(case):
        text = SAMPLE_MARK + "\n" + text
    d = Draft(case_id=case.id, kind=stored_kind, text=text, generated_by=by)
    session.add(d)
    session.flush()
    audit.record(session, actor=user.username, action=f"draft_{kind}", entity="case", entity_id=case.id, model=by,
                 payload={"accused_no": accused_no} if per_accused and accused_no else (
                     {"ai_narrative": True, "figures_not_in_entry": unsupported} if ai else None))
    return d


def save_draft_edit(session: Session, draft: Draft, text: str, user: User) -> Draft:
    before = draft.edited_text or draft.text
    diff = list(difflib.unified_diff(before.splitlines(), text.splitlines(), lineterm="", n=0))
    draft.edited_text = text
    draft.updated_by = user.username
    draft.updated_at = datetime.utcnow()
    audit.record(session, actor=user.username, action="edit_draft", entity="draft", entity_id=draft.id,
                 payload={"case_id": draft.case_id, "diff": diff[:200]})
    return draft
