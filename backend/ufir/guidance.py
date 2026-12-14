"""What to ask and what to do next, with the reason for each.

Three screens show the same panel: a case just registered, an FIR just read, and a folder of case papers
just scanned. Each gives the officer the same three things:

  1. a short account of the case, in plain words;
  2. the questions worth putting - to the accused, the complainant, the witnesses, and to the record
     itself where a paper is blank or missing;
  3. what to do next.

Every question and every action carries its *reason*, taken from the record. An officer is never told
"ask about the supplier" on its own: the panel says that the accused appears in four earlier cases in
the register, and that is why the question is worth putting. The officer can then judge the suggestion
instead of obeying it, and can see at once when the reason does not hold.

The rules below need no model and no network: they read what was entered or extracted, and they always
produce something. A language model, when one is switched on, may rewrite the same items in better
English and add a few of its own - but it is given only the facts gathered here, it must give a reason
for anything it adds, and if it fails for any cause the rules' own answer stands. Nothing here decides
guilt, and nothing here is an order: the heading the officer sees says "worth considering".
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

# How much of an accused's history makes "repeat offender" worth saying out loud. One earlier case is
# the register's own count including this one, so the test is on two or more.
REPEAT_FROM = 2

# Bulk enough that it had to be carried rather than walked away with. Below this, "how did you move it"
# is not a question worth the officer's time.
BULK_LITRES = 25.0
BULK_KG = 5.0


@dataclass
class Item:
    """One suggestion. `text` is what to ask or do; `why` is the reason, in the record's own terms."""

    text: str
    why: str
    tag: str = ""  # a short label for grouping in the panel ("supply", "arrest", "property", ...)

    def json(self) -> dict:
        return {"text": self.text, "why": self.why, "tag": self.tag}


@dataclass
class Facts:
    """What the three screens have in common, however it was gathered.

    Every field is optional: an FIR read from a photograph gives far less than a registered case, and
    the rules are written to stay quiet rather than guess when something is not there.
    """

    source: str = "the record"  # how to refer to where this came from, in a reason
    category: str | None = None
    category_label: str | None = None
    occurred_on: str | None = None
    registered_on: str | None = None
    place: str | None = None
    station: str | None = None
    sections: list[str] = field(default_factory=list)
    accused: list[dict] = field(default_factory=list)
    seizures: list[dict] = field(default_factory=list)
    vehicles: list[dict] = field(default_factory=list)
    witnesses: list[dict] = field(default_factory=list)
    blanks: list[dict] = field(default_factory=list)  # {"name", "item", "required"}
    disagreements: list[str] = field(default_factory=list)
    missing_papers: list[dict] = field(default_factory=list)  # {"paper", "why"}
    have_papers: list[str] = field(default_factory=list)
    delay_days: int | None = None
    is_draft: bool = False
    lab_pending: bool = False
    sample_drawn: bool = False
    summary_text: str | None = None  # an account already written by the caller, if it has one


# --- Small helpers -----------------------------------------------------------------------------------


def _cap(text: str) -> str:
    """First letter up, the rest untouched (str.capitalize would lower "A1" and "ID liquor")."""
    return text[:1].upper() + text[1:] if text else text


def _goods(facts: Facts) -> str:
    """The seized property in words: "18 L of ID liquor and 2 kg of ganja"."""
    parts = [f"{s['quantity']:g} {s['unit']} of {s['item']}" if s.get("quantity") else str(s["item"])
             for s in facts.seizures]
    return " and ".join(parts[:3])


def _bulky(facts: Facts) -> bool:
    """Enough seized that it had to be carried by vehicle."""
    for s in facts.seizures:
        q, unit = s.get("quantity") or 0, (s.get("unit") or "").lower()
        if unit in ("l", "litres", "liters") and q >= BULK_LITRES:
            return True
        if unit in ("kg", "kgs") and q >= BULK_KG:
            return True
        if unit == "bottles" and q >= 24:
            return True
    return False


def _name(a: dict) -> str:
    """"A1 Sample Person", or just the name when the papers do not number the accused."""
    return f"{a['label']} {a['name']}".strip() if a.get("label") else (a.get("name") or "the accused")


def _is_liquor(facts: Facts) -> bool:
    return (facts.category or "") in ("illicit_distillation", "id_liquor_transport", "fermented_wash",
                                      "ndpl_transport", "belt_shop") or any(
        "liquor" in (s.get("item") or "").lower() or "wash" in (s.get("item") or "").lower()
        for s in facts.seizures)


