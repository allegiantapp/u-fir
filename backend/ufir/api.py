"""u-FIR REST API. Every endpoint resolves the signed-in officer and scopes data to them.

Run: uvicorn ufir.api:app --reload  (from backend/)
"""

from __future__ import annotations

import csv
import io
import json
from collections import Counter
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from ufir import audit, casefile, datasets, forms, graph, guidance, legal, register, reports
from ufir.assistant import ask
from ufir.auth import (
    PERMISSIONS,
    ROLES,
    can,
    case_scope,
    dataset_of,
    issue_token,
    mask_phone,
    read_token,
    station_scope,
)
from ufir.config import REPO_ROOT, get_settings
from ufir.db import get_session, init_db
from ufir.db.models import (
    AuditLog,
    Case,
    DecoyCheck,
    District,
    Document,
    Draft,
    Outlet,
    Person,
    PersonMention,
    ReviewItem,
    RiskScore,
    Seizure,
    Station,
    Suggestion,
    User,
    Village,
)
from ufir.llm import LLMUnavailable, get_provider
from ufir.search import hotspots, scoped_person_ids, search

@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()  # creates missing tables and adds new columns to an existing database, keeping its data
    yield


app = FastAPI(title="u-FIR API", version="0.2.0", lifespan=lifespan,
              description="AI-Enabled Unified FIR prototype - AP Prohibition & Excise Department "
                          "(department test data and sample data, held apart)")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])


# --- Auth ----------------------------------------------------------------------------------------


def current_user(request: Request, s: Session = Depends(get_session)) -> User:
    auth = request.headers.get("authorization", "")
    username = read_token(auth.removeprefix("Bearer ").strip()) if auth.startswith("Bearer ") else None
    user = s.scalar(select(User).where(User.username == username)) if username else None
    if not user:
        raise HTTPException(401, "Sign in required")
    return user


def require(user: User, perm: str) -> None:
    if not can(user, perm):
        raise HTTPException(403, f"Your role ({ROLES[user.role]}) cannot do this")


def user_json(u: User, s: Session) -> dict:
    st = s.get(Station, u.station_id) if u.station_id else None
    return {"username": u.username, "full_name": u.full_name, "role": u.role, "role_label": ROLES[u.role],
            "station_id": u.station_id, "station": st.name if st else None, "district_id": u.district_id,
            "permissions": sorted(PERMISSIONS[u.role]), "dataset": datasets.describe(dataset_of(u))}


def today_of(s: Session, user: User) -> date:
    """The 'as of' date of the officer's data set (the day after its last register entry)."""
    return datasets.today_for(s, dataset_of(user))


class LoginIn(BaseModel):
    username: str


@app.get("/api/auth/users")
def demo_users(s: Session = Depends(get_session)):
    """Demo accounts (the pilot would use the department's single sign-on)."""
    return [user_json(u, s) for u in s.scalars(select(User).order_by(User.dataset, User.role, User.username))]


@app.post("/api/auth/login")
def login(body: LoginIn, s: Session = Depends(get_session)):
    u = s.scalar(select(User).where(User.username == body.username))
    if not u:
        raise HTTPException(404, "Unknown user")
    audit.record(s, actor=u.username, action="login")
    return {"token": issue_token(u), "user": user_json(u, s)}


@app.get("/api/me")
def me(user: User = Depends(current_user), s: Session = Depends(get_session)):
    return user_json(user, s)


def _spent() -> float:
    from ufir.llm.cost import spent_usd

    return spent_usd()


@app.get("/api/system")
def system(user: User = Depends(current_user), s: Session = Depends(get_session)):
    from ufir.config import Settings

    p = get_provider()
    # Read afresh, as the spending guard does before every call, so a changed limit or approval shows at once.
    st = Settings()
    ds = datasets.describe(dataset_of(user))
    claude = p.name == "claude"
    spent = _spent() if claude else None
    stopped = claude and (spent >= st.spend_limit_usd or not st.paid_api_approved)
    return {"llm_provider": p.name, "model_bulk": p.model_for("bulk") or None,
            "model_reasoning": p.model_for("reasoning") or None,
            "model_chat": p.model_for("chat") or None,
            "paid_api_approved": st.paid_api_approved if claude else None,
            "ai_spent_usd": spent,
            "ai_limit_usd": st.spend_limit_usd if claude else None,
            # True when no further Claude call will be made: the limit is used up, or approval was withdrawn.
            "ai_stopped": stopped if claude else None,
            "ai_stop_reason": ("limit" if spent >= st.spend_limit_usd else "not_approved") if stopped else None,
            "data": f"{ds['label']} - {ds['note']}", "dataset": ds, "data_until": today_of(s, user)}


# --- Dashboard ------------------------------------------------------------------------------------


@app.get("/api/dashboard")
def dashboard(user: User = Depends(current_user), s: Session = Depends(get_session)):
    TODAY = today_of(s, user)
    in_scope = case_scope(user)
    # Counts are of the loaded register. Cases entered through u-FIR are shown beside them, never mixed in.
    scope = and_(in_scope, Case.origin == "register")
    entered = dict(s.execute(select(Case.entry_status, func.count()).where(in_scope, Case.origin == "portal")
                             .group_by(Case.entry_status)).all())
    accused = dict(s.execute(
        select(PersonMention.status, func.count()).join(Case, Case.id == PersonMention.case_id)
        .where(scope, PersonMention.role == "accused", PersonMention.source == "register")
        .group_by(PersonMention.status)).all())
    total = s.scalar(select(func.count()).select_from(Case).where(scope))
    last90 = s.scalar(select(func.count()).select_from(Case).where(scope, Case.registered_on >= TODAY - timedelta(days=90)))
    prev90 = s.scalar(select(func.count()).select_from(Case).where(
        scope, Case.registered_on >= TODAY - timedelta(days=180), Case.registered_on < TODAY - timedelta(days=90)))
    pending = s.scalar(select(func.count()).select_from(Case).where(scope, Case.status == "under_investigation"))
    people_q = select(Person).where(Person.id.in_(scoped_person_ids(s, user)))
    people = list(s.scalars(people_q))
    by_cat = s.execute(select(Case.offence_category, func.count()).where(scope).group_by(Case.offence_category)).all()
    ym = func.strftime("%Y-%m", Case.registered_on).label("ym")
    monthly = s.execute(select(ym, Case.offence_category, func.count())
                        .where(scope).group_by(ym, Case.offence_category).order_by(ym)).all()
    hs = hotspots(s, user, TODAY - timedelta(days=180), TODAY)[:8]
    review_open = s.scalar(select(func.count()).select_from(ReviewItem).where(
        ReviewItem.status == "open", station_scope(user, ReviewItem.station_id, ReviewItem.district_id)))
    recent = list(s.scalars(select(Case).where(in_scope).order_by(Case.registered_on.desc(), Case.id.desc()).limit(8)))
    # Property seized, as written in the register (quantities read from documents are not added, to avoid counting twice).
    seized = {"liquor_l": 0.0, "wash_l": 0.0, "ganja_kg": 0.0}
    for item, unit, qty in s.execute(
            select(Seizure.item, Seizure.std_unit, func.sum(Seizure.quantity_std)).join(Case, Case.id == Seizure.case_id)
            .where(scope, Seizure.source == "register").group_by(Seizure.item, Seizure.std_unit)).all():
        name = (item or "").lower()
        if "ganja" in name:
            seized["ganja_kg"] += (qty or 0) if unit == "kg" else 0
        elif "wash" in name:
            seized["wash_l"] += (qty or 0) if unit == "L" else 0
        elif unit == "L":
            seized["liquor_l"] += qty or 0
    return {
        "dataset": datasets.describe(dataset_of(user)), "as_of": TODAY,
        "kpis": {"cases_total": total, "cases_last_90_days": last90, "cases_previous_90_days": prev90,
                 "under_investigation": pending, "people_on_record": len(people),
                 "repeat_offenders": sum(1 for p in people if p.case_count >= 2),
                 "networks": len({p.network_id for p in people if p.network_id}), "review_open": review_open,
                 "accused_entries": sum(accused.values()), "accused_arrested": accused.get("arrested", 0),
                 "accused_to_be_arrested": accused.get("to_be_arrested", 0),
                 "entered_final": entered.get("final", 0), "entered_draft": entered.get("draft", 0),
                 "seized_liquor_l": round(seized["liquor_l"]), "seized_wash_l": round(seized["wash_l"]),
                 "seized_ganja_kg": round(seized["ganja_kg"], 1)},
        "by_category": [{"category": c, "label": casefile.category_label(c), "cases": n} for c, n in by_cat],
        "monthly": [{"month": m, "category": c, "cases": n} for m, c, n in monthly],
        "hotspots": hs,
        "recent_cases": [{"case_id": c.id, "crime_key": c.crime_key, "date": c.registered_on,
                          "category": casefile.category_label(c.offence_category), "status": c.status,
                          "origin": c.origin, "entry_status": c.entry_status} for c in recent],
    }


