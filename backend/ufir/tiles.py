"""Map background kept on this computer, so the maps still work when the internet does not.

The browser asks u-FIR for each map square. A square already in ``data/cache/tiles`` is served from
disk. Otherwise it is fetched once from OpenStreetMap, kept, and served; when it cannot be fetched
(no internet), a kept square from a wider zoom is enlarged in its place, so the map is never blank
where a wider view was kept. Only the square's position is sent out: no case data, no user.

Map data (c) OpenStreetMap contributors (ODbL); the credit stays on every map. ``python -m ufir.tiles``
keeps the squares for the areas the loaded data covers, at the zooms the screens open at
(``--count`` only counts them).
"""

from __future__ import annotations

import io
import math
import time
import urllib.request
from pathlib import Path

from ufir.config import get_settings

SOURCE = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
AGENT = "u-FIR-prototype/0.1 (case register demo; caches tiles locally)"
MAX_ZOOM = 19
PREFETCH_MAX_ZOOM = 12  # wider views only; closer views are kept as they are looked at

_offline_until = 0.0  # after a failed fetch, do not try again for a short while (keeps the map quick offline)


def folder() -> Path:
    return get_settings().cache_dir / "tiles"


def _path(z: int, x: int, y: int) -> Path:
    return folder() / str(z) / str(x) / f"{y}.png"


def _valid(z: int, x: int, y: int) -> bool:
    return 0 <= z <= MAX_ZOOM and 0 <= x < 2 ** z and 0 <= y < 2 ** z


def _fetch(z: int, x: int, y: int, timeout: float = 6.0) -> bytes | None:
    global _offline_until
    if time.monotonic() < _offline_until:
        return None
    try:
        req = urllib.request.Request(SOURCE.format(z=z, x=x, y=y), headers={"User-Agent": AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read()
        if not data.startswith(b"\x89PNG"):
            return None
    except Exception:
        _offline_until = time.monotonic() + 30
        return None
    p = _path(z, x, y)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return data


def _from_wider(z: int, x: int, y: int) -> bytes | None:
    """The same ground cut out of a kept square up to five zooms wider, enlarged to a full square."""
    from PIL import Image

    for up in range(1, 6):
        if z - up < 0:
            break
        p = _path(z - up, x >> up, y >> up)
        if not p.is_file():
            continue
        n = 2 ** up
        size = 256 / n
        left, top = (x % n) * size, (y % n) * size
        img = Image.open(p).convert("RGB").resize((256, 256), Image.BICUBIC, box=(left, top, left + size, top + size))
        out = io.BytesIO()
        img.save(out, "PNG")
        return out.getvalue()
    return None


def get(z: int, x: int, y: int) -> tuple[bytes, str] | None:
    """(png, where it came from: 'kept' | 'fetched' | 'enlarged'), or None when nothing can be shown."""
    if not _valid(z, x, y):
        return None
    p = _path(z, x, y)
    if p.is_file():
        return p.read_bytes(), "kept"
    data = _fetch(z, x, y)
    if data:
        return data, "fetched"
    data = _from_wider(z, x, y)
    return (data, "enlarged") if data else None


def _xy(lat: float, lon: float, z: int) -> tuple[int, int]:
    n = 2 ** z
    x = int((lon + 180) / 360 * n)
    y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
    return min(n - 1, max(0, x)), min(n - 1, max(0, y))


def squares(box: tuple[float, float, float, float], zooms: range) -> list[tuple[int, int, int]]:
    """Every square touching a (south, west, north, east) box at the given zooms."""
    s, w, n, e = box
    out = []
    for z in zooms:
        x0, y0 = _xy(n, w, z)
        x1, y1 = _xy(s, e, z)
        out += [(z, x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
    return out


def wanted() -> dict[str, set[tuple[int, int, int]]]:
    """The squares worth keeping ahead: the whole area of the loaded data widely, and, more closely,
    every square that holds a village (with the squares around it)."""
    from sqlalchemy import func, select

    from ufir.db import session_scope
    from ufir.db.models import District, Mandal, Village

    out: dict[str, set[tuple[int, int, int]]] = {}
    with session_scope() as s:
        whole = s.execute(select(func.min(Village.lat), func.min(Village.lon), func.max(Village.lat), func.max(Village.lon))
                          .where(Village.lat.is_not(None), Village.lat > 0)).one()
        if whole[0] is not None:
            out["all data, zoom 5-8"] = set(squares((whole[0] - 1, whole[1] - 1, whole[2] + 1, whole[3] + 1), range(5, 9)))
        rows = s.execute(select(District.dataset, Village.lat, Village.lon)
                         .join(Mandal, Mandal.district_id == District.id).join(Village, Village.mandal_id == Mandal.id)
                         .where(Village.lat.is_not(None), Village.lat > 0)).all()
        for ds, lat, lon in rows:
            top = PREFETCH_MAX_ZOOM if ds == "dept" else PREFETCH_MAX_ZOOM - 1
            group = out.setdefault(f"villages of the {'department' if ds == 'dept' else 'sample'} data, zoom 9-{top}", set())
            for z in range(9, top + 1):
                x, y = _xy(lat, lon, z)
                group.update((z, x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if _valid(z, x + dx, y + dy))
    return out


def keep_all(dry_run: bool = False, pause: float = 0.12) -> dict:
    """Fetch and keep every square of ``wanted()`` not already kept. One at a time, politely."""
    global _offline_until
    todo = sorted(set().union(*wanted().values())) if wanted() else []
    missing = [sq for sq in todo if not _path(*sq).is_file()]
    done = failed = 0
    if not dry_run:
        for sq in missing:
            if _fetch(*sq, timeout=15):
                done += 1
            else:
                failed += 1
                _offline_until = 0.0
                if failed >= 8 and done == 0:
                    break
            time.sleep(pause)
    return {"squares": len(todo), "already_kept": len(todo) - len(missing), "fetched": done, "failed": failed,
            "not_tried": len(missing) - done - failed if not dry_run else len(missing)}


def kept() -> dict:
    files = list(folder().rglob("*.png")) if folder().exists() else []
    return {"squares": len(files), "megabytes": round(sum(f.stat().st_size for f in files) / 1e6, 1)}


if __name__ == "__main__":
    import sys

    dry = "--count" in sys.argv
    for name, group in wanted().items():
        print(f"{name}: {len(group)} squares")
    print(keep_all(dry_run=dry))
    print("kept on disk:", kept())
