"""Records u-FIR's answers for the online view-only copy (online/server.js).

Run on the owner's computer, from the repo root, with the backend's Python:
    backend/.venv/Scripts/python.exe online/tools/record.py
It starts a private u-FIR on port 8010 against a COPY of data/ufir.db with every AI model switched
off, opens each screen in headless Chrome for the demo accounts (so the exact requests are caught),
then fetches the detail pages (cases, people, networks, villages) directly. Output:
    online/data/sample.json.gz      sample-data accounts (made-up data), plain
    online/data/dept.json.gz.enc    department-data accounts, locked with deploy/DATA_KEY.txt
"""
import gzip, json, os, re, shutil, subprocess, sys, tempfile, threading, time
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
TMP = Path(tempfile.mkdtemp(prefix="ufir-rec-"))
shutil.copy(ROOT / "data" / "ufir.db", TMP / "ufir.db")
os.environ.update(UFIR_DB_PATH=str(TMP / "ufir.db"), UFIR_LLM_PROVIDER="offline", UFIR_PAID_API_APPROVED="false")
sys.path.insert(0, str(ROOT / "backend"))

import httpx, jwt, uvicorn  # noqa: E402
from ufir.api import app as ufir_app, DIST  # noqa: E402

PORT = 8010
BASE = f"http://127.0.0.1:{PORT}"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
ACCOUNTS = {"sample": ["sho_skl01", "commissioner"], "dept": ["sho_eg02", "commissioner_dept"]}
PAGES = ["/", "/search", "/cases", "/read", "/papers", "/register", "/reports", "/reports?tab=pending",
         "/reports?tab=destruction", "/reports?tab=followup", "/reports?tab=brief", "/reports?tab=seasons",
         "/villages", "/networks", "/map", "/risk", "/review", "/assistant", "/audit", "/evaluation", "/help"]
CAP = {"case": 120, "person": 120, "village": 60}

store: dict[str, dict[str, object]] = {}   # user ("_public" for no sign-in) -> "path?query" -> JSON


