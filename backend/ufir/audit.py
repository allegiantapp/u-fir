"""Tamper-evident audit trail: every AI output and every officer decision is recorded.

Each row stores the hash of the previous row, so editing or deleting any entry breaks the
chain from that point on, and `verify_chain` reports where.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ufir.db.models import AuditLog

GENESIS = "0" * 64


def _digest(prev_hash: str, ts: datetime, actor: str, action: str, entity: str | None,
            entity_id: str | None, model: str | None, payload: Any) -> str:
    body = json.dumps(
        {
            "prev": prev_hash,
            "ts": ts.isoformat(),
            "actor": actor,
            "action": action,
            "entity": entity,
            "entity_id": entity_id,
            "model": model,
            "payload": payload,
        },
        sort_keys=True,
        ensure_ascii=False,
        default=str,
    )
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def record(
    session: Session,
    *,
    actor: str,
    action: str,
    entity: str | None = None,
    entity_id: str | int | None = None,
    model: str | None = None,
    payload: Any = None,
) -> AuditLog:
    last = session.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(1)).first()
    prev_hash = last.hash if last else GENESIS
    ts = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    eid = None if entity_id is None else str(entity_id)
    payload = json.loads(json.dumps(payload, ensure_ascii=False, default=str)) if payload is not None else None
    row = AuditLog(
        ts=ts, actor=actor, action=action, entity=entity, entity_id=eid, model=model,
        payload=payload, prev_hash=prev_hash,
        hash=_digest(prev_hash, ts, actor, action, entity, eid, model, payload),
    )
    session.add(row)
    session.flush()
    return row


def verify_chain(session: Session) -> dict[str, Any]:
    prev = GENESIS
    count = 0
    for row in session.scalars(select(AuditLog).order_by(AuditLog.id)):
        expected = _digest(prev, row.ts, row.actor, row.action, row.entity, row.entity_id,
                           row.model, row.payload)
        if row.prev_hash != prev or row.hash != expected:
            return {"ok": False, "entries_checked": count, "broken_at_id": row.id}
        prev = row.hash
        count += 1
    return {"ok": True, "entries_checked": count, "broken_at_id": None}
