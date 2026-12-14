"""A handwritten or Telugu paper, read by an AI model that sees pictures.

The offline text reader (scan.py) reads printed English only. For handwriting, and for Telugu written or
printed, the page picture is sent to the AI model, which returns:

- the page line by line as written, in its own script (Telugu stays Telugu), with the words it is unsure of;
- what was struck out and written instead;
- the same page in English, which the rest of u-FIR (the FIR reader and "Start a case from this") reads.

Every figure in the English version (dates, times, quantities, ages, vehicle and section numbers) is checked
against the line-by-line writing; a figure found only in the English is listed for the officer. Nothing read
enters the records until the officer has checked it on the "Register a case" form. The reading is marked
as done by the AI model, with the model's name, on screen and in the audit log.

This needs the AI model switched on (and the paid call approved). With the model off, the officer is told so
and can still try the offline reader, which reads handwriting poorly.
"""

from __future__ import annotations

import io
import re
from pathlib import Path

from pydantic import BaseModel, Field

from ufir.llm import LLMUnavailable, get_provider

MAX_PAGES = 3
MAX_EDGE = 2576  # the largest picture side the model looks at; larger pictures are made smaller first
SEND_AS = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
TELUGU_DIGITS = str.maketrans("౦౧౨౩౪౫౬౭౮౯", "0123456789")


class WrittenLine(BaseModel):
    text: str = Field(description="One line of the page exactly as written or printed, in its own script")
    unsure: list[str] = Field(description="Words or figures of this line read with doubt, as they appear in `text`")


class PageReading(BaseModel):
    readable: bool = Field(description="False when the picture is not a page of writing or cannot be read at all")
    language: str = Field(description="Telugu, English, or Telugu and English")
    handwritten: bool = Field(description="True when the entries on the page are written by hand")
    original: list[WrittenLine] = Field(description="Every line of the page, top to bottom, as written")
    struck_out: list[str] = Field(description="Each crossing-out: what was struck out and what was written instead")
    english: list[str] = Field(description="The same page in English, line by line, in the same order")
    note: str = Field(description="One or two sentences on the state of the page and what the officer should check")


SYSTEM = """You read scanned or photographed papers of the Andhra Pradesh Prohibition & Excise Department: first \
information reports, statements, mahazars and memos, handwritten or printed, in Telugu, English or both. You \
transcribe and translate. You do not interpret, complete, correct or add.

original: every line of the page from top to bottom, printed form labels included, in the script it is \
written in. Telugu stays in Telugu script. Figures stay exactly as written (Telugu numerals stay Telugu \
numerals). Where a word or figure is hard to read, give your best reading in the line and also list it in \
that line's unsure list. Where something cannot be read at all, write [unreadable] in its place.

struck_out: for each crossing-out, say what was struck out and what was written instead, for example \
"120 struck out, 150 written". Leave struck-out text out of the lines.

english: the same page in English, in the same order, one English line for each line of the page; when the \
particulars of one person run over two lines, join them into one English line. Keep printed English labels \
as printed. Translate Telugu words. Spell names of people and places as they are usually spelled in English; \
never translate a name. Use the forms police papers use in English: "S/o" for son of, "R/o" for resident \
of, "aged 38 yrs", "Ltrs" for litres, "hrs" for times, "ID liquor" for నాటుసారా or సారా (illicitly \
distilled liquor), "FJ wash" for బెల్లం ఊట (fermented jaggery wash), "was arrested", "escaped". Write \
figures with ordinary digits. Write nothing that is not on the page: no name, date, quantity, section or \
place that is not written there. A figure you are unsure of stays as you read it and is listed as unsure.

note: one or two plain sentences for the officer: the state of the page and anything to check."""

PROMPT = "Read this page."