# --- The rules ---------------------------------------------------------------------------------------
#
# Each rule is a small function that may add questions, actions, or neither. They are written so that a
# missing fact means silence, never a guess: an empty record produces a short panel, not a wrong one.


def _supply_chain(f: Facts, q: list[Item], a: list[Item]) -> None:
    """Where the goods came from. This is the question that turns one seizure into a case against a
    supplier, and it is the one most often left unasked."""
    goods = _goods(f)
    wash = [s for s in f.seizures if "wash" in (s.get("item") or "").lower()]
    if f.category == "illicit_distillation" or wash:
        found = (f"{_goods(f)} was seized" if wash else "the case is booked as illicit distillation")
        q.append(Item(
            "Ask where the wash was prepared, who supplied the jaggery, and who else worked at the still.",
            f"{_cap(found)}, and nothing in {f.source} records where the wash was made or who supplied "
            "the jaggery. Wash in that quantity means a still and a supplier, and the supplier is a "
            "separate offence.",
            "supply"))
    elif f.category in ("ndpl_transport", "belt_shop") or any("non-duty" in (s.get("item") or "").lower()
                                                              for s in f.seizures):
        q.append(Item(
            "Ask where the liquor was bought, from which shop or agent, and at what price.",
            f"Non-duty-paid liquor is bought from somewhere before it is carried. Nothing in {f.source} "
            "names a seller, so the chain stops at the person caught.",
            "supply"))
    elif goods:
        q.append(Item(
            f"Ask who supplied the {f.seizures[0]['item']} and where it was being taken.",
            f"{_cap(goods)} was seized, and nothing in {f.source} records a supplier or a destination.",
            "supply"))


def _transport(f: Facts, q: list[Item], a: list[Item]) -> None:
    """Bulk goods with no vehicle on record: either a vehicle was missed, or someone else carried it."""
    if not f.seizures:
        return
    if not f.vehicles and _bulky(f):
        q.append(Item(
            "Ask how the goods were brought to the spot, and in whose vehicle.",
            f"{_cap(_goods(f))} was seized but no vehicle is recorded in {f.source}. "
            "That quantity is not carried by hand, so either a vehicle was not seized or another person "
            "brought it.",
            "transport"))
    for v in f.vehicles:
        if not v.get("owner"):
            a.append(Item(
                f"Get the RC and registered owner of {v['registration']} from the RTO.",
                f"Vehicle {v['registration']} was seized and no owner is recorded. The confiscation "
                "proposal cannot be sent to the Deputy Commissioner without the registered owner.",
                "property"))
        q.append(Item(
            f"Ask whether {v['registration']} belongs to the accused or to someone else, and who was driving.",
            f"A vehicle was seized. If the owner is a third person, the owner must be heard before the "
            "vehicle is confiscated, and if a driver was separately engaged, that is a further accused.",
            "transport"))


def _history(f: Facts, q: list[Item], a: list[Item]) -> None:
    """An accused already known to the register. The count comes from the register itself, so the reason
    is checkable rather than an impression."""
    for acc in f.accused:
        n = acc.get("case_count") or 0
        if n >= REPEAT_FROM:
            q.append(Item(
                f"Put {_name(acc)}'s earlier cases to them, and ask who they have been working with.",
                f"{acc.get('name')} appears in {n} cases in the register, so this is not a first offence. "
                "Repeat booking at the same village usually means a standing arrangement rather than a "
                "one-off.",
                "history"))
            a.append(Item(
                f"Check the disposal of {_name(acc)}'s earlier cases before opposing bail.",
                f"{n} earlier cases are on record. If any ended in conviction or is still pending trial, "
                "that is the ground for opposing bail, and it has to be quoted from the record.",
                "history"))


