"""A scanned or photographed paper -> text, read on this computer.

The text reader (RapidOCR, with its models bundled in the package) runs offline and free. It reads
printed English well. Handwriting and Telugu script are read poorly or not at all; the department said
handwritten records are for a later stage, and an AI model that reads images can be added for both.

A PDF that already holds text (typed and saved as PDF) is read directly, without OCR.

The uploaded file is kept exactly as received under data/scans/, named by its SHA-256 fingerprint,
and attached to a case only when the officer saves a case from it. Nothing read from a scan enters the
records until the officer has checked it on the "Register a case" form.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from ufir.config import get_settings

MAX_BYTES = 15 * 1024 * 1024
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
LOW_CONFIDENCE = 0.80


class ScanError(ValueError):
    """The file cannot be read: wrong type, too large, or no text found."""


def scans_dir() -> Path:
    d = get_settings().data_dir / "scans"
    d.mkdir(parents=True, exist_ok=True)
    return d


@lru_cache(maxsize=1)
def _engine():
    from rapidocr import RapidOCR

    return RapidOCR()


def _lines(boxes, texts, scores) -> list[tuple[str, float]]:
    """Text boxes -> lines in reading order: boxes whose middles sit at the same height are one line,
    read left to right. A box is four corner points."""
    return [(ln["text"], ln["score"]) for ln in _group(boxes, texts, scores)]


def _group(boxes, texts, scores, width: float = 1.0, height: float = 1.0) -> list[dict]:
    """As `_lines`, keeping where each line sits on the page: box = [left, top, right, bottom] as fractions
    of the page's width and height, so the screen can mark the line on the picture."""
    items = []
    for box, t, sc in zip(boxes, texts, scores):
        ys = [p[1] for p in box]
        xs = [p[0] for p in box]
        items.append({"top": min(ys), "bottom": max(ys), "mid": (min(ys) + max(ys)) / 2, "left": min(xs),
                      "right": max(xs), "text": t, "score": float(sc)})
    items.sort(key=lambda i: (i["mid"], i["left"]))
    lines: list[list[dict]] = []
    for it in items:
        if lines:
            last = lines[-1]
            line_h = max(1.0, sum(x["bottom"] - x["top"] for x in last) / len(last))
            if abs(it["mid"] - sum(x["mid"] for x in last) / len(last)) < line_h * 0.5:
                last.append(it)
                continue
        lines.append([it])
    out = []
    for ln in lines:
        ln.sort(key=lambda x: x["left"])
        box = [min(x["left"] for x in ln) / width, min(x["top"] for x in ln) / height,
               max(x["right"] for x in ln) / width, max(x["bottom"] for x in ln) / height]
        out.append({"text": " ".join(x["text"] for x in ln), "score": min(x["score"] for x in ln),
                    "box": [round(min(1.0, max(0.0, v)), 4) for v in box]})
    return out


def _ocr_image(data: bytes) -> list[dict]:
    import numpy as np
    from PIL import Image, ImageOps

    try:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    except Exception as e:  # noqa: BLE001 - any unreadable image
        raise ScanError("This file could not be opened as a picture.") from e
    if max(img.size) > 3500:  # very large photos: shrink, the text stays readable
        img.thumbnail((3500, 3500))
    res = _engine()(np.asarray(img)[:, :, ::-1])  # the reader expects BGR, like OpenCV
    if not res.txts:
        return []
    lines = _group(res.boxes.tolist(), res.txts, res.scores, img.size[0], img.size[1])
    for ln in lines:
        ln["text"] = tidy(ln["text"])
    return lines


# Words the text reader often runs together on photos. Only spaces are put back; no letter is changed.
_HEADS = ("FIRST INFORMATION REPORT", "SEIZURE MAHAZAR", "ARREST MEMO", "CHEMICAL EXAMINER", "STATEMENT UNDER SECTION")


def tidy(line: str) -> str:
    for head in _HEADS:
        line = re.sub(r"\s*".join(re.escape(w) for w in head.split()), head, line)
    line = re.sub(r"(?<=[0-9A-Za-z])r/w\b", " r/w", line)  # "7-Br/w 8-A" -> "7-B r/w 8-A"
    line = re.sub(r"\b(Date|Time|No\.)(?=\d)", r"\1 ", line)  # "Date05-11-2026" -> "Date 05-11-2026"
    return line


