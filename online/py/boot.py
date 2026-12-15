"""Starts the real u-FIR inside Pyodide (Python in Node.js) for the online copy.

online/server.js copies the code to /app/backend/ufir and the data to /app/data, sets JWT_SECRET,
then runs this file. `handle` takes one web request and returns [status, headers, body bytes].
"""
import os
import sqlite3
import sys

os.environ.update(
    UFIR_DB_PATH="/app/data/ufir.db",
    UFIR_LLM_PROVIDER="offline",      # no AI model is called online
    UFIR_PAID_API_APPROVED="false",
    UFIR_JWT_SECRET=JWT_SECRET,       # noqa: F821 - set by online/server.js
    RAPIDFUZZ_IMPLEMENTATION="python",
)
sys.path.insert(0, "/app/backend")

# Pyodide has no threads: run FastAPI's "in a thread" work directly instead.
import anyio.to_thread  # noqa: E402


async def _run_sync(func, *args, **_kw):
    return func(*args)


anyio.to_thread.run_sync = _run_sync

# One self-contained database file (no write-ahead log), so it can be saved back to disk.
_c = sqlite3.connect("/app/data/ufir.db")
_c.execute("PRAGMA journal_mode=DELETE")
_c.close()

from ufir.api import app  # noqa: E402
from ufir.db import init_db  # noqa: E402

init_db()


async def handle(method, path, query, headers, body):
    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method,
             "scheme": "https", "path": path, "raw_path": path.encode(), "query_string": query.encode(),
             "root_path": "", "headers": [(k.lower().encode("latin-1"), v.encode("latin-1")) for k, v in headers],
             "client": ("127.0.0.1", 0), "server": ("localhost", 443)}
    sent = False

    async def receive():
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}
        return {"type": "http.disconnect"}

    out = {"status": 500, "headers": [], "body": []}

    async def send(m):
        if m["type"] == "http.response.start":
            out["status"] = m["status"]
            out["headers"] = [[k.decode("latin-1"), v.decode("latin-1")] for k, v in m.get("headers", [])]
        elif m["type"] == "http.response.body":
            out["body"].append(m.get("body", b""))

    await app(scope, receive, send)
    return [out["status"], out["headers"], b"".join(out["body"])]