def _arrest(f: Facts, q: list[Item], a: list[Item]) -> None:
    """Custody, and the clock that starts with it."""
    for acc in f.accused:
        st = (acc.get("status") or "").lower()
        if st in ("to_be_arrested", "to be arrested", "absconding"):
            a.append(Item(
                f"Trace and arrest {_name(acc)}.",
                f"According to {f.source}, {_name(acc)} escaped at the time of the raid and is still "
                "to be arrested. The charge sheet cannot be filed as complete while an accused is absconding.",
                "arrest"))
            q.append(Item(
                f"Ask the arrested accused and the mediators where {_name(acc)} is likely to be found.",
                f"{_name(acc)} is absconding, and the people present at the raid are the first source for "
                "where they live and work.",
                "arrest"))
        elif st in ("arrested",):
            when = acc.get("arrested_on")
            a.append(Item(
                f"Serve the grounds of arrest on {_name(acc)} and send the arrest intimation.",
                f"{_name(acc)} was arrested{' on ' + str(when) if when else ''}. The grounds of arrest must "
                "be given in writing and a relative informed; both are recorded in the audit trail here.",
                "arrest"))
            a.append(Item(
                f"Produce {_name(acc)} before the magistrate within 24 hours, with the remand report.",
                "An arrested person must be produced before the nearest magistrate within 24 hours of "
                "arrest, excluding journey time.",
                "arrest"))


def _sample_and_lab(f: Facts, q: list[Item], a: list[Item]) -> None:
    """Liquor and ganja cases stand or fall on the chemical examiner's opinion."""
    if not _is_liquor(f) and (f.category or "") != "ganja":
        return
    drawn = f.sample_drawn or any(s.get("sample_ml") for s in f.seizures)
    if not drawn and f.seizures:
        a.append(Item(
            "Draw a sample from each seized item before the mediators and seal it.",
            f"{_cap(_goods(f))} was seized and nothing in {f.source} records a sample being drawn. "
            "Without a sealed sample there is nothing for the chemical examiner to test, and the case "
            "rests on the officer's word alone.",
            "evidence"))
    elif f.lab_pending:
        a.append(Item(
            "Send the sealed sample to the chemical examiner and note the dispatch date.",
            f"A sample was drawn but no chemical examiner's report is on record. The report is what proves "
            "the contents, and the delay between seizure and dispatch is routinely asked about in court.",
            "evidence"))
    q.append(Item(
        "Ask the mediators to confirm the sealing of the sample in their presence.",
        "The sample's chain from the spot to the laboratory has to be unbroken on paper. The mediators' "
        "statements are what close the first link.",
        "evidence"))


def _witnesses(f: Facts, q: list[Item], a: list[Item]) -> None:
    """Independent mediators. A seizure with none is the weakness most often found at trial."""
    mediators = [w for w in f.witnesses if (w.get("role") or "") in ("mediator", "witness")]
    if f.seizures and not mediators:
        a.append(Item(
            "Name the two independent mediators who witnessed the seizure, and record their statements.",
            f"Property was seized but no mediator is named in {f.source}. A seizure made without independent "
            "witnesses is the first thing the defence attacks.",
            "witness"))
    for w in mediators:
        if not w.get("statement"):
            a.append(Item(
                f"Record the statement of mediator {w.get('label') or ''} {w.get('name')}".replace("  ", " ") + ".",
                f"{w.get('name')} is named in {f.source} as a witness to the seizure, but no statement "
                "from them is on record yet.",
                "witness"))


def _delay(f: Facts, q: list[Item], a: list[Item]) -> None:
    """A gap between the offence and the FIR has to be explained in the FIR itself."""
    if f.delay_days and f.delay_days >= 1:
        q.append(Item(
            "Ask the complainant the reason for the delay in reporting, and record it in the FIR.",
            f"The offence is on {f.occurred_on} but the FIR is registered on {f.registered_on} - "
            f"{f.delay_days} day{'s' if f.delay_days != 1 else ''} later. An unexplained delay is the "
            "first point taken against the prosecution.",
            "record"))


def _blanks(f: Facts, q: list[Item], a: list[Item]) -> None:
    """Items the official FIR form asks for and the paper left empty."""
    essential = [b for b in f.blanks if b.get("required")][:6]
    for b in essential:
        nm = b.get("name") or ""
        nm = nm[:1].lower() + nm[1:]
        q.append(Item(
            f"Get {nm} from the complainant or the station records.",
            f"Item {b.get('item')} of the official FIR format ({nm}) is blank in {f.source}, and it is one "
            "of the essential items.",
            "record"))


def _disagreements(f: Facts, q: list[Item], a: list[Item]) -> None:
    """Two papers that do not say the same thing. The reason here is the disagreement itself."""
    for d in f.disagreements[:6]:
        a.append(Item(
            "Settle this difference with the officers who wrote each paper, before the charge sheet.",
            d,
            "papers"))