def _pictures(data: bytes, filename: str) -> list[tuple[bytes, str]]:
    """The page pictures to send: at most MAX_PAGES, at most MAX_EDGE on the long side, as JPEG or PNG."""
    from PIL import Image

    ext = Path(filename or "").suffix.lower()
    images: list[Image.Image] = []
    if ext == ".pdf" or data[:5] == b"%PDF-":
        import pymupdf

        doc = pymupdf.open(stream=data, filetype="pdf")
        if doc.page_count > MAX_PAGES:
            raise ValueError(f"The AI model reads up to {MAX_PAGES} pages at a time; this PDF has {doc.page_count}.")
        for page in doc:
            images.append(Image.open(io.BytesIO(page.get_pixmap(dpi=200).tobytes("png"))))
    else:
        try:
            img = Image.open(io.BytesIO(data))
            img.load()
        except Exception as e:  # noqa: BLE001
            raise ValueError("This picture could not be opened.") from e
        if ext in SEND_AS and max(img.size) <= MAX_EDGE:
            return [(data, SEND_AS[ext])]
        images.append(img)
    out = []
    for img in images:
        img = img.convert("RGB")
        if max(img.size) > MAX_EDGE:
            img.thumbnail((MAX_EDGE, MAX_EDGE))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=90)
        out.append((buf.getvalue(), "image/jpeg"))
    return out


def figures_not_on_paper(english: str, original: str) -> list[str]:
    """Figures in the English version that are not in the line-by-line writing (Telugu numerals counted)."""
    from ufir.casefile import unsupported_figures

    return unsupported_figures(english, {"original": original.translate(TELUGU_DIGITS)})


def read(data: bytes, filename: str) -> dict:
    """Read a page picture (or a PDF of up to three pages) with the AI model. The result has the same keys
    as scan.read, with `text` the English version, plus `ai` with the writing as it is on the paper."""
    provider = get_provider()
    if provider.is_offline:
        raise LLMUnavailable("Handwriting and Telugu need the AI model, which is switched off (offline mode).")
    pages = []
    for picture, media_type in _pictures(data, filename):
        got = provider.read_image(system=SYSTEM, prompt=PROMPT, image=picture, media_type=media_type, schema=PageReading)
        if got is None:
            raise LLMUnavailable("The AI model did not return a reading of this page.")
        pages.append(got)
    if not any(p.readable and p.original for p in pages):
        raise ValueError("The AI model found no writing it could read on this page.")

    original = [ln for p in pages for ln in p.original if ln.text.strip()]
    english = [ln.strip() for p in pages for ln in p.english if ln.strip()]
    original_text = "\n".join(ln.text for ln in original)
    text = "\n".join(english)
    unsure = [{"line": ln.text, "words": [w for w in ln.unsure if w.strip()]} for ln in original if any(w.strip() for w in ln.unsure)]
    unreadable = sum(ln.text.count("[unreadable]") for ln in original)
    languages = list(dict.fromkeys(p.language for p in pages if p.language))
    model = provider.model_for("reasoning") or provider.name
    return {
        "text": text,
        "how": "ai_vision",
        "pages": len(pages),
        "lines": len(original),
        "confidence": None,  # the model gives no score; its doubts are listed word by word instead
        "unsure_lines": [u["line"] for u in unsure][:20],
        "telugu_characters": len(re.findall(r"[ఀ-౿]", original_text)),
        # The writing as on the paper, for the screen to replay. The model does not say where each line sits.
        "layout": [{"lines": [{"text": ln.text[:300], "score": 0.5 if any(w.strip() for w in ln.unsure) else 1.0, "box": None}
                              for ln in p.original if ln.text.strip()][:150]} for p in pages],
        "ai": {
            "model": model,
            "language": " / ".join(languages),
            "handwritten": any(p.handwritten for p in pages),
            "original_text": original_text,
            "english_lines": english,
            "unsure": unsure,
            "unreadable": unreadable,
            "struck_out": [s for p in pages for s in p.struck_out if s.strip()],
            "note": " ".join(p.note.strip() for p in pages if p.note.strip()),
            "figures_not_on_paper": figures_not_on_paper(text, original_text),
        },
    }
