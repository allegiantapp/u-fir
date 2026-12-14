"""Roles, permissions and data scoping.

Every read of case data goes through `case_scope` / `station_scope`, both in the API and in the
chat assistant's tools, so the AI can never see records the officer is not allowed to see.
In the pilot the same rules move into Postgres row-level security and Keycloak roles.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy import ColumnElement, and_, select

from ufir.config import get_settings
from ufir.db.models import Case, District, Station, User

ROLES = {
    "constable": "Constable",
    "station_officer": "Station House Officer (Excise Inspector)",
    "district_officer": "District Prohibition & Excise Officer",
    "state_admin": "Commissioner's Office (State)",
}

PERMISSIONS: dict[str, set[str]] = {
    "constable": {"view_cases", "chat"},
    "station_officer": {"view_cases", "chat", "decide_suggestions", "edit_drafts", "register_case",
                        "review_extraction", "view_phones", "view_risk", "view_reports"},
    "district_officer": {"view_cases", "chat", "decide_suggestions", "edit_drafts", "register_case",
                         "review_extraction", "review_matches", "view_phones", "view_risk", "view_reports"},
    "state_admin": {"view_cases", "chat", "decide_suggestions", "edit_drafts",
                    "review_extraction", "review_matches", "view_phones", "view_risk", "view_audit",
                    "view_reports"},
}


def can(user: User, permission: str) -> bool:
    return permission in PERMISSIONS.get(user.role, set())


def dataset_of(user: User) -> str:
    return user.dataset or "sample"


def case_scope(user: User) -> ColumnElement[bool]:
    """SQL condition restricting `Case` rows to what this user may see: their own data set first
    (department test data and sample data are never mixed), then their jurisdiction."""
    in_dataset = Case.dataset == dataset_of(user)
    if user.role == "state_admin":
        return in_dataset
    if user.role == "district_officer":
        return and_(in_dataset, Case.district_id == user.district_id)
    return and_(in_dataset, Case.station_id == user.station_id)


def station_scope(user: User, station_col, district_col=None) -> ColumnElement[bool]:
    """Same rule for any table with a station (and optionally district) column."""
    if user.role == "state_admin":
        if district_col is not None:
            return district_col.in_(select(District.id).where(District.dataset == dataset_of(user)))
        return station_col.in_(select(Station.id).where(Station.dataset == dataset_of(user)))
    if user.role == "district_officer":
        if district_col is not None:
            return district_col == user.district_id
        return station_col.in_(select(Station.id).where(Station.district_id == user.district_id))
    return station_col == user.station_id


def mask_phone(phone: str | None, user: User) -> str | None:
    if not phone or can(user, "view_phones"):
        return phone
    return phone[:2] + "******" + phone[-2:]


def issue_token(user: User) -> str:
    s = get_settings()
    payload = {
        "sub": user.username,
        "role": user.role,
        "exp": datetime.now(timezone.utc) + timedelta(hours=12),
    }
    return jwt.encode(payload, s.jwt_secret, algorithm="HS256")


def read_token(token: str) -> str | None:
    try:
        return jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"])["sub"]
    except jwt.PyJWTError:
        return None