def _missing_papers(f: Facts, q: list[Item], a: list[Item]) -> None:
    for m in f.missing_papers[:8]:
        paper = m.get("paper") or ""
        lowered = paper[0].lower() + paper[1:]
        text = (f"Record the {lowered}." if paper.lower().startswith("statement")
                else f"Add the {lowered} to the folder.")
        a.append(Item(
            text,
            "A charge sheet needs it" + (f" ({m['why']})" if m.get("why") else "")
            + ", and it is not among the papers read.",
            "papers"))


def _sections(f: Facts, q: list[Item], a: list[Item]) -> None:
    if not f.sections:
        a.append(Item(
            "Settle the sections of law before the FIR is finalised.",
            f"No section of law could be read from {f.source}. The FIR cannot go to the court without one.",
            "law"))


def _entry(f: Facts, q: list[Item], a: list[Item]) -> None:
    if f.is_draft:
        a.append(Item(
            "Check the entry and finalise the FIR.",
            "The entry is still a draft. Nothing is locked, and the crime number is not yet committed to "
            "the register, until the FIR is finalised.",
            "record"))


RULES = (_supply_chain, _transport, _history, _arrest, _sample_and_lab, _witnesses, _delay, _blanks,
         _disagreements, _missing_papers, _sections, _entry)


# --- The account of the case -------------------------------------------------------------------------


def summarise(f: Facts) -> str:
    """One short paragraph. When the caller already wrote an account (the papers brief does), that is
    kept: it was written from more than these facts."""
    if f.summary_text:
        return f.summary_text
    bits: list[str] = []
    who = " and ".join(_name(a) for a in f.accused[:3]) or "the accused"
    when = f" on {f.occurred_on}" if f.occurred_on else ""
    where = f" at {f.place}" if f.place else ""
    goods = _goods(f)
    bits.append(f"{'Case of ' + f.category_label if f.category_label else 'A case'}{when}{where}.")
    if goods:
        bits.append(f"{_cap(who)} {'was' if len(f.accused) < 2 else 'were'} found with {goods}"
                    f"{', on vehicle ' + f.vehicles[0]['registration'] if f.vehicles else ''}.")
    elif f.accused:
        bits.append(f"{_cap(who)} {'is' if len(f.accused) < 2 else 'are'} named as accused.")
    arrested = [a for a in f.accused if (a.get("status") or "").lower() == "arrested"]
    wanted = [a for a in f.accused if (a.get("status") or "").lower() in ("to_be_arrested", "to be arrested")]
    if arrested:
        bits.append(f"{' and '.join(_name(a) for a in arrested)} "
                    f"{'was' if len(arrested) == 1 else 'were'} arrested.")
    if wanted:
        bits.append(f"{' and '.join(_name(a) for a in wanted)} "
                    f"{'is' if len(wanted) == 1 else 'are'} still to be arrested.")
    if f.sections:
        bits.append(f"Booked under {', '.join(f.sections[:4])}.")
    repeat = [a for a in f.accused if (a.get("case_count") or 0) >= REPEAT_FROM]
    if repeat:
        bits.append(f"{' and '.join(a.get('name') or '' for a in repeat)} "
                    f"{'is' if len(repeat) == 1 else 'are'} already in the register in earlier cases.")
    return " ".join(bits)


# --- Putting it together -----------------------------------------------------------------------------


def _dedupe(items: list[Item]) -> list[Item]:
    """Two rules sometimes reach the same suggestion by different routes. Keep the first, which carries
    the more specific reason."""
    seen: set[str] = set()
    out = []
    for it in items:
        key = re.sub(r"[^a-z0-9 ]", "", it.text.lower())[:60]
        if key in seen:
            continue
        seen.add(key)
        out.append(it)
    return out


def advise(f: Facts) -> dict:
    """The panel, by fixed rules alone. Never raises: a thin record gives a thin panel."""
    questions: list[Item] = []
    actions: list[Item] = []
    for rule in RULES:
        try:
            rule(f, questions, actions)
        except Exception:  # noqa: BLE001 - one rule that trips must not take the panel down with it
            continue
    return {
        "summary": summarise(f),
        "questions": [i.json() for i in _dedupe(questions)],
        "actions": [i.json() for i in _dedupe(actions)],
        "answered_by": "Worked out by fixed rules (no AI) from the record",
        "model": None,
    }


