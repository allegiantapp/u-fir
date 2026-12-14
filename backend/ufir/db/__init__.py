"""Database engine and session helpers."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from ufir.config import get_settings
from ufir.db.models import Base

_engine: Engine | None = None
_SessionLocal: sessionmaker | None = None


def get_engine() -> Engine:
    global _engine, _SessionLocal
    if _engine is None:
        s = get_settings()
        s.db_path.parent.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(
            f"sqlite:///{s.db_path.as_posix()}",
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(_engine, "connect")
        def _pragmas(dbapi_conn, _):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

        _SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False)
    return _engine


# Columns added after the first build. An existing SQLite file gets them in place, so the data
# already loaded (and the audit trail) is kept.
ADDED_COLUMNS: dict[str, list[tuple[str, str]]] = {
    "districts": [("dataset", "VARCHAR(12) NOT NULL DEFAULT 'sample'")],
    "stations": [("dataset", "VARCHAR(12) NOT NULL DEFAULT 'sample'")],
    "users": [("dataset", "VARCHAR(12) NOT NULL DEFAULT 'sample'")],
    "cases": [("dataset", "VARCHAR(12) NOT NULL DEFAULT 'sample'"), ("origin", "VARCHAR(12) NOT NULL DEFAULT 'register'"),
              ("entry_status", "VARCHAR(12)"), ("sections_text", "VARCHAR(600)"), ("charge_text", "VARCHAR(240)"),
              ("detected_by", "VARCHAR(120)"), ("vehicles_count", "INTEGER NOT NULL DEFAULT 0"), ("extra", "JSON"),
              ("created_by", "VARCHAR(40)"), ("finalised_by", "VARCHAR(40)"), ("finalised_at", "DATETIME")],
    "person_mentions": [("status", "VARCHAR(20)"), ("extra", "JSON")],
}


def ensure_columns(engine: Engine) -> None:
    with engine.begin() as conn:
        for table, cols in ADDED_COLUMNS.items():
            have = {r[1] for r in conn.execute(text(f"PRAGMA table_info({table})"))}
            for name, ddl in cols:
                if have and name not in have:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_cases_dataset ON cases (dataset)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_cases_charge_text ON cases (charge_text)"))


def init_db(drop: bool = False) -> None:
    engine = get_engine()
    if drop:
        with engine.begin() as conn:
            conn.execute(text("DROP TABLE IF EXISTS documents_fts"))
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    ensure_columns(engine)
    with engine.begin() as conn:
        # Full-text index over original documents and case briefs (keyword search).
        conn.execute(
            text(
                "CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5("
                "kind UNINDEXED, ref_id UNINDEXED, case_id UNINDEXED, body, tokenize='unicode61')"
            )
        )


@contextmanager
def session_scope() -> Iterator[Session]:
    get_engine()
    assert _SessionLocal is not None
    session = _SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_session() -> Iterator[Session]:
    """FastAPI dependency."""
    with session_scope() as s:
        yield s