# --- Cases ------------------------------------------------------------------------------------------


@app.get("/api/cases")
def list_cases(user: User = Depends(current_user), s: Session = Depends(get_session),
               category: str | None = None, station_id: str | None = None, year: int | None = None,
               status: str | None = None, with_documents: bool = False, origin: str | None = None,
               page: int = 1, page_size: int = Query(25, le=100)):
    q = select(Case).where(case_scope(user))
    if origin in ("register", "portal"):
        q = q.where(Case.origin == origin)
    if category:
        q = q.where(Case.offence_category == category)
    if station_id:
        q = q.where(Case.station_id == station_id)
    if year:
        q = q.where(Case.year == year)
    if status:
        q = q.where(Case.status == status)
    if with_documents:
        q = q.where(Case.has_documents.is_(True))
    total = s.scalar(select(func.count()).select_from(q.subquery()))
    rows = list(s.scalars(q.order_by(Case.registered_on.desc(), Case.id.desc())
                          .offset((page - 1) * page_size).limit(page_size)))
    villages = {v.id: v.name_en for v in s.scalars(select(Village).where(Village.id.in_([c.village_id for c in rows])))}
    acc = Counter(s.scalars(select(PersonMention.case_id).where(
        PersonMention.case_id.in_([c.id for c in rows]), PersonMention.source == "register")))
    return {"total": total, "page": page, "items": [
        {"case_id": c.id, "crime_key": c.crime_key, "crime_no": f"{c.crime_no}/{c.year}", "station_id": c.station_id,
         "date": c.registered_on, "category": c.offence_category, "category_label": casefile.category_label(c.offence_category),
         "village": villages.get(c.village_id), "status": c.status, "accused": acc.get(c.id, 0),
         "has_documents": c.has_documents, "origin": c.origin, "entry_status": c.entry_status,
         "charge": c.charge_text} for c in rows]}


def get_case_or_404(s: Session, user: User, case_id: int) -> Case:
    c = s.scalar(select(Case).where(Case.id == case_id, case_scope(user)))
    if not c:
        raise HTTPException(404, "Case not found in your jurisdiction")
    return c


@app.get("/api/cases/{case_id}")
def get_case(case_id: int, user: User = Depends(current_user), s: Session = Depends(get_session)):
    c = get_case_or_404(s, user, case_id)
    audit.record(s, actor=user.username, action="view_case", entity="case", entity_id=c.id)
    return casefile.case_detail(s, c, user)


@app.post("/api/cases/{case_id}/summary")
def case_summary(case_id: int, user: User = Depends(current_user), s: Session = Depends(get_session)):
    d = casefile.generate_summary(s, get_case_or_404(s, user, case_id), user)
    return casefile.draft_json(d)


@app.get("/api/cases/{case_id}/guidance")
def case_guidance(case_id: int, user: User = Depends(current_user), s: Session = Depends(get_session)):
    """What to ask and what to do next in a case, with the reason for each, by fixed rules. A separate
    call from the case itself, so that the case file opens even if this panel cannot be worked out."""
    c = get_case_or_404(s, user, case_id)
    return {**guidance.for_case(casefile.case_detail(s, c, user)), "todo": guidance.todo_of(c)}


class TodoItemIn(BaseModel):
    kind: str  # question | action
    text: str
    why: str = ""


class TodoIn(BaseModel):
    items: list[TodoItemIn]
    made_from: str = ""


class TickIn(BaseModel):
    done: bool


def _todo_call(fn, *args):
    try:
        return fn(*args)
    except guidance.TodoError as e:
        raise HTTPException(409, str(e)) from e


@app.post("/api/cases/{case_id}/todo")
def make_todo(case_id: int, body: TodoIn, user: User = Depends(current_user), s: Session = Depends(get_session)):
    """The panel's questions and next steps, kept with the case as a to-do list the officer ticks off."""
    require(user, "edit_drafts")
    c = get_case_or_404(s, user, case_id)
    return _todo_call(guidance.make_todo, s, c, user.username, [i.model_dump() for i in body.items], body.made_from)


@app.patch("/api/cases/{case_id}/todo/{item_id}")
def tick_todo(case_id: int, item_id: int, body: TickIn, user: User = Depends(current_user),
              s: Session = Depends(get_session)):
    require(user, "edit_drafts")
    c = get_case_or_404(s, user, case_id)
    return _todo_call(guidance.tick_todo, s, c, user.username, item_id, body.done)


class TodoEditIn(BaseModel):
    text: str
    why: str = ""


class TodoAddIn(TodoEditIn):
    kind: str  # question | action


@app.post("/api/cases/{case_id}/todo/items")
def add_todo_item(case_id: int, body: TodoAddIn, user: User = Depends(current_user), s: Session = Depends(get_session)):
    """An item the officer adds to the case's to-do list in their own words."""
    require(user, "edit_drafts")
    c = get_case_or_404(s, user, case_id)
    return _todo_call(guidance.add_todo_item, s, c, user.username, body.kind, body.text, body.why)


@app.put("/api/cases/{case_id}/todo/{item_id}")
def edit_todo_item(case_id: int, item_id: int, body: TodoEditIn, user: User = Depends(current_user),
                   s: Session = Depends(get_session)):
    """New wording for an item; the old wording is kept in the audit trail."""
    require(user, "edit_drafts")
    c = get_case_or_404(s, user, case_id)
    return _todo_call(guidance.edit_todo_item, s, c, user.username, item_id, body.text, body.why)


@app.delete("/api/cases/{case_id}/todo/{item_id}")
def remove_todo_item(case_id: int, item_id: int, user: User = Depends(current_user), s: Session = Depends(get_session)):
    require(user, "edit_drafts")
    c = get_case_or_404(s, user, case_id)
    return _todo_call(guidance.remove_todo_item, s, c, user.username, item_id)


