"""Officers' feedback on a case, kept with the case.

Each save adds an entry with who wrote it and when; nothing earlier is changed or removed, so the
feedback reads as a record, as the audit trail does. Any officer who can open the case may add to it.
Each entry is also written to the audit trail.
"""

from __future__ import annotations

from datetime import datetime

MAX_FEEDBACK_CHARS = 2000


class FeedbackError(ValueError):
    """Feedback that cannot be saved, in words fit to show the officer."""


def feedback_of(case) -> list[dict]:
    return list((case.extra or {}).get("feedback") or [])


def add_feedback(session, case, user, text: str) -> list[dict]:
    from ufir import audit

    text = (text or "").strip()
    if not text:
        raise FeedbackError("Write the feedback before saving")
    if len(text) > MAX_FEEDBACK_CHARS:
        raise FeedbackError(f"Feedback is limited to {MAX_FEEDBACK_CHARS} characters")
    entries = feedback_of(case)
    entry = {"id": (max((e["id"] for e in entries), default=0) + 1), "by": user.username,
             "by_name": getattr(user, "full_name", None) or user.username,
             "at": datetime.now().isoformat(timespec="seconds"), "text": text}
    extra = dict(case.extra or {})  # a new dict, so the JSON column is seen to change
    extra["feedback"] = entries + [entry]
    case.extra = extra
    audit.record(session, actor=user.username, action="case_feedback", entity="case", entity_id=case.id,
                 payload={"entry": entry["id"], "text": text[:500]})
    return extra["feedback"]