# --- The same thing, in better English, when a model is on -------------------------------------------

AI_SYSTEM = """You help an officer of the Andhra Pradesh Prohibition & Excise Department decide what to do
next in one case. You are given the facts already gathered from the record, and a list of questions and
actions worked out by fixed rules.

Return JSON with three fields:
- "summary": 3 to 5 sentences in plain English - what happened, who is accused, what was seized, where
  the case stands now.
- "questions": the questions worth putting, to the accused, the complainant or the witnesses, and the
  gaps in the paperwork worth closing.
- "actions": what the officer should do next.

Each question and each action is an object with "text" (what to ask or do, one sentence, plain English)
and "why" (the reason, drawn from the facts given to you, one or two sentences).

Rules you must follow:
- Use ONLY the facts given. Never invent a name, a quantity, a date, a section or a prior case.
- Every item must have a reason that an officer can check against the record. If you cannot give such a
  reason, leave the item out.
- Keep the rules' items that are sound; rewrite them in better English. Add your own only where the
  facts support them.
- Do not decide guilt, and do not recommend arrest of a person not already named in the facts.
- Write for a Station House Officer. Short sentences. No legal padding."""


def ai_advise(f: Facts, base: dict) -> dict:
    """The rules' panel, rewritten and extended by the model. Raises LLMUnavailable when no model is on;
    every other failure is the caller's to catch."""
    import json

    from pydantic import BaseModel

    from ufir.llm import get_provider

    class _Item(BaseModel):
        text: str
        why: str

    class _Out(BaseModel):
        summary: str
        questions: list[_Item]
        actions: list[_Item]

    provider = get_provider()
    facts_json = json.dumps({
        "where_this_came_from": f.source,
        "offence": f.category_label,
        "occurred_on": f.occurred_on,
        "registered_on": f.registered_on,
        "days_late": f.delay_days,
        "place": f.place,
        "station": f.station,
        "sections": f.sections,
        "accused": f.accused,
        "seized": f.seizures,
        "vehicles": f.vehicles,
        "witnesses": f.witnesses,
        "blank_items_in_the_form": f.blanks,
        "papers_that_disagree": f.disagreements,
        "papers_missing": f.missing_papers,
        "papers_present": f.have_papers,
        "entry_is_still_a_draft": f.is_draft,
    }, default=str, ensure_ascii=False)[:20000]
    rules_json = json.dumps({"summary": base["summary"], "questions": base["questions"],
                             "actions": base["actions"]}, ensure_ascii=False)[:12000]
    res = provider.structured(
        tier="reasoning", system=AI_SYSTEM, effort="low", max_tokens=4000,
        prompt=f"Facts from the record:\n{facts_json}\n\nWhat the fixed rules suggest:\n{rules_json}",
        schema=_Out)
    if res is None:  # the model declined to answer; the rules' panel is what the screen keeps
        raise RuntimeError("the AI model gave no answer")
    return {
        "summary": res.summary.strip() or base["summary"],
        "questions": [{"text": i.text, "why": i.why, "tag": ""} for i in res.questions],
        "actions": [{"text": i.text, "why": i.why, "tag": ""} for i in res.actions],
        "answered_by": "Written by the AI model from the record, on top of the fixed rules",
        "model": provider.model_for("reasoning") or provider.name,
    }


def advise_both(f: Facts, ai: bool = False) -> dict:
    """The rules' panel, upgraded by the model when asked and when one is on. A model failure of any kind
    - the spending limit, the network, a timeout - leaves the rules' panel standing, with a note."""
    base = advise(f)
    if not ai:
        return base
    try:
        return ai_advise(f, base)
    except Exception as e:  # noqa: BLE001 - the rules' answer is what the screen falls back to
        return {**base, "note": f"The AI model could not add to this ({str(e)[:160]}), so the fixed rules "
                                "answered."}


# --- Gathering the facts from each of the three screens ----------------------------------------------