def _pdf_lines(page) -> list[dict]:
    """The typed lines of a PDF page with where each sits, as `_group` gives them for a scan."""
    w, h = page.rect.width or 1, page.rect.height or 1
    out = []
    for block in page.get_text("dict").get("blocks", []):
        for line in block.get("lines", []):
            t = "".join(sp.get("text", "") for sp in line.get("spans", [])).strip()
            if t:
                x0, y0, x1, y1 = line["bbox"]
                out.append({"text": t, "score": 1.0,
                            "box": [round(min(1.0, max(0.0, v)), 4) for v in (x0 / w, y0 / h, x1 / w, y1 / h)]})
    return out


def layout_of(pages: list[list[dict]], max_lines: int = 150) -> list[dict]:
    """What the screen needs to replay the reading: per page, the lines with where they sit (box is None
    for a Word, Excel or text file, which has no picture)."""
    return [{"lines": [{"text": ln["text"][:300], "score": round(ln["score"], 3), "box": ln.get("box")}
                       for ln in page[:max_lines]]} for page in pages]


def read(data: bytes, filename: str) -> dict:
    """Read a scan, photo or PDF. Returns the text, how it was read, and the lines read with low confidence."""
    if len(data) > MAX_BYTES:
        raise ScanError("The file is larger than 15 MB.")
    ext = Path(filename or "").suffix.lower()
    pages: list[list[dict]] = []
    placed: list[list[dict]] | None = None  # for a typed PDF: the same lines with where they sit
    how = "ocr"
    if ext == ".pdf" or data[:5] == b"%PDF-":
        import pymupdf

        try:
            doc = pymupdf.open(stream=data, filetype="pdf")
        except Exception as e:  # noqa: BLE001
            raise ScanError("This PDF could not be opened.") from e
        if doc.page_count > 10:
            raise ScanError("Only the first 10 pages can be read at a time; this PDF has more.")
        typed = [p.get_text() for p in doc]
        if sum(len(t.strip()) for t in typed) > 40 * doc.page_count:
            how = "pdf_text"
            pages = [[{"text": ln, "score": 1.0} for ln in t.splitlines() if ln.strip()] for t in typed]
            placed = [_pdf_lines(p) for p in doc]
        else:
            pages = [_ocr_image(p.get_pixmap(dpi=200).tobytes("png")) for p in doc]
    elif ext in IMAGE_TYPES or not ext:
        pages = [_ocr_image(data)]
    else:
        raise ScanError("Upload a picture (PNG, JPG, TIFF) or a PDF.")
    lines = [(ln["text"], ln["score"]) for page in pages for ln in page]
    text = "\n".join(t for t, _ in lines).strip()
    if not text:
        raise ScanError("No text could be read from this file. If it is handwritten or in Telugu script, "
                        "the offline reader cannot read it yet.")
    telugu = len(re.findall(r"[ఀ-౿]", text))
    return {
        "text": text,
        "how": how,
        "pages": len(pages),
        "lines": len(lines),
        "confidence": round(sum(s for _, s in lines) / len(lines), 3),
        "unsure_lines": [t for t, s in lines if s < LOW_CONFIDENCE][:20],
        "telugu_characters": telugu,
        "layout": layout_of(placed or pages),
    }


def keep(data: bytes, filename: str, text: str, username: str) -> str:
    """Store the file exactly as received; return its fingerprint, which is its id."""
    sha = hashlib.sha256(data).hexdigest()
    ext = Path(filename or "").suffix.lower()
    ext = ext if ext in IMAGE_TYPES | {".pdf", ".docx", ".xlsx", ".txt"} else ".bin"
    d = scans_dir()
    path = d / f"{sha}{ext}"
    if not path.exists():
        path.write_bytes(data)
    meta = d / f"{sha}.json"
    if not meta.exists():
        meta.write_text(json.dumps({"filename": Path(filename or "scan").name, "ext": ext, "text": text,
                                    "uploaded_by": username, "uploaded_at": datetime.now().isoformat(timespec="seconds")},
                                   ensure_ascii=False), encoding="utf-8")
    else:
        # The same file, sent again by another officer: they hold it too, so they may use it.
        m = json.loads(meta.read_text(encoding="utf-8"))
        if username not in uploaders(m):
            m["also_uploaded_by"] = [*m.get("also_uploaded_by", []), username]
            meta.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    return sha


