"""Disk cache for model responses, so an unchanged request is never paid for twice."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from ufir.config import get_settings


def cache_key(**parts: Any) -> str:
    blob = json.dumps(parts, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _path(key: str) -> Path:
    return get_settings().cache_dir / "llm" / key[:2] / f"{key}.json"


def get(key: str) -> Any | None:
    p = _path(key)
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))["value"]


def put(key: str, value: Any) -> None:
    p = _path(key)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"value": value}, ensure_ascii=False), encoding="utf-8")