class Recorder:
    """Wraps the app and keeps every successful JSON answer to a GET under /api/."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "GET" or not scope["path"].startswith("/api/") \
                or scope["path"].startswith("/api/tiles/"):
            return await self.app(scope, receive, send)
        user = "_public"
        for k, v in scope["headers"]:
            if k == b"authorization" and v.startswith(b"Bearer "):
                user = jwt.decode(v[7:].decode(), options={"verify_signature": False})["sub"]
        key = scope["path"] + ("?" + scope["query_string"].decode() if scope["query_string"] else "")
        status, ctype, body = [0], [b""], []

        async def capture(msg):
            if msg["type"] == "http.response.start":
                status[0] = msg["status"]
                ctype[0] = dict(msg.get("headers", [])).get(b"content-type", b"")
            elif msg["type"] == "http.response.body":
                body.append(msg.get("body", b""))
                if not msg.get("more_body") and status[0] == 200 and ctype[0].startswith(b"application/json"):
                    store.setdefault(user, {})[key] = json.loads(b"".join(body))
            await send(msg)
        return await self.app(scope, receive, capture)


def serve():
    uvicorn.run(Recorder(ufir_app), host="127.0.0.1", port=PORT, log_level="warning")


def ids(obj, names, kinds=(int,)):
    """Every integer found under any of the given keys, anywhere in a JSON answer."""
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in names and isinstance(v, kinds) and not isinstance(v, bool):
                out.append(v)
            out += ids(v, names, kinds)
    elif isinstance(obj, list):
        for v in obj:
            out += ids(v, names, kinds)
    return out


def main():
    threading.Thread(target=serve, daemon=True).start()
    for _ in range(60):
        try:
            httpx.get(BASE + "/api/auth/users", timeout=2); break
        except Exception:
            time.sleep(1)
    shot = DIST / "_rec.html"
    shot.write_text("<script>var h=decodeURIComponent(location.hash.slice(1)).split('|');"
                    "localStorage.setItem('ufir.token',h[0]);location.replace(h[1]);</script>")
    profile = TMP / "chrome"
    logins = {}
    try:
        for group in ACCOUNTS.values():
            for u in group:
                r = httpx.post(BASE + "/api/auth/login", json={"username": u}).json()
                logins[u] = r["user"]
                tok, h = r["token"], {"Authorization": f"Bearer {r['token']}"}
                for page in PAGES:
                    subprocess.run([CHROME, "--headless=new", "--disable-gpu", f"--user-data-dir={profile}",
                                    "--virtual-time-budget=9000", "--dump-dom",
                                    f"{BASE}/_rec.html#{quote(tok + '|' + page)}"],
                                   capture_output=True, timeout=90)
                c = httpx.Client(base_url=BASE, headers=h, timeout=120)
                get = lambda p: c.get(p)  # noqa: E731  (answers are kept by the Recorder)
                for tab in ("persons", "outlets", "villages"):
                    get(f"/api/risk/{tab}?limit=60")
                for p in range(1, 6):
                    get(f"/api/cases?page={p}&page_size=30")
                for ex in (store.get(u, {}).get("/api/search/examples") or []):
                    get("/api/search?" + httpx.QueryParams({"q": ex["q"]}).__str__())
                for n in (store.get(u, {}).get("/api/networks") or []):
                    nid = n.get("network_id") if isinstance(n, dict) else None
                    if nid is not None:
                        get(f"/api/networks/{nid}/graph")
                mine = lambda: list(store.get(u, {}).values())  # noqa: E731
                cases = list(dict.fromkeys(ids(mine(), {"case_id"}) + ids([v for k, v in store.get(u, {}).items()
                                                                           if k.startswith("/api/cases?")], {"id"})))
                for cid in cases[:CAP["case"]]:
                    for suffix in ("", "/guidance", "/feedback", "/papers-brief"):
                        get(f"/api/cases/{cid}{suffix}")
                people = list(dict.fromkeys(ids(mine(), {"person_id"}) + [int(m) for m in re.findall(
                    r'"id": "P(\d+)"', json.dumps([v for k, v in store.get(u, {}).items() if "/graph" in k]))]))
                for pid in people[:CAP["person"]]:
                    for suffix in ("", "/graph", "/without"):
                        get(f"/api/persons/{pid}{suffix}")
                for extra in ("/api/villages?sort=forecast&limit=3000", "/api/risk/outlets?limit=400",
                              "/api/review?kind=match&limit=25", "/api/audit?limit=200", "/api/audit/verify",
                              "/api/eval/dept", "/api/eval"):
                    get(extra)
                vl = store.get(u, {}).get("/api/villages?sort=forecast&limit=3000") or {}
                top = [v["village_id"] for v in (vl.get("items") or [])[:CAP["village"]] if v.get("village_id")]
                for vid in list(dict.fromkeys(top + ids(mine(), {"village_id"}, (int, str))))[:CAP["village"] * 2]:
                    get(f"/api/villages/{vid}")
                print(f"{u}: {len(store.get(u, {}))} answers")
    finally:
        shot.unlink(missing_ok=True)
        shutil.rmtree(TMP, ignore_errors=True)

    out = ROOT / "online" / "data"
    out.mkdir(parents=True, exist_ok=True)
    public = store.get("_public", {})
    for group, users in ACCOUNTS.items():
        doc = {"public": public if group == "sample" else {},
               "users": {u: {"user": logins[u], "answers": store.get(u, {})} for u in users}}
        raw = gzip.compress(json.dumps(doc, separators=(",", ":")).encode())
        if group == "sample":
            (out / "sample.json.gz").write_bytes(raw)
        else:
            key = (ROOT / "deploy" / "DATA_KEY.txt").read_text().strip()
            plain = TMP.parent / "ufir-dept.json.gz"
            plain.write_bytes(raw)
            subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-iter", "200000", "-salt",
                            "-pass", "env:UFIR_DATA_KEY", "-in", str(plain), "-out", str(out / "dept.json.gz.enc")],
                           check=True, env={**os.environ, "UFIR_DATA_KEY": key})
            plain.unlink()
    for f in out.iterdir():
        print(f.name, f"{f.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