def uploaders(meta: dict) -> set[str]:
    """Everyone who has uploaded this exact file."""
    return {u for u in [meta.get("uploaded_by"), *meta.get("also_uploaded_by", [])] if u}


def page_png(path: Path, page: int) -> bytes:
    """One page of a kept PDF as a picture, for the screen to show while it replays the reading."""
    import pymupdf

    doc = pymupdf.open(path)
    if not 0 <= page < min(doc.page_count, 10):
        raise ScanError("No such page")
    return doc[page].get_pixmap(dpi=110).tobytes("png")


def info(scan_id: str) -> dict | None:
    if not re.fullmatch(r"[0-9a-f]{64}", scan_id or ""):
        return None
    meta = scans_dir() / f"{scan_id}.json"
    if not meta.exists():
        return None
    out = json.loads(meta.read_text(encoding="utf-8"))
    out["path"] = scans_dir() / f"{scan_id}{out['ext']}"
    return out


# --- From the text read to a filled "Register a case" form ------------------------------------------------

# Seized item as the reader names it -> the department's name for it, and the kind of crime it usually means.
DEPT_ITEM = {"id_liquor": "Illicitly Distilled - Liquor", "fermented_wash": "Fermented Jaggery Wash",
             "ndpl": "Non-Duty Paid - Liquor", "imfl": "Duty Paid - Liquor", "ganja": "Dry Ganja"}
SAMPLE_NATURE = {"id_liquor": "id_liquor_transport", "fermented_wash": "fermented_wash", "ndpl": "ndpl_transport",
                 "imfl": "belt_shop", "ganja": "ganja"}
VEHICLE_WORDS = ("motorcycle", "motor cycle", "scooter", "auto", "car", "jeep", "lorry", "van", "tractor", "bicycle")


def _after(label: str, text: str) -> str | None:
    m = re.search(label, text, flags=re.I)
    return m.group(1).strip(" .,;:") if m else None


