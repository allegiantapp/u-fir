"""Packs the data the online copy starts from (online/pydata) and the Python parts it runs on (online/py).

Run from the repo root with the backend's Python:
    backend/.venv/Scripts/python.exe online/tools/prepare.py
- online/pydata/ufir.db.gz   a consistent copy of data/ufir.db (the demo database), compressed
- online/pydata/eval, scans, cache/llm   prepared results, stored papers, cached handwriting reads
The Pyodide libraries (online/py/packages) and the extra wheels (online/py/wheels) are kept as they are.
"""
import gzip, shutil, sqlite3, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA, OUT = ROOT / "data", ROOT / "online" / "pydata"

if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir(parents=True)
with tempfile.TemporaryDirectory() as tmp:
    db = Path(tmp) / "ufir.db"
    src = sqlite3.connect(f"file:{(DATA / 'ufir.db').as_posix()}?mode=ro", uri=True)
    dst = sqlite3.connect(db)
    src.backup(dst)
    dst.execute("PRAGMA journal_mode=DELETE")
    dst.close(); src.close()
    with open(db, "rb") as f, gzip.open(OUT / "ufir.db.gz", "wb", 9) as g:
        shutil.copyfileobj(f, g)
for sub in ("eval", "scans", "cache/llm"):
    if (DATA / sub).exists():
        shutil.copytree(DATA / sub, OUT / sub)
size = sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file())
print(f"online/pydata ready: {size / 1e6:.1f} MB")