@app.delete("/api/cases/{case_id}/todo")
def drop_todo(case_id: int, user: User = Depends(current_user), s: Session = Depends(get_session)):
    require(user, "edit_drafts")
    guidance.drop_todo(s, get_case_or_404(s, user, case_id), user.username)
    return {"ok": True}


class FeedbackIn(BaseModel):
    text: str


@app.get("/api/cases/{case_id}/feedback")
def case_feedback(case_id: int, user: User = Depends(current_user), s: Session = Depends(get_session)):
    from ufir import feedback

    return feedback.feedback_of(get_case_or_404(s, user, case_id))


@app.post("/api/cases/{case_id}/feedback")
def add_case_feedback(case_id: int, body: FeedbackIn, user: User = Depends(current_user),
                      s: Session = Depends(get_session)):
    """An officer's feedback on the case, added under their name; earlier feedback is kept as it was."""
    from ufir import feedback

    require(user, "view_cases")
    try:
        return feedback.add_feedback(s, get_case_or_404(s, user, case_id), user, body.text)
    except feedback.FeedbackError as e:
        raise HTTPException(400, str(e)) from e


class GuidanceIn(BaseModel):
    kind: str  # case | reading | brief
    case_id: int | None = None
    text: str | None = None
    scan_ids: list[str] | None = None


@app.post("/api/guidance/ai")
def guidance_ai(body: GuidanceIn, user: User = Depends(current_user), s: Session = Depends(get_session)):
    """The same panel, rewritten and extended by the AI model. The facts are gathered again here from the
    record, never taken from the browser. If the model is off, over its limit or fails, the fixed rules'
    panel comes back with a note, so the screen always has an answer."""
    from ufir import papers

    entity, entity_id = "scan", None
    if body.kind == "case":
        if body.case_id is None:
            raise HTTPException(400, "case_id is needed")
        c = get_case_or_404(s, user, body.case_id)
        facts = guidance.from_case(casefile.case_detail(s, c, user))
        entity, entity_id = "case", c.id
    elif body.kind == "reading":
        require(user, "edit_drafts")
        text = body.text or ""
        if not text.strip() or len(text) > 60_000:
            raise HTTPException(400, "Send the FIR text that was read")
        facts = guidance.from_reading(_reading(text), text)
    elif body.kind == "brief":
        require(user, "edit_drafts")
        facts = guidance.from_brief(papers.analyse(_papers(s, user, body.scan_ids or [])))
    else:
        raise HTTPException(400, "kind must be case, reading or brief")
    out = guidance.advise_both(facts, ai=True)
    audit.record(s, actor=user.username, action="guidance_ai", entity=entity, entity_id=entity_id,
                 model=out.get("model") or "rules",
                 payload={"kind": body.kind, "questions": len(out["questions"]), "actions": len(out["actions"]),
                          "fallback": out.get("note")})
    return out


@app.post("/api/cases/{case_id}/suggest-sections")
def suggest_sections(case_id: int, user: User = Depends(current_user), s: Session = Depends(get_session)):
    rows = legal.suggest(s, get_case_or_404(s, user, case_id), user.username)
    return [casefile.suggestion_json(r) for r in rows]


class DecisionIn(BaseModel):
    decision: str  # accept | reject


@app.post("/api/suggestions/{sid}/decision")
def decide_suggestion(sid: int, body: DecisionIn, user: User = Depends(current_user), s: Session = Depends(get_session)):
    require(user, "decide_suggestions")
    sug = s.get(Suggestion, sid)
    if not sug:
        raise HTTPException(404)
    get_case_or_404(s, user, sug.case_id)
    legal.decide(s, sug, body.decision, user.username)
    return casefile.suggestion_json(sug)


class DraftIn(BaseModel):
    kind: str  # chargesheet | case_diary | fir | notice_35_3 | arrest_grounds | arrest_intimation
    accused_no: int | None = None  # for forms addressed to one accused
    ai: bool = False  # draft the account of the case with the language model (charge sheet, case diary)


@app.post("/api/cases/{case_id}/drafts")
def create_draft(case_id: int, body: DraftIn, user: User = Depends(current_user), s: Session = Depends(get_session)):
    require(user, "edit_drafts")
    if body.kind not in casefile.DRAFT_KINDS:
        raise HTTPException(400, "kind must be one of: " + ", ".join(casefile.DRAFT_KINDS))
    try:
        return casefile.draft_json(casefile.generate_draft(s, get_case_or_404(s, user, case_id), body.kind, user,
                                                           body.accused_no, ai=body.ai))
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    except LLMUnavailable as e:
        raise HTTPException(409, str(e)) from e