def prefill(session, user, text: str) -> dict:
    """The facts found in a scan, as the "Register a case" form expects them, with what was filled and what
    the officer must still check. Only facts written in the paper are used; nothing is guessed."""
    from sqlalchemy import select

    from ufir import dept, forms, register
    from ufir.db.models import Mandal, Village
    from ufir.extract import rules

    ex = rules.extract(text)
    stations = register.allowed_stations(session, user)
    if not stations:
        raise PermissionError("Your role cannot register a case")
    low = text.lower()
    st = next((s for s in stations if re.search(rf"\b{re.escape(forms._station_place(s.name).lower())}\b", low)), None)
    st = st or next((s for s in stations if s.id == user.station_id), stations[0])
    ds = st.dataset
    filled, check = [], []

    out: dict = {"station_id": st.id, "sample": bool(re.search(r"\bsample\b", low) and re.search(r"made[- ]up", low))}
    if ex.doc_date:
        out["registered_on"] = ex.doc_date
        filled.append("date of the FIR")
    occ = re.search(r"occurrence of offence\W*(?:date)?\s*(\d{1,2}-\d{1,2}-\d{4})(?:.*?time\s*(?:period)?\s*([0-9:.]+\s*hrs))?",
                    text, flags=re.I)
    if occ:
        out["occurrence_date"], out["occurrence_time"] = occ.group(1), occ.group(2)
        filled.append("date and time of the offence")

    place = re.sub(r"^\s*[a-z]\.\s*address\s*", "", ex.place or "", flags=re.I).strip(" .,") if ex.place else ""
    if place:
        out["place_text"] = place[:200]
        filled.append("place")
    villages = session.execute(select(Village, Mandal).join(Mandal, Mandal.id == Village.mandal_id)
                               .where(Mandal.district_id == st.district_id)).all()
    # The name the paper calls a village ("Gadarada village", "Gadarada (V)"), else the first village named.
    named = re.search(r"([A-Za-z][A-Za-z .]+?)\s+(?:village|\(v\))", place, flags=re.I) if place else None
    spots = []
    for v, m in villages:
        hit = re.search(rf"\b{re.escape(v.name_en.lower())}\b", place.lower()) if place else None
        if hit:
            said = bool(named) and named.group(1).strip().lower().endswith(v.name_en.lower())
            spots.append((not said, hit.start(), v, m))
    vhit = min(spots, key=lambda x: (x[0], x[1]))[2:] if spots else None
    if vhit:
        out["village_id"] = vhit[0].id
        filled.append(f"village ({vhit[0].name_en}, matched to the station's list)")
    elif place:
        check.append("village: not matched to the station's list of villages; choose it")

    # A machine reading often gives "Al" or "AI" for "A1".
    said = re.sub(r"\bA-?[lI|](?=\s+(?:was|were|is|escaped|absconded|ran|fled)\b)", "A1", text)
    arrested = {int(n) for n in re.findall(r"\bA-?(\d)\b[^.;]{0,30}?\b(?:was|were|is)\s+(?:apprehended|arrested)", said, re.I)}
    escaped = {int(n) for n in re.findall(r"\bA-?(\d)\b[^.;]{0,30}?\b(?:escaped|absconded|ran away|fled)", said, re.I)}
    accused = []
    for i, p in enumerate(ex.persons, 1):
        n = p.accused_no or i
        status = "to_be_arrested" if n in escaped else "arrested"
        accused.append({"name": p.name, "father": p.father, "age": p.age, "alias": p.alias, "village": p.village,
                        "phone": p.phone, "status": status})
        if n not in arrested and n not in escaped:
            check.append(f"A{n} {p.name}: the paper does not say whether arrested; set as arrested, change if not")
    if accused:
        out["accused"] = accused
        filled.append(f"{len(accused)} accused with father's name, age and village where written")

    seizures = []
    for x in ex.seizures:
        item = DEPT_ITEM.get(x.item, x.item) if ds == "dept" else x.item
        seizures.append({"item": item, "quantity": x.quantity_std or x.quantity, "unit": x.std_unit or x.unit})
    if seizures:
        out["seizures"] = seizures
        filled.append(f"{len(seizures)} item(s) seized")
        first = ex.seizures[0].item
        out["nature"] = DEPT_ITEM.get(first, "") if ds == "dept" else SAMPLE_NATURE.get(first, "")
        if out["nature"]:
            filled.append("kind of crime (from the first item seized; check it)")
    if not out.get("nature"):
        check.append("kind of crime: choose it")

    vehicles = []
    for v in ex.vehicles:
        before = text[max(0, v.span[0] - 40):v.span[0]].lower()
        kind = next((w for w in VEHICLE_WORDS if w in before), None)
        reg = v.reg_norm
        m = re.fullmatch(r"([A-Z]{2})(\d{1,2})([A-Z]{0,3})(\d{1,4})", reg)
        vehicles.append({"registration": " ".join(g for g in m.groups() if g) if m else reg, "kind": kind})
    if vehicles:
        out["vehicles"] = vehicles
        filled.append(f"{len(vehicles)} vehicle(s)")

    line = re.search(r"Act\s*:?\s+(.+?(?:Act|Rules),?\s*\d{4})\s*,?\s*Sections?\s+([^\n]+)", text, flags=re.I)
    if line:
        act = re.sub(r"\bA\.\s*P\.\s*", "AP ", line.group(1))  # 'A.P. Prohibition Act' as the register writes it
        charge = dept.parse_sections(f"u/s {line.group(2)} of {act}")
        if charge.text:
            out["sections_text"] = charge.text
            filled.append(f"sections ({charge.text})")
    if "sections_text" not in out:
        check.append("sections of law: not read from the paper; use the suggestions")

    who = re.search(r"complainant[^\n]*?name\s+([^,\n]+)(?:,\s*([^,\n]+))?", text, flags=re.I)
    if who:
        out["complainant"] = {"name": who.group(1).strip(), "rank": (who.group(2) or "").strip() or None}
        filled.append("complainant")

    facts = re.search(r"(?:FIR Contents|Brief facts|Facts of the case)\s*:?\s*(.+?)(?=\n\s*1[3-5]\.|\Z)", text,
                      flags=re.I | re.S)
    body = facts.group(1) if facts else ""
    body = "\n".join(ln for ln in body.splitlines() if not re.search(r"made[- ]up document", ln, re.I))
    if body.strip():
        out["facts"] = " ".join(body.split())[:6000]
        filled.append("facts of the case")
    else:
        check.append("facts of the case: not found; type them")

    check.append("every field: the text was read by machine from a scan; compare it with the paper")
    form = register.CaseIn(**{**out, "nature": out.get("nature") or ""}).model_dump(mode="json")
    return {"form": form, "filled": filled, "check": check}