def from_case(detail: dict) -> Facts:
    """A case registered in u-FIR, from `casefile.case_detail`."""
    c = detail.get("case") or {}
    entry = c.get("entry") or {}
    accused = [{
        "label": f"A{a['accused_no']}" if a.get("accused_no") else None,
        "name": a.get("display_name"),
        "status": a.get("status"),
        "arrested_on": a.get("arrested_on"),
        "case_count": a.get("case_count"),
        "village": a.get("village"),
    } for a in detail.get("accused") or []]
    seizures = [{"item": s.get("item"), "quantity": s.get("quantity"), "unit": s.get("unit"),
                 "sample_ml": s.get("sample_ml")} for s in detail.get("seizures") or []]
    vehicles = [{"registration": v.get("registration"), "owner": v.get("owner")}
                for v in detail.get("vehicles") or []]
    witnesses = []
    for w in (entry.get("witnesses") or []) if isinstance(entry.get("witnesses"), list) else []:
        if isinstance(w, dict):
            witnesses.append({"name": w.get("name"), "role": "mediator", "label": w.get("label"),
                              "statement": False})
        elif isinstance(w, str) and w.strip():
            witnesses.append({"name": w.strip(), "role": "mediator", "label": None, "statement": False})
    delay = None
    occ, reg = entry.get("occurrence"), c.get("registered_on")
    if isinstance(occ, dict):  # the entry keeps {"date", "time", "info_time"}
        occ = " ".join(str(occ[k]) for k in ("date", "time") if occ.get(k)) or None
    if isinstance(reg, date):
        m = re.search(r"(\d{2})[-/](\d{2})[-/](\d{4})", str(occ or ""))
        if m:
            try:
                d0 = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
                delay = (reg - d0).days if (reg - d0).days >= 0 else None
            except ValueError:
                delay = None
    have = sorted({d.get("doc_type") for d in detail.get("documents") or [] if d.get("doc_type")})
    return Facts(
        source="the entry",
        category=c.get("category"),
        category_label=c.get("category_label"),
        occurred_on=str(occ) if occ else (f"{reg:%d-%m-%Y}" if isinstance(reg, date) else None),
        registered_on=f"{reg:%d-%m-%Y}" if isinstance(reg, date) else None,
        place=c.get("place_text") or ((c.get("village") or {}) or {}).get("name"),
        station=c.get("station"),
        sections=[f"{s['act']} s.{s['section']}" for s in detail.get("sections") or []],
        accused=accused,
        seizures=seizures,
        vehicles=vehicles,
        witnesses=witnesses,
        delay_days=delay,
        is_draft=c.get("entry_status") == "draft",
        sample_drawn=any(s.get("sample_ml") for s in seizures),
        lab_pending=not any("chemical" in (h or "") for h in have),
        have_papers=have,
    )


def from_reading(reading: dict, text: str = "") -> Facts:
    """One FIR read from a paper or pasted in, from the `_reading` the API already returns."""
    from ufir.synth.world import CATEGORIES

    cat = cat_label = None
    low = (text or "").lower()
    for key, meta in CATEGORIES.items():
        if any(k in low for k in meta["kw"]):
            cat, cat_label = key, meta["label"]
            break
    form = reading.get("form") or {}
    blanks = [{"name": b.get("name"), "item": b.get("item"), "required": b.get("required")}
              for b in (form.get("blank_items") or [])]
    accused = [{"label": f"A{a['accused_no']}" if a.get("accused_no") else None, "name": a.get("name"),
                "status": None, "case_count": None, "village": a.get("village")}
               for a in reading.get("accused") or []]
    return Facts(
        source="this FIR",
        category=cat,
        category_label=cat_label,
        occurred_on=reading.get("date"),
        place=reading.get("place"),
        sections=[f"{s['act']} s.{s['section']}" for s in reading.get("sections") or []],
        accused=accused,
        seizures=[{"item": s.get("item"), "quantity": s.get("quantity"), "unit": s.get("unit")}
                  for s in reading.get("seizures") or []],
        vehicles=[{"registration": v.get("registration"), "owner": None}
                  for v in reading.get("vehicles") or []],
        blanks=blanks,
        sample_drawn=bool(re.search(r"\bsample[s]?\b.{0,30}\b(drawn|taken|sealed)", low)),
        lab_pending=True,
    )