@app.get("/api/drafts/{draft_id}/word")
def draft_as_word(draft_id: int, user: User = Depends(current_user), s: Session = Depends(get_session)):
    """The draft as a Word file, laid out on the department's paper size and font for that document.
    The text is the draft as it stands, including the officer's edits."""
    from ufir import wordfile

    require(user, "edit_drafts")
    d = s.get(Draft, draft_id)
    if d is None:
        raise HTTPException(404, "Draft not found")
    case = get_case_or_404(s, user, d.case_id)
    info = casefile.draft_json(d)
    label = casefile.DRAFT_LABELS.get(info["kind"], info["kind"]) + (f" A{info['accused_no']}" if info.get("accused_no") else "")
    audit.record(s, actor=user.username, action="download_word", entity="draft", entity_id=d.id,
                 payload={"case_id": case.id, "kind": d.kind})
    name = wordfile.filename(label, case.crime_key)
    return Response(wordfile.to_docx(d.edited_text or d.text, info["kind"]),
                    media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


class ReadFirIn(BaseModel):
    text: str


@app.post("/api/documents/read-fir")
def read_fir(body: ReadFirIn, user: User = Depends(current_user)):
    """Read an FIR pasted by the officer and report what was found and what is blank. Nothing is saved."""
    require(user, "edit_drafts")
    if len(body.text) > 60_000:
        raise HTTPException(400, "Text too long")
    out = _reading(body.text)
    out["guidance"] = _rules_guidance(guidance.for_reading, out, body.text)
    return out


def _rules_guidance(fn, *args) -> dict | None:
    """The panel of questions and next steps, by fixed rules. It rides along with the screen's own answer,
    so it must never be the reason that answer fails: anything that goes wrong here leaves it out."""
    try:
        return fn(*args)
    except Exception:  # noqa: BLE001 - the panel is an extra; the reading or brief it sits beside is not
        return None


def _ai_read(data: bytes, filename: str) -> dict:
    """A handwritten or Telugu page read by the AI model, with its refusals as plain HTTP answers."""
    from ufir import handwriting, scan

    if len(data) > scan.MAX_BYTES:
        raise HTTPException(400, "The file is larger than 15 MB.")
    try:
        return handwriting.read(data, filename)
    except LLMUnavailable as e:
        raise HTTPException(503, f"{e} Handwriting and Telugu need the AI model. The offline reader can still try, "
                                 "but it reads handwriting poorly and Telugu not at all.") from e
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


def _keep_ai(sid: str, res: dict) -> None:
    """Note on the kept paper that the AI model read it, and what it read as written on the paper."""
    import json as _json

    from ufir import scan

    if not res.get("ai"):
        return
    meta = scan.scans_dir() / f"{sid}.json"
    m = _json.loads(meta.read_text(encoding="utf-8"))
    m.update({"text": res["text"], "how": res["how"], "model": res["ai"]["model"], "original_text": res["ai"]["original_text"]})
    meta.write_text(_json.dumps(m, ensure_ascii=False), encoding="utf-8")


@app.post("/api/documents/read-scan")
def read_scan(file: UploadFile, ai: bool = False, user: User = Depends(current_user), s: Session = Depends(get_session)):
    """A scanned or photographed paper, or a PDF. Read on this computer (no AI model, nothing sent out), or,
    with ai=true for handwriting and Telugu, by the AI model. The file is kept exactly as received; nothing
    enters the records until a case is saved from it."""
    from ufir import scan

    require(user, "edit_drafts")
    data = file.file.read(scan.MAX_BYTES + 1)
    if ai:
        res = _ai_read(data, file.filename or "scan")
    else:
        try:
            res = scan.read(data, file.filename or "scan")
        except scan.ScanError as e:
            raise HTTPException(400, str(e)) from e
    sid = scan.keep(data, file.filename or "scan", res["text"], user.username)
    _keep_ai(sid, res)
    audit.record(s, actor=user.username, action="read_scan", entity="scan", entity_id=None,
                 payload={"scan_id": sid, "filename": file.filename, "how": res["how"], "confidence": res["confidence"],
                          **({"model": res["ai"]["model"], "figures_not_on_paper": res["ai"]["figures_not_on_paper"]}
                             if res.get("ai") else {})})
    reading = _reading(res["text"])
    return {**res, "scan_id": sid, "filename": file.filename, "reading": reading,
            "guidance": _rules_guidance(guidance.for_reading, reading, res["text"])}


class PrefillIn(BaseModel):
    text: str
    scan_id: str | None = None


@app.post("/api/documents/prefill")
def prefill_from_text(body: PrefillIn, user: User = Depends(current_user), s: Session = Depends(get_session)):
    """The "Register a case" form filled from a read paper (as corrected by the officer), with what to check."""
    from ufir import scan

    if len(body.text) > 60_000:
        raise HTTPException(400, "Text too long")
    out = _guard(scan.prefill, s, user, body.text)
    if body.scan_id:
        if scan.info(body.scan_id) is None:
            raise HTTPException(404, "Scanned paper not found; upload it again")
        out["form"]["scan_id"] = body.scan_id
    return out


# --- Case papers: all the papers of one case read together into a brief ------------------------------------

def _scan_allowed(s: Session, user: User, scan_id: str) -> bool:
    """A kept paper is for the officer who uploaded it, or anyone who can see a case it is attached to."""
    from ufir import scan

    meta = scan.info(scan_id)
    if meta is None:
        return False
    attached = s.scalar(select(Document.id).join(Case, Case.id == Document.case_id)
                        .where(Document.sha256 == scan_id, Document.doc_type == "scan", case_scope(user)))
    return user.username in scan.uploaders(meta) or attached is not None


@app.post("/api/papers/read")
def read_paper(file: UploadFile, ai: bool = False, user: User = Depends(current_user), s: Session = Depends(get_session)):
    """One paper of a case (scan, photo, PDF, Word, Excel or text), read on this computer and kept as received.
    With ai=true a scan or photo is read by the AI model instead (handwriting, Telugu)."""
    from ufir import papers, scan

    require(user, "edit_drafts")
    data = file.file.read(scan.MAX_BYTES + 1)
    name = file.filename or "paper"
    if ai and Path(name).suffix.lower() not in papers.TEXT_TYPES:
        got = _ai_read(data, name)
        kind = papers.classify(got["text"], name)
        res = {**got, "kind": kind, "kind_label": papers.KINDS[kind]}
    else:
        try:
            res = papers.read(data, name)
        except papers.PaperError as e:
            raise HTTPException(400, str(e)) from e
    sid = papers.keep(data, name, res, user.username)
    _keep_ai(sid, res)
    audit.record(s, actor=user.username, action="read_paper", entity="scan", entity_id=None,
                 payload={"scan_id": sid, "filename": file.filename, "kind": res["kind"], "how": res["how"],
                          **({"model": res["ai"]["model"]} if res.get("ai") else {})})
    return {"scan_id": sid, "filename": file.filename, "ai": res.get("ai"), **{k: res[k] for k in (
        "kind", "kind_label", "how", "pages", "confidence", "unsure_lines", "telugu_characters", "layout")}}


class PapersIn(BaseModel):
    scan_ids: list[str]
    ai: bool = False
    partial: bool = False  # the brief so far, while the papers are still being read


def _papers(s: Session, user: User, scan_ids: list[str]) -> list[dict]:
    from ufir import papers

    if not 1 <= len(scan_ids) <= papers.MAX_FILES:
        raise HTTPException(400, f"Send between 1 and {papers.MAX_FILES} papers")
    if not all(_scan_allowed(s, user, sid) for sid in scan_ids):
        raise HTTPException(404, "A paper was not found; upload it again")
    return papers.docs_from_scans(list(dict.fromkeys(scan_ids)))


@app.post("/api/papers/brief")
def papers_brief(body: PapersIn, user: User = Depends(current_user), s: Session = Depends(get_session)):
    """The papers of one case read together: facts, people, timeline, what disagrees and what is missing.
    By fixed rules; with ai=true the AI model also writes the brief (refused while the model is off)."""
    from ufir import papers

    require(user, "edit_drafts")
    docs = _papers(s, user, body.scan_ids)
    out = papers.analyse(docs)
    out["guidance"] = _rules_guidance(guidance.for_brief, out)
    if body.ai:
        try:
            out["ai"] = papers.ai_brief(docs)
        except LLMUnavailable as e:
            raise HTTPException(409, str(e)) from e
    # The brief so far, shown while the rest are read, is not recorded: each paper's reading already is,
    # and the full brief is recorded when the last paper is in.
    if not body.partial or body.ai:
        audit.record(s, actor=user.username, action="papers_brief", entity="scan", entity_id=None,
                     model=out["ai"]["model"] if out.get("ai") else "rules",
                     payload={"scan_ids": body.scan_ids, "checks": len(out["checks"])})
    return out


@app.post("/api/papers/prefill")
def papers_prefill(body: PapersIn, user: User = Depends(current_user), s: Session = Depends(get_session)):
    """The "Register a case" form filled from the FIR among the papers; every paper is attached on save."""
    from ufir import scan

    docs = _papers(s, user, body.scan_ids)
    fir = next((d for d in docs if d.get("kind") == "fir"), None)
    if fir is None:
        raise HTTPException(400, "There is no FIR among these papers to fill the form from")
    out = _guard(scan.prefill, s, user, fir["text"])
    out["form"]["scan_id"] = fir["scan_id"]
    out["form"]["scan_ids"] = [d["scan_id"] for d in docs]
    out["filled"].append(f"all {len(docs)} papers will be kept with the case")
    return out


@app.get("/api/cases/{case_id}/papers-brief")
def case_papers_brief(case_id: int, user: User = Depends(current_user), s: Session = Depends(get_session)):
    """The brief from the papers kept with a case."""
    from ufir import papers, scan

    case = get_case_or_404(s, user, case_id)
    rows = list(s.scalars(select(Document).where(Document.case_id == case.id, Document.doc_type == "scan")
                          .order_by(Document.id)))
    if not rows:
        raise HTTPException(404, "No papers are kept with this case")
    docs = []
    for d in rows:
        meta = scan.info(d.sha256) or {}
        docs.append({"name": meta.get("filename", f"paper {d.id}"), "text": d.text, "how": meta.get("how", "ocr"),
                     "confidence": meta.get("confidence"), "kind": meta.get("kind"), "scan_id": d.sha256})
    out = papers.analyse(docs)
    out["guidance"] = _rules_guidance(guidance.for_brief, out)
    out["case_id"], out["crime_key"] = case.id, case.crime_key
    out["papers"] = [{**p, "scan_id": docs[i]["scan_id"]} for i, p in enumerate(out["papers"])]
    return out


def _kept_scan(s: Session, user: User, scan_id: str) -> dict:
    from ufir import scan

    meta = scan.info(scan_id)
    if meta is None or not meta["path"].exists() or not _scan_allowed(s, user, scan_id):
        raise HTTPException(404, "Scanned paper not found")
    return meta


@app.get("/api/scans/{scan_id}")
def scan_file(scan_id: str, user: User = Depends(current_user), s: Session = Depends(get_session)):
    """The original scanned file, for the officer who uploaded it or anyone who can see the case it is attached to."""
    meta = _kept_scan(s, user, scan_id)
    return FileResponse(meta["path"], filename=meta["filename"])


@app.get("/api/scans/{scan_id}/page/{page}")
def scan_page(scan_id: str, page: int, user: User = Depends(current_user), s: Session = Depends(get_session)):
    """One page of a kept PDF as a picture (pages counted from 1), for the screen to show."""
    from fastapi.responses import Response

    from ufir import scan

    meta = _kept_scan(s, user, scan_id)
    if meta.get("ext") != ".pdf":
        raise HTTPException(400, "Only a PDF has pages to show; open the file itself")
    try:
        png = scan.page_png(meta["path"], page - 1)
    except scan.ScanError as e:
        raise HTTPException(404, str(e)) from e
    return Response(png, media_type="image/png")


def _reading(text: str) -> dict:
    from ufir.extract import rules
    from ufir.extract.pipeline import load_catalogue
    from ufir.nlp.parsers import base_section

    ex = rules.extract(text)
    cat = load_catalogue()
    return {
        "official_format": ex.form is not None,
        "form": ex.form,
        "crime_no": f"{ex.crime_no[0]}/{ex.crime_no[1]}" if ex.crime_no else None,
        "date": ex.doc_date,
        "place": ex.place,
        "accused": [{"accused_no": p.accused_no, "name": p.name, "alias": p.alias, "father": p.father, "age": p.age,
                     "village": p.village, "span": p.span} for p in ex.persons],
        "seizures": [{"item": casefile.ITEM_LABEL.get(x.item, x.item), "quantity": x.quantity, "unit": x.unit,
                      "raw": x.raw, "span": x.span} for x in ex.seizures],
        "vehicles": [{"registration": v.reg_norm, "raw": v.raw, "span": v.span} for v in ex.vehicles],
        "sections": [{"act": casefile.ACT_SHORT.get(x.act_id, x.act_id), "section": x.section, "span": x.span,
                      "in_catalogue": (x.act_id, base_section(x.section)) in cat} for x in ex.sections
                     # The heading's procedure citation ("Under Section 173 BNSS") is not a charge.
                     if x.act_id not in ("BNSS2023", "CRPC1973")],
    }


class DraftEditIn(BaseModel):
    text: str


@app.put("/api/drafts/{draft_id}")
def edit_draft(draft_id: int, body: DraftEditIn, user: User = Depends(current_user), s: Session = Depends(get_session)):
    require(user, "edit_drafts")
    d = s.get(Draft, draft_id)
    if not d:
        raise HTTPException(404)
    get_case_or_404(s, user, d.case_id)
    if register.fir_locked(s, d):
        raise HTTPException(409, "This FIR has been finalised and can no longer be changed")
    return casefile.draft_json(casefile.save_draft_edit(s, d, body.text, user))


# --- Registering a case, its documents, and what follows -------------------------------------------------


def _guard(fn, *args):
    """Run a register action, turning its refusals into plain HTTP answers."""
    try:
        return fn(*args)
    except PermissionError as e:
        raise HTTPException(403, str(e)) from e
    except register.RegisterError as e:
        raise HTTPException(400, str(e)) from e


@app.get("/api/register/options")
def register_options(user: User = Depends(current_user), s: Session = Depends(get_session)):
    require(user, "register_case")
    return register.options(s, user)


@app.get("/api/register/suggest")
def register_suggest(nature: str, station_id: str | None = None, user: User = Depends(current_user),
                     s: Session = Depends(get_session)):
    """Sections that earlier similar cases were charged under, for a case not yet saved."""
    require(user, "register_case")
    sid = station_id or user.station_id
    return register.suggest_charges(s, dataset_of(user), nature, sid)


@app.get("/api/register/sample")
def register_sample(user: User = Depends(current_user), s: Session = Depends(get_session)):
    return _guard(register.sample_entry, s, user)


@app.post("/api/cases")
def create_case(body: register.CaseIn, user: User = Depends(current_user), s: Session = Depends(get_session)):
    c = _guard(register.create, s, user, body)
    return {"case_id": c.id, "crime_key": c.crime_key, "crime_no": f"{c.crime_no}/{c.year}"}


@app.get("/api/cases/{case_id}/entry")
def case_entry(case_id: int, user: User = Depends(current_user), s: Session = Depends(get_session)):
    c = get_case_or_404(s, user, case_id)
    form = register.entry_form(c)
    if form is None:
        raise HTTPException(404, "This case was not entered through u-FIR")
    return {"case_id": c.id, "crime_no": f"{c.crime_no}/{c.year}", "entry_status": c.entry_status, "form": form}


@app.put("/api/cases/{case_id}")
def update_case(case_id: int, body: register.CaseIn, user: User = Depends(current_user), s: Session = Depends(get_session)):
    c = _guard(register.update, s, user, get_case_or_404(s, user, case_id), body)
    return {"case_id": c.id, "crime_key": c.crime_key}


@app.delete("/api/cases/{case_id}")
def delete_case_draft(case_id: int, user: User = Depends(current_user), s: Session = Depends(get_session)):
    _guard(register.remove_draft, s, user, get_case_or_404(s, user, case_id))
    return {"deleted": case_id}


@app.post("/api/cases/{case_id}/finalise")
def finalise_case(case_id: int, user: User = Depends(current_user), s: Session = Depends(get_session)):
    d = _guard(register.finalise, s, user, get_case_or_404(s, user, case_id))
    return casefile.draft_json(d)


@app.post("/api/cases/{case_id}/pack")
def case_documents(case_id: int, user: User = Depends(current_user), s: Session = Depends(get_session)):
    """The FIR and every document that goes with it, in one go."""
    require(user, "edit_drafts")
    try:
        return register.generate_pack(s, get_case_or_404(s, user, case_id), user)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@app.get("/api/cases/{case_id}/events")
def case_events(case_id: int, user: User = Depends(current_user), s: Session = Depends(get_session)):
    return casefile.events_of(s, get_case_or_404(s, user, case_id))


@app.post("/api/cases/{case_id}/events")
def add_case_event(case_id: int, body: register.EventIn, user: User = Depends(current_user),
                   s: Session = Depends(get_session)):
    c = get_case_or_404(s, user, case_id)
    _guard(register.add_event, s, user, c, body)
    return casefile.events_of(s, c)


# --- Reports for review meetings, and villages -----------------------------------------------------------


def report_filters(station_id: str | None = None, district_id: str | None = None, nature: str | None = None,
                   act_id: str | None = None, section: str | None = None, charge: str | None = None,
                   date_from: date | None = None, date_to: date | None = None, detected_by: str | None = None,
                   village_id: str | None = None, mandal_id: str | None = None,
                   include_entered: bool = False) -> reports.Filters:
    return reports.Filters(station_id or None, district_id or None, nature or None, act_id or None, section or None,
                           charge or None, date_from, date_to, detected_by or None, village_id or None,
                           mandal_id or None, include_entered)


@app.get("/api/reports/options")
def report_options(user: User = Depends(current_user), s: Session = Depends(get_session)):
    require(user, "view_reports")
    return reports.options(s, user)


@app.get("/api/reports/summary")
def report_summary(group_by: str = "station", format: str = "json", f: reports.Filters = Depends(report_filters),
                   user: User = Depends(current_user), s: Session = Depends(get_session)):
    require(user, "view_reports")
    try:
        out = reports.summary(s, user, f, group_by)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    audit.record(s, actor=user.username, action="report", payload={"group_by": group_by, "format": format})
    if format != "csv":
        return out
    buf = io.StringIO()
    w = csv.writer(buf)
    cols = ["cases", "accused", "arrested", "to_be_arrested", "litres", "kgs", "vehicles"]
    w.writerow([out["group_label"], "Cases", "Accused", "Arrested", "To be arrested", "Litres", "Kg", "Vehicles"])
    for r in out["rows"]:
        w.writerow([r["label"], *[r[c] for c in cols]])
    w.writerow(["Total", *[out["totals"][c] for c in cols]])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="ufir_cases_by_{group_by}.csv"'})


@app.get("/api/reports/pending-arrests")
def report_pending_arrests(f: reports.Filters = Depends(report_filters), limit: int = Query(300, le=1000),
                           user: User = Depends(current_user), s: Session = Depends(get_session)):
    require(user, "view_reports")
    return reports.pending_arrests(s, user, f, limit)


@app.get("/api/reports/destruction")
def report_destruction(item: str | None = None, f: reports.Filters = Depends(report_filters),
                       user: User = Depends(current_user), s: Session = Depends(get_session)):
    """The department's proposal for confiscation and destruction, for one station's cases of a period."""
    require(user, "view_reports")
    out = reports.destruction(s, user, f, item or None)
    if out["text"]:
        audit.record(s, actor=user.username, action="destruction_proposal",
                     payload={"station": out["station"]["id"], "item": out["item"], "cases": len(out["rows"]),
                              "from": str(f.date_from), "to": str(f.date_to)})
    return out


@app.get("/api/reports/destruction/word")
def report_destruction_word(item: str | None = None, f: reports.Filters = Depends(report_filters),
                            user: User = Depends(current_user), s: Session = Depends(get_session)):
    from ufir import wordfile

    require(user, "view_reports")
    out = reports.destruction(s, user, f, item or None)
    if not out["text"]:
        raise HTTPException(400, out.get("note") or "Choose a station")
    audit.record(s, actor=user.username, action="download_word", entity="report",
                 payload={"report": "destruction_proposal", "station": out["station"]["id"], "cases": len(out["rows"])})
    name = wordfile.filename("Destruction proposal", out["station"]["id"])
    return Response(wordfile.to_docx(out["text"], "destruction"),
                    media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.put("/api/cases/{case_id}/sample-drawn")
def set_sample_drawn(case_id: int, body: register.SampleDrawnIn, user: User = Depends(current_user),
                     s: Session = Depends(get_session)):
    """Record (or clear) the sample drawn in a case, for the destruction statement."""
    return _guard(register.record_sample_drawn, s, user, get_case_or_404(s, user, case_id), body)


@app.get("/api/reports/followup")
def report_followup(user: User = Depends(current_user), s: Session = Depends(get_session)):
    require(user, "view_reports")
    return reports.followup(s, user)


@app.get("/api/reports/brief")
def report_brief(user: User = Depends(current_user), s: Session = Depends(get_session)):
    """A short brief for a review meeting, built from the same counts as the reports. No model is used."""
    from ufir import briefing

    require(user, "view_reports")
    out = briefing.build(s, user)
    audit.record(s, actor=user.username, action="review_brief", model="rules", payload={"points": len(out["lines"])})
    return out


@app.post("/api/reports/brief/ai")
def report_brief_ai(user: User = Depends(current_user), s: Session = Depends(get_session)):
    """The same points reworded by the AI model. Refused while the model is off or a paid call is not approved."""
    from ufir import briefing

    require(user, "view_reports")
    out = briefing.build(s, user)
    try:
        out["ai"] = briefing.ai_wording(out)
    except LLMUnavailable as e:
        raise HTTPException(409, str(e)) from e
    audit.record(s, actor=user.username, action="review_brief", model=out["ai"]["model"],
                 payload={"points": len(out["lines"]), "figures_not_in_counts": out["ai"]["figures_not_in_counts"]})
    return out


@app.get("/api/reports/seasons")
def report_seasons(rows: str = "nature", f: reports.Filters = Depends(report_filters),
                   user: User = Depends(current_user), s: Session = Depends(get_session)):
    """Cases by calendar month, year beside year, for kinds of crime, stations or mandals. Plain counting."""
    from ufir import seasons

    require(user, "view_reports")
    try:
        return seasons.calendar(s, user, f, rows)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@app.get("/api/villages")
def list_villages(q: str | None = None, mandal_id: str | None = None, sort: str = "forecast",
                  limit: int = Query(100, le=3000), user: User = Depends(current_user), s: Session = Depends(get_session)):
    return reports.villages(s, user, q, mandal_id, sort, limit)


@app.get("/api/villages/{village_id}")
def get_village(village_id: str, user: User = Depends(current_user), s: Session = Depends(get_session)):
    out = reports.village_profile(s, user, village_id)
    if not out:
        raise HTTPException(404, "Village not found in your data set")
    audit.record(s, actor=user.username, action="view_village", entity="village", entity_id=village_id)
    return out


# --- People and networks ------------------------------------------------------------------------------


@app.get("/api/persons/{person_id}")
def get_person(person_id: int, user: User = Depends(current_user), s: Session = Depends(get_session)):
    if person_id not in set(s.scalars(scoped_person_ids(s, user))):
        raise HTTPException(404, "Person not found in your jurisdiction")
    p = s.get(Person, person_id)
    mentions = list(s.scalars(select(PersonMention).where(PersonMention.person_id == person_id)))
    case_ids = {m.case_id for m in mentions}
    cases = list(s.scalars(select(Case).where(Case.id.in_(case_ids), case_scope(user)).order_by(Case.registered_on)))
    hidden = len(case_ids) - len(cases)
    co = Counter()
    for m in s.scalars(select(PersonMention).where(PersonMention.case_id.in_(case_ids),
                                                   PersonMention.person_id.is_not(None),
                                                   PersonMention.person_id != person_id,
                                                   PersonMention.role == "accused")):
        co[m.person_id] += 1
    co_people = {q.id: q for q in s.scalars(select(Person).where(Person.id.in_(list(co))))}
    v = s.get(Village, p.village_id) if p.village_id else None
    audit.record(s, actor=user.username, action="view_person", entity="person", entity_id=person_id)
    return {
        "person_id": p.id, "display_name": p.display_name, "father_name": p.father_name, "birth_year": p.birth_year,
        "village": {"id": v.id, "name": v.name_en, "name_te": v.name_te, "lat": v.lat, "lon": v.lon} if v else None,
        "phones": [mask_phone(x, user) for x in (p.phones or [])],
        "names_in_records": sorted({m.name_raw for m in mentions}),
        "mention_count": len(mentions), "case_count": p.case_count, "cases_outside_your_jurisdiction": hidden,
        "network_id": p.network_id, "centrality": p.centrality,
        "risk": casefile.person_risk(s, p.id) if can(user, "view_risk") else None,
        "cases": [{"case_id": c.id, "crime_key": c.crime_key, "date": c.registered_on,
                   "category": casefile.category_label(c.offence_category), "station_id": c.station_id,
                   "status": c.status} for c in cases],
        "associates": [{"person_id": q, "name": co_people[q].display_name, "shared_cases": n,
                        "cases": co_people[q].case_count} for q, n in co.most_common(10) if q in co_people],
    }


@app.get("/api/persons/{person_id}/graph")
def person_graph(person_id: int, depth: int = 2, user: User = Depends(current_user), s: Session = Depends(get_session)):
    allowed = set(s.scalars(scoped_person_ids(s, user)))
    if person_id not in allowed:
        raise HTTPException(404)
    g = graph.ego_graph(s, person_id, depth=depth)
    keep = {f"P{p}" for p in allowed}
    g["elements"] = [e for e in g["elements"] if ("source" not in e["data"] and e["data"]["id"] in keep) or
                     ("source" in e["data"] and e["data"]["source"] in keep and e["data"]["target"] in keep)]
    return g


@app.get("/api/persons/{person_id}/without")
def person_without(person_id: int, user: User = Depends(current_user), s: Session = Depends(get_session)):
    """The recorded links around one person, with that person taken out. Arithmetic on links, not a forecast."""
    from ufir import whatif

    allowed = set(s.scalars(scoped_person_ids(s, user)))
    if person_id not in allowed:
        raise HTTPException(404, "Person not found in your jurisdiction")
    return whatif.without(s, person_id, allowed)


@app.get("/api/networks")
def list_networks(user: User = Depends(current_user), s: Session = Depends(get_session)):
    ids = s.scalars(select(Person.network_id).where(Person.network_id.is_not(None),
                                                    Person.id.in_(scoped_person_ids(s, user))).distinct())
    out = [graph.network_summary(s, n) for n in ids]
    return sorted(out, key=lambda n: -n["cases"])


@app.get("/api/networks/{network_id}/graph")
def network_graph(network_id: int, user: User = Depends(current_user), s: Session = Depends(get_session)):
    members = list(s.scalars(select(Person.id).where(Person.network_id == network_id,
                                                     Person.id.in_(scoped_person_ids(s, user)))))
    if not members:
        raise HTTPException(404)
    g = graph.build_person_graph(s)
    sub = g.subgraph(members)
    people = {p.id: p for p in s.scalars(select(Person).where(Person.id.in_(members)))}
    els = [{"data": {"id": f"P{p}", "label": people[p].display_name, "type": "person", "cases": people[p].case_count,
                     "network": network_id, "centrality": people[p].centrality}} for p in members]
    for a, b, d in sub.edges(data=True):
        kinds = (["co_accused"] if d.get("co_accused") else []) + [k for k in ("shared_vehicle", "shared_phone") if d.get(k)]
        els.append({"data": {"id": f"E{a}-{b}", "source": f"P{a}", "target": f"P{b}", "weight": d["weight"], "kinds": kinds,
                             "co_accused": d.get("co_accused", 0)}})
    return {"elements": els, "summary": graph.network_summary(s, network_id),
            "explain": graph.explain_network(s, sub, people)}


# --- Search, hotspots, risk ------------------------------------------------------------------------------


@app.get("/api/search")
def do_search(q: str, user: User = Depends(current_user), s: Session = Depends(get_session)):
    return search(s, user, q)


@app.get("/api/search/examples")
def search_examples(user: User = Depends(current_user), s: Session = Depends(get_session)):
    """Searches from the officer's own jurisdiction that are sure to find something, each showing one thing
    the search can do. Offered when a search finds nothing, and before the first search."""
    from ufir.search import examples

    return examples(s, user)


@app.get("/api/hotspots")
def get_hotspots(months: int = 6, category: str | None = None, end: date | None = None,
                 user: User = Depends(current_user), s: Session = Depends(get_session)):
    end = end or today_of(s, user)
    return hotspots(s, user, end - timedelta(days=30 * months), end, category)


@app.get("/api/risk/{kind}")
def risk_list(kind: str, limit: int = 50, user: User = Depends(current_user), s: Session = Depends(get_session)):
    require(user, "view_risk")
    if kind == "persons":
        allowed = set(s.scalars(scoped_person_ids(s, user)))
        rows = s.scalars(select(RiskScore).where(RiskScore.entity_type == "person").order_by(RiskScore.score.desc()))
        out = []
        for r in rows:
            if int(r.entity_id) in allowed:
                p = s.get(Person, int(r.entity_id))
                out.append({"person_id": p.id, "name": p.display_name, "cases": p.case_count, "network_id": p.network_id,
                            "score": r.score, "band": r.band, "reasons": r.reasons})
                if len(out) >= limit:
                    break
        return out
    if kind == "outlets":
        outlets = {o.id: o for o in s.scalars(select(Outlet).where(station_scope(user, Outlet.station_id)))}
        rows = s.scalars(select(RiskScore).where(RiskScore.entity_type == "outlet", RiskScore.entity_id.in_(list(outlets)))
                         .order_by(RiskScore.score.desc()).limit(limit))
        out = []
        for r in rows:
            o = outlets[r.entity_id]
            last = s.scalar(select(DecoyCheck).where(DecoyCheck.outlet_id == o.id).order_by(DecoyCheck.check_date.desc()).limit(1))
            out.append({"outlet_id": o.id, "name": o.name, "kind": o.kind, "station_id": o.station_id, "lat": o.lat, "lon": o.lon,
                        "score": r.score, "band": r.band, "reasons": r.reasons,
                        "last_check": {"date": last.check_date, "result": last.result, "violation": last.violation_type} if last else None})
        return out
    if kind == "villages":
        vids = set(s.scalars(select(Case.village_id).where(case_scope(user)).distinct()))
        rows = s.scalars(select(RiskScore).where(RiskScore.entity_type == "village", RiskScore.entity_id.in_(vids))
                         .order_by(RiskScore.score.desc()).limit(limit))
        out = []
        for r in rows:
            v = s.get(Village, r.entity_id)
            out.append({"village_id": v.id, "name": v.name_en, "name_te": v.name_te, "lat": v.lat, "lon": v.lon,
                        "score": r.score, "band": r.band, "reasons": r.reasons})
        return out
    raise HTTPException(404)


# --- Review queue -----------------------------------------------------------------------------------


@app.get("/api/review")
def review_queue(kind: str = "match", limit: int = 30, user: User = Depends(current_user), s: Session = Depends(get_session)):
    require(user, "review_matches" if kind == "match" else "review_extraction")
    q = select(ReviewItem).where(ReviewItem.kind == kind, ReviewItem.status == "open")
    if user.role == "state_admin":
        q = q.where(station_scope(user, ReviewItem.station_id, ReviewItem.district_id))
    else:
        q = q.where(station_scope(user, ReviewItem.station_id, ReviewItem.district_id) if kind == "extraction"
                    else ReviewItem.district_id == user.district_id)
    items = list(s.scalars(q.order_by(ReviewItem.score.desc()).limit(limit)))
    out = []
    for it in items:
        e = {"id": it.id, "kind": it.kind, "reason": it.reason, "score": it.score, "payload": it.payload}
        if kind == "match":
            sides = []
            for mid in (it.ref_a, it.ref_b):
                m = s.get(PersonMention, mid)
                c = s.get(Case, m.case_id)
                p = s.get(Person, m.person_id) if m.person_id else None
                sides.append({"mention_id": m.id, "name": m.name_raw, "father": m.father_raw, "age": m.age,
                              "village": m.village_raw, "phone": mask_phone(m.phone_norm, user),
                              "case_id": c.id, "crime_key": c.crime_key, "date": c.registered_on,
                              "person_id": p.id if p else None, "person_cases": p.case_count if p else None})
            e["sides"] = sides
        else:
            d = s.get(Document, it.ref_a)
            e["document"] = {"id": d.id, "external_id": d.external_id, "case_id": d.case_id}
        out.append(e)
    return out


@app.post("/api/review/{item_id}")
def review_decide(item_id: int, body: DecisionIn, user: User = Depends(current_user), s: Session = Depends(get_session)):
    it = s.get(ReviewItem, item_id)
    if not it:
        raise HTTPException(404)
    require(user, "review_matches" if it.kind == "match" else "review_extraction")
    mapping = {"merge": "merged", "split": "split", "skip": "skipped", "accept": "accepted", "reject": "rejected"}
    if body.decision not in mapping:
        raise HTTPException(400, f"decision must be one of {sorted(mapping)}")
    it.status = mapping[body.decision]
    it.decided_by = user.username
    it.decided_at = datetime.utcnow()
    if it.kind == "match" and it.status == "merged":
        # Apply immediately: move the second person's mentions to the first; the next full
        # resolution run honours this decision as a must-link.
        a, b = s.get(PersonMention, it.ref_a), s.get(PersonMention, it.ref_b)
        if a.person_id and b.person_id and a.person_id != b.person_id:
            pa, pb = s.get(Person, a.person_id), s.get(Person, b.person_id)
            for m in s.scalars(select(PersonMention).where(PersonMention.person_id == pb.id)):
                m.person_id = pa.id
            pa.case_count = len(set(s.scalars(select(PersonMention.case_id).where(PersonMention.person_id == pa.id))))
            pa.aliases = sorted(set((pa.aliases or []) + (pb.aliases or [])))[:25]
            s.delete(pb)
    audit.record(s, actor=user.username, action=f"review_{it.status}", entity="review", entity_id=it.id,
                 payload={"kind": it.kind, "ref_a": it.ref_a, "ref_b": it.ref_b, "score": it.score})
    return {"id": it.id, "status": it.status}


# --- Assistant, audit, evaluation ------------------------------------------------------------------------


class ChatIn(BaseModel):
    messages: list[dict]


@app.post("/api/assistant")
def assistant(body: ChatIn, user: User = Depends(current_user), s: Session = Depends(get_session)):
    require(user, "chat")
    if not body.messages or body.messages[-1].get("role") != "user":
        raise HTTPException(400, "last message must be from the user")
    return ask(s, user, body.messages)


@app.get("/api/audit")
def audit_log(limit: int = 100, actor: str | None = None, user: User = Depends(current_user), s: Session = Depends(get_session)):
    require(user, "view_audit")
    q = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)
    if actor:
        q = q.where(AuditLog.actor == actor)
    return [{"id": a.id, "ts": a.ts, "actor": a.actor, "action": a.action, "entity": a.entity,
             "entity_id": a.entity_id, "model": a.model, "payload": a.payload, "hash": a.hash[:16]}
            for a in s.scalars(q)]


@app.get("/api/audit/verify")
def audit_verify(user: User = Depends(current_user), s: Session = Depends(get_session)):
    require(user, "view_audit")
    return audit.verify_chain(s)


@app.get("/api/eval")
def evaluation(user: User = Depends(current_user)):
    p = get_settings().eval_dir / "report.json"
    if not p.exists():
        raise HTTPException(404, "Run `ufir eval` first")
    return json.loads(p.read_text(encoding="utf-8"))


@app.get("/api/eval/dept")
def evaluation_dept(user: User = Depends(current_user)):
    """What was loaded from the department's test register, and how the checks on it came out."""
    out = {}
    for key, name in (("load", "dept_load.json"), ("forecast", "dept_forecast.json"), ("sections", "dept_sections.json"),
                      ("kinds", "dept_kinds.json")):
        p = get_settings().eval_dir / name
        out[key] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    if out["kinds"]:
        out["kinds"].pop("villages", None)  # per-village detail is on the village pages
    return out


@app.get("/api/meta")
def meta(user: User = Depends(current_user), s: Session = Depends(get_session)):
    ds = dataset_of(user)
    stations = s.scalars(select(Station).where(station_scope(user, Station.id)).order_by(Station.name))
    if ds == "sample":
        cats = ["illicit_distillation", "id_liquor_transport", "fermented_wash", "ndpl_transport", "belt_shop", "ganja"]
    else:
        cats = [c for c, _ in s.execute(select(Case.offence_category, func.count()).where(
            Case.dataset == ds, Case.offence_category.is_not(None)).group_by(Case.offence_category)
            .order_by(func.count().desc()))]
    return {"stations": [{"id": st.id, "name": st.name, "district_id": st.district_id} for st in stations],
            "districts": [{"id": d.id, "name": d.name_en, "name_te": d.name_te}
                          for d in s.scalars(select(District).where(District.dataset == ds).order_by(District.name_en))],
            "categories": [{"id": k, "label": casefile.category_label(k)} for k in cats],
            "dataset": datasets.describe(ds), "today": today_of(s, user),
            "draft_kinds": [{"id": k, "label": casefile.DRAFT_LABELS.get(k, k),
                             "per_accused": k in forms.FORM_KINDS and forms.FORM_KINDS[k][1],
                             "own_layout": k in forms.OWN_LAYOUT, "ai": k in casefile.AI_KINDS}
                            for k in casefile.DRAFT_KINDS]}


# --- Map background, kept on this computer ----------------------------------------------------------

@app.get("/api/tiles/{z}/{x}/{y}.png", include_in_schema=False)
def map_tile(z: int, x: int, y: int):
    """One square of the map background: from disk when kept, else fetched once and kept. It holds no case data,
    and an <img> cannot send the sign-in token, so it needs no sign-in."""
    from ufir import tiles

    got = tiles.get(z, x, y)
    if not got:
        raise HTTPException(404, "This part of the map is not kept on this computer and the internet is not reachable")
    return Response(got[0], media_type="image/png",
                    headers={"Cache-Control": "public, max-age=604800", "X-Tile-Source": got[1]})


# --- Serve the built frontend, if present ------------------------------------------------------------

DIST = REPO_ROOT / "frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = DIST / path
        f = f if path and f.is_file() else DIST / "index.html"
        # The page itself must always be checked for a newer build (its scripts have new names each build),
        # so a plain reload after an update shows the update.
        return FileResponse(f, headers={"Cache-Control": "no-cache"} if f.suffix == ".html" else None)
