"""One search box for everything: case text, people (any spelling or script), vehicles, phones.
Every result is limited to what the signed-in officer is allowed to see."""

from __future__ import annotations

import re
from datetime import date, timedelta
from functools import lru_cache

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from ufir.auth import case_scope, mask_phone
from ufir.db.models import Case, CaseVehicle, Mandal, Person, PersonMention, RiskScore, Station, User, Vehicle, Village
from ufir.nlp.names import name_similarity, parse_name
from ufir.nlp.parsers import normalize_phone, normalize_vehicle


def scoped_person_ids(session: Session, user: User):
    return (select(PersonMention.person_id).join(Case, Case.id == PersonMention.case_id)
            .where(case_scope(user), PersonMention.person_id.is_not(None)))


def find_people(session: Session, user: User, q: str, limit: int = 10) -> list[dict]:
    qp = parse_name(q)
    if not qp.tokens:
        return []
    keys = {t[:3] for t in qp.tokens}
    allowed = set(session.scalars(scoped_person_ids(session, user).distinct()))
    out = []
    for p in session.scalars(select(Person).where(Person.id.in_(allowed))):
        names = [p.display_name, *(p.aliases or [])]
        toks = {t[:3] for n in names for t in parse_name(n).tokens}
        if not (keys & toks):
            continue
        sim = max(name_similarity(q, n) for n in names)
        if sim >= 0.78:
            out.append({"person_id": p.id, "name": p.display_name, "father": p.father_name,
                        "cases": p.case_count, "network_id": p.network_id, "score": round(sim, 3),
                        "matched_variants": [n for n in names if name_similarity(q, n) >= 0.78][:4]})
    out.sort(key=lambda r: (-r["score"], -r["cases"]))
    return out[:limit]


def fts_query(q: str) -> str | None:
    words = re.findall(r"\w+", q)
    return " ".join(f'"{w}"*' for w in words) if words else None


def find_cases_text(session: Session, user: User, q: str, limit: int = 20) -> list[dict]:
    fq = fts_query(q)
    if not fq:
        return []
    rows = session.execute(text(
        "SELECT case_id, kind, snippet(documents_fts, 3, '[', ']', ' … ', 12) AS snip, bm25(documents_fts) AS r "
        "FROM documents_fts WHERE documents_fts MATCH :q ORDER BY r LIMIT 300"), {"q": fq}).all()
    allowed = set(session.scalars(select(Case.id).where(case_scope(user), Case.id.in_([r[0] for r in rows if r[0]]))))
    seen, out = set(), []
    for cid, kind, snip, _ in rows:
        if cid in allowed and cid not in seen:
            seen.add(cid)
            out.append({"case_id": cid, "match_in": "document" if kind == "doc" else "register", "snippet": snip})
    if out:
        cases = {c.id: c for c in session.scalars(select(Case).where(Case.id.in_([o["case_id"] for o in out])))}
        for o in out:
            c = cases[o["case_id"]]
            o.update({"crime_key": c.crime_key, "date": c.registered_on, "category": c.offence_category,
                      "station_id": c.station_id})
    return out[:limit]


def search(session: Session, user: User, q: str) -> dict:
    q = q.strip()
    res: dict = {"query": q, "vehicles": [], "phones": [], "people": [], "cases": []}
    if not q:
        return res
    reg = normalize_vehicle(q)
    if reg:
        rows = session.execute(
            select(Case.id, Case.crime_key, Case.registered_on, Case.offence_category)
            .join(CaseVehicle, CaseVehicle.case_id == Case.id).join(Vehicle, Vehicle.id == CaseVehicle.vehicle_id)
            .where(Vehicle.reg_norm == reg, case_scope(user)).distinct()).all()
        res["vehicles"] = [{"registration": reg, "cases": [
            {"case_id": r[0], "crime_key": r[1], "date": r[2], "category": r[3]} for r in rows]}]
    phone = normalize_phone(q)
    if phone:
        pids = set(session.scalars(select(PersonMention.person_id).join(Case).where(
            PersonMention.phone_norm == phone, case_scope(user))))
        res["phones"] = [{"phone": mask_phone(phone, user),
                          "people": [{"person_id": p.id, "name": p.display_name, "cases": p.case_count}
                                     for p in session.scalars(select(Person).where(Person.id.in_(pids)))]}]
    if not reg and not phone:
        res["people"] = find_people(session, user, q)
    res["cases"] = find_cases_text(session, user, q)
    return res


def hotspots(session: Session, user: User, start: date, end: date, category: str | None = None) -> list[dict]:
    """Case counts per village for a period, with change against the previous period of equal length."""
    span = end - start
    prev_start = start - span

    def counts(a: date, b: date) -> dict[str, int]:
        q = (select(Case.village_id, func.count()).where(case_scope(user), Case.registered_on >= a,
                                                         Case.registered_on < b, Case.village_id.is_not(None))
             .group_by(Case.village_id))
        if category:
            q = q.where(Case.offence_category == category)
        return dict(session.execute(q).all())

    now, before = counts(start, end), counts(prev_start, start)
    risk = dict(session.execute(select(RiskScore.entity_id, RiskScore.score).where(RiskScore.entity_type == "village")).all())
    villages = {v.id: v for v in session.scalars(select(Village).where(Village.id.in_(set(now) | set(before))))}
    mandals = {m.id: m for m in session.scalars(select(Mandal))}
    out = []
    for vid in set(now) | set(before):
        v = villages[vid]
        n, b = now.get(vid, 0), before.get(vid, 0)
        z = (n - b) / ((b + 1) ** 0.5)
        out.append({"village_id": vid, "name": v.name_en, "name_te": v.name_te, "lat": v.lat, "lon": v.lon,
                    "mandal": mandals[v.mandal_id].name_en, "border_state": mandals[v.mandal_id].border_state,
                    "cases": n, "previous": b, "change": n - b, "emerging": n >= 3 and z >= 2.0,
                    "risk_next_month": risk.get(vid)})
    return sorted(out, key=lambda r: -r["cases"])