def from_brief(brief: dict) -> Facts:
    """A folder of case papers, from `papers.analyse`."""
    fact_of = {f["label"].lower(): f["value"] for f in brief.get("facts") or []}
    people = brief.get("people") or []
    accused = [{"label": p.get("label"), "name": p.get("name"), "status": p.get("status"),
                "case_count": None, "village": p.get("village")}
               for p in people if p.get("role") == "accused"]
    witnesses = [{"label": p.get("label"), "name": p.get("name"), "role": p.get("role"),
                  "statement": False} for p in people if p.get("role") in ("mediator", "witness")]
    # A mediator's missing statement is already listed among the missing papers, with its reason:
    # it is said there once rather than twice.
    for w in witnesses:
        w["statement"] = True
    sections = [fact_of["sections"]] if fact_of.get("sections") else []
    place = fact_of.get("place")
    when = fact_of.get("date and time of the offence")
    return Facts(
        source="the case papers",
        category=None,
        category_label=None,
        occurred_on=when,
        place=place,
        station=fact_of.get("station"),
        sections=sections,
        accused=accused,
        seizures=[{"item": s.get("item"), "quantity": s.get("quantity"), "unit": s.get("unit")}
                  for s in brief.get("seizures") or []],
        vehicles=[{"registration": v.get("registration"), "owner": None}
                  for v in brief.get("vehicles") or []],
        witnesses=witnesses,
        disagreements=[c["text"] for c in brief.get("checks") or [] if c.get("level") == "differs"],
        missing_papers=[{"paper": n.get("paper"), "why": n.get("why")}
                        for n in brief.get("needed_papers") or [] if not n.get("present")],
        have_papers=[p.get("kind_label") for p in brief.get("papers") or []],
        sample_drawn=bool(brief.get("lab")) or any("chemical" in (n.get("paper") or "").lower()
                                                   for n in brief.get("needed_papers") or []),
        lab_pending=not brief.get("lab"),
        summary_text=brief.get("summary"),
    )


def for_case(detail: dict, ai: bool = False) -> dict:
    return advise_both(from_case(detail), ai)


def for_reading(reading: dict, text: str = "", ai: bool = False) -> dict:
    return advise_both(from_reading(reading, text), ai)


def for_brief(brief: dict, ai: bool = False) -> dict:
    return advise_both(from_brief(brief), ai)


def facts_for(kind: str, payload: Any, text: str = "") -> Facts:
    """One way in, for the API: `kind` is case | reading | brief."""
    if kind == "case":
        return from_case(payload)
    if kind == "reading":
        return from_reading(payload, text)
    if kind == "brief":
        return from_brief(payload)
    raise ValueError(f"unknown kind {kind!r}")


# --- The panel as a to-do list ---------------------------------------------------------------------
#
# When the officer asks, the questions and next steps on a case become a checklist kept with the case.
# It is a snapshot: made once from what the panel showed at that moment, it does not change when the
# rules or the model would now say something else, so a tick never moves under the officer. Making it,
# each tick and removing it are recorded in the audit trail with who did it.

MAX_TODO_ITEMS = 40
MAX_TODO_TEXT = 600


class TodoError(ValueError):
    """A to-do request that cannot be done, in words fit to show the officer."""


def todo_of(case) -> dict | None:
    return (case.extra or {}).get("todo")


def _save_todo(case, todo: dict | None) -> None:
    extra = dict(case.extra or {})  # a new dict, so the JSON column is seen to change
    if todo is None:
        extra.pop("todo", None)
    else:
        extra["todo"] = todo
    case.extra = extra


def make_todo(session, case, username: str, items: list[dict], made_from: str) -> dict:
    from datetime import datetime

    from ufir import audit

    if todo_of(case):
        raise TodoError("This case already has a to-do list")
    clean = []
    for it in items[:MAX_TODO_ITEMS]:
        text = str(it.get("text") or "").strip()[:MAX_TODO_TEXT]
        if not text:
            continue
        clean.append({"id": len(clean) + 1, "kind": "question" if it.get("kind") == "question" else "action",
                      "text": text, "why": str(it.get("why") or "").strip()[:MAX_TODO_TEXT],
                      "done": False, "done_by": None, "done_at": None})
    if not clean:
        raise TodoError("There is nothing to put on the list")
    todo = {"made_by": username, "made_at": datetime.now().isoformat(timespec="seconds"),
            "made_from": str(made_from or "")[:200], "items": clean}
    _save_todo(case, todo)
    audit.record(session, actor=username, action="todo_create", entity="case", entity_id=case.id,
                 payload={"items": len(clean), "made_from": todo["made_from"]})
    return todo


