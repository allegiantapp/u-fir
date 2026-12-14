"""Packs the demo data for the hosted copy and locks it.

Run from the repo root:  backend/.venv/Scripts/python.exe deploy/pack_data.py
Writes deploy/data.bundle.enc (committed) from a read-only copy of data/ufir.db plus the stored
papers, prepared results and map tiles. The key is read from deploy/DATA_KEY.txt (never committed);
a new one is made if that file is missing. Needs the `openssl` command (Git for Windows has it).
"""
import os, secrets, sqlite3, subprocess, tarfile, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
KEY = ROOT / "deploy" / "DATA_KEY.txt"
OUT = ROOT / "deploy" / "data.bundle.enc"

if not KEY.exists():
    KEY.write_text(secrets.token_hex(32))
key = KEY.read_text().strip()

with tempfile.TemporaryDirectory() as tmp:
    db = Path(tmp) / "ufir.db"
    src = sqlite3.connect(f"file:{(DATA / 'ufir.db').as_posix()}?mode=ro", uri=True)
    dst = sqlite3.connect(db)
    src.backup(dst)
    dst.execute("PRAGMA journal_mode=DELETE")
    dst.close(); src.close()
    tgz = Path(tmp) / "data.tar.gz"
    with tarfile.open(tgz, "w:gz") as t:
        t.add(db, "ufir.db")
        for sub in ("scans", "eval", "cache/llm", "cache/tiles"):
            if (DATA / sub).exists():
                t.add(DATA / sub, sub)
        if (DATA / "cache" / "usage.jsonl").exists():   # what has been spent so far still counts
            t.add(DATA / "cache" / "usage.jsonl", "cache/usage.jsonl")
    subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-iter", "200000", "-salt",
                    "-pass", "env:UFIR_DATA_KEY", "-in", str(tgz), "-out", str(OUT)],
                   check=True, env={**os.environ, "UFIR_DATA_KEY": key})
print(f"Wrote {OUT} ({OUT.stat().st_size / 1e6:.1f} MB)")