# --- Examples that are sure to find something ---------------------------------------------------------
#
# An empty result page teaches nothing. When a search finds nothing (or before the first search), the page
# offers a few searches taken from the officer's own jurisdiction, each showing one thing the search can do:
# a name spelled differently across cases, a name typed with initials, a vehicle number typed any way, a
# place. Every example is run before it is offered, so none of them comes back empty.

_EXAMPLES_TTL = 600  # seconds; the records do not change fast enough to work these out on every visit
_examples_cache: dict[str, tuple[float, list[dict]]] = {}


def _initials_form(name: str) -> str | None:
    """"Kolla Venkata Ramana" -> "K. V. Ramana": the way names are often written in the papers."""
    words = [w for w in re.split(r"\s+", name.strip()) if w]
    if len(words) < 2 or any(len(w) < 2 for w in words):
        return None
    return " ".join(f"{w[0]}." for w in words[:-1]) + " " + words[-1]


def _spaced_vehicle(reg: str) -> str:
    """"AP05CD6789" -> "ap 05 cd 6789": shows that the format does not matter."""
    m = re.fullmatch(r"([A-Z]{2})(\d{1,2})([A-Z]{0,3})(\d{1,4})", reg)
    return " ".join(g for g in m.groups() if g).lower() if m else reg.lower()


def examples(session: Session, user: User, limit: int = 5) -> list[dict]:
    import time

    from ufir.auth import dataset_of

    key = f"{user.username}:{dataset_of(user)}"
    hit = _examples_cache.get(key)
    if hit and time.time() - hit[0] < _EXAMPLES_TTL:
        return hit[1]

    scope_ids = scoped_person_ids(session, user).distinct().scalar_subquery()
    candidates: list[dict] = []
    # Names only on the sample data: the department masked its accused ("Test Accused-N"), and those
    # labels are not identities worth offering as names to search for.
    if dataset_of(user) != "dept":
        people = list(session.scalars(select(Person).where(Person.id.in_(scope_ids), Person.case_count >= 2)
                                      .order_by(Person.case_count.desc()).limit(60)))
        spelled = next((p for p in people if any(a and a.strip().lower() != p.display_name.strip().lower()
                                                 for a in (p.aliases or []))), None)
        if spelled:
            alias = next(a for a in spelled.aliases if a.strip().lower() != spelled.display_name.strip().lower())
            candidates.append({"q": alias, "label": "A name spelled differently across cases", "person_id": spelled.id,
                               "why": f"Written \u201c{alias}\u201d in one case; found as {spelled.display_name}, "
                                      f"booked in {spelled.case_count} cases."})
        top = next((p for p in people if p is not spelled and _initials_form(p.display_name)), None)
        if top:
            candidates.append({"q": _initials_form(top.display_name), "label": "A name typed with initials",
                               "person_id": top.id,
                               "why": f"Finds {top.display_name}, booked in {top.case_count} cases."})
        net = session.scalar(select(Person).where(Person.id.in_(scope_ids), Person.network_id.is_not(None))
                             .order_by(Person.centrality.desc().nulls_last()).limit(1))
        if net and net not in (spelled, top):
            candidates.append({"q": net.display_name, "label": "Someone in a network", "person_id": net.id,
                               "why": f"A key person in Network {net.network_id}: open them to see who they are linked to."})
    veh = session.execute(
        select(Vehicle.reg_norm, func.count(func.distinct(CaseVehicle.case_id)).label("n"))
        .join(CaseVehicle, CaseVehicle.vehicle_id == Vehicle.id).join(Case, Case.id == CaseVehicle.case_id)
        .where(case_scope(user), Case.origin != "portal")  # not cases typed in u-FIR, which may be tests
        .group_by(Vehicle.reg_norm).order_by(text("n DESC")).limit(1)).first()
    if veh:
        candidates.append({"q": _spaced_vehicle(veh[0]), "label": "A vehicle number, typed any way",
                           "why": f"{veh[0]} was seized in {veh[1]} case{'s' if veh[1] != 1 else ''}."})
    place = session.execute(
        select(Village.name_en, func.count(Case.id).label("n")).join(Case, Case.village_id == Village.id)
        .where(case_scope(user), Case.origin != "portal").group_by(Village.name_en).order_by(text("n DESC")).limit(1)).first()
    if place:
        candidates.append({"q": place[0], "label": "A place, in the case text",
                           "why": f"The village with the most cases here ({place[1]})."})

    out = []
    for c in candidates:
        res = search(session, user, c["q"])
        pid = c.pop("person_id", None)
        found = (any(p["person_id"] == pid for p in res["people"]) if pid
                 else bool(res["vehicles"] and res["vehicles"][0]["cases"]) or bool(res["cases"]) or bool(res["people"]))
        if found:
            out.append(c)
        if len(out) >= limit:
            break
    _examples_cache[key] = (time.time(), out)
    return out