def tick_todo(session, case, username: str, item_id: int, done: bool) -> dict:
    from datetime import datetime

    from ufir import audit

    todo = todo_of(case)
    if not todo:
        raise TodoError("This case has no to-do list")
    items = [dict(x) for x in todo["items"]]
    item = next((x for x in items if x["id"] == item_id), None)
    if item is None:
        raise TodoError("That item is not on the list")
    item.update(done=bool(done), done_by=username if done else None,
                done_at=datetime.now().isoformat(timespec="seconds") if done else None)
    todo = {**todo, "items": items}
    _save_todo(case, todo)
    audit.record(session, actor=username, action="todo_done" if done else "todo_undone", entity="case",
                 entity_id=case.id, payload={"item": item_id, "text": item["text"][:200]})
    return todo


def drop_todo(session, case, username: str) -> None:
    from ufir import audit

    todo = todo_of(case)
    if not todo:
        return
    _save_todo(case, None)
    audit.record(session, actor=username, action="todo_remove", entity="case", entity_id=case.id,
                 payload={"items": len(todo["items"]), "done": sum(1 for x in todo["items"] if x["done"])})


# --- Editing the list: the officer's own wording, new items and removals ------------------------------


def _clean_item(text: str, why: str) -> tuple[str, str]:
    text, why = (text or "").strip(), (why or "").strip()
    if not text:
        raise TodoError("Write what is to be asked or done")
    if len(text) > MAX_TODO_TEXT or len(why) > MAX_TODO_TEXT:
        raise TodoError(f"Each item is limited to {MAX_TODO_TEXT} characters")
    return text, why


def add_todo_item(session, case, username: str, kind: str, text: str, why: str = "") -> dict:
    from datetime import datetime

    from ufir import audit

    todo = todo_of(case)
    if not todo:
        raise TodoError("This case has no to-do list")
    if len(todo["items"]) >= MAX_TODO_ITEMS:
        raise TodoError(f"A list holds at most {MAX_TODO_ITEMS} items")
    text, why = _clean_item(text, why)
    item = {"id": max((x["id"] for x in todo["items"]), default=0) + 1,
            "kind": "question" if kind == "question" else "action", "text": text, "why": why,
            "done": False, "done_by": None, "done_at": None,
            "added_by": username, "added_at": datetime.now().isoformat(timespec="seconds")}
    todo = {**todo, "items": [*todo["items"], item]}
    _save_todo(case, todo)
    audit.record(session, actor=username, action="todo_add", entity="case", entity_id=case.id,
                 payload={"item": item["id"], "kind": item["kind"], "text": text[:200]})
    return todo


def edit_todo_item(session, case, username: str, item_id: int, text: str, why: str = "") -> dict:
    from datetime import datetime

    from ufir import audit

    todo = todo_of(case)
    if not todo:
        raise TodoError("This case has no to-do list")
    items = [dict(x) for x in todo["items"]]
    item = next((x for x in items if x["id"] == item_id), None)
    if item is None:
        raise TodoError("That item is not on the list")
    text, why = _clean_item(text, why)
    before = {"text": item["text"], "why": item.get("why", "")}
    if before == {"text": text, "why": why}:
        return todo
    item.update(text=text, why=why, edited_by=username, edited_at=datetime.now().isoformat(timespec="seconds"))
    todo = {**todo, "items": items}
    _save_todo(case, todo)
    # The wording before the change goes into the audit trail, so what was suggested can always be seen.
    audit.record(session, actor=username, action="todo_edit", entity="case", entity_id=case.id,
                 payload={"item": item_id, "before": {k: v[:300] for k, v in before.items()},
                          "after": {"text": text[:300], "why": why[:300]}})
    return todo


def remove_todo_item(session, case, username: str, item_id: int) -> dict:
    from ufir import audit

    todo = todo_of(case)
    if not todo:
        raise TodoError("This case has no to-do list")
    item = next((x for x in todo["items"] if x["id"] == item_id), None)
    if item is None:
        raise TodoError("That item is not on the list")
    todo = {**todo, "items": [x for x in todo["items"] if x["id"] != item_id]}
    _save_todo(case, todo)
    audit.record(session, actor=username, action="todo_remove_item", entity="case", entity_id=case.id,
                 payload={"item": item_id, "text": item["text"][:300], "was_done": item["done"]})
    return todo
