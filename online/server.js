// u-FIR online copy, for Node.js hosting (Hostinger Web Apps).
//
// Runs the real u-FIR (the Python code in backend/ufir) inside Node.js with Pyodide, on a database
// file: registering a case, the FIR and every document, finalising, Word downloads, to-do lists and
// comments all work. No AI model is called and new scanned papers are not read (the text reader
// cannot run here); both show the same messages as the full app with AI off.
//
// Start: node online/server.js   (Hostinger: entry file online/server.js)
// The database starts from online/pydata/ufir.db.gz. Changes are saved to online/runtime/ufir.db
// and kept across restarts of the same deployment; a new deployment starts fresh.

const http = require("http");
const https = require("https");
const fs = require("fs");
const path = require("path");
const zlib = require("zlib");
const crypto = require("crypto");

const PORT = process.env.PORT || 3000;
const ROOT = path.join(__dirname, "..");
const DIST = path.join(__dirname, "dist");
const PY = path.join(__dirname, "py");
const PYDATA = path.join(__dirname, "pydata");
const RUNTIME = path.join(__dirname, "runtime");
const SAVED_DB = path.join(RUNTIME, "ufir.db");
const PACKAGES = ["fastapi", "starlette", "pydantic", "sqlalchemy", "numpy", "pandas", "networkx",
  "scikit-learn", "lightgbm", "lxml", "anyio", "httpx", "typing-extensions"];

const log = (m) => console.log(`[u-FIR ${new Date().toISOString().slice(11, 19)}] ${m}`);

// ---- start Python and u-FIR (takes about 20 seconds) ----
let py, handle;
const ready = (async () => {
  const t0 = Date.now();
  const { loadPyodide } = await import("pyodide");
  const indexURL = path.dirname(require.resolve("pyodide/package.json")) + path.sep;
  // Hosting panels (Hostinger) start the app without a usable keyboard input, so give Python an empty
  // one and send its printed output to the log, instead of letting Pyodide open the process streams.
  py = await loadPyodide({
    indexURL, packageCacheDir: path.join(PY, "packages"),
    stdin: () => null,
    stdout: (s) => console.log(s),
    stderr: (s) => console.error(s),
  });
  await py.loadPackage(PACKAGES, { messageCallback: () => {}, errorCallback: (e) => log(e) });
  const site = py.runPython("import site; site.getsitepackages()[0]");
  for (const w of fs.readdirSync(path.join(PY, "wheels"))) {
    py.unpackArchive(new Uint8Array(fs.readFileSync(path.join(PY, "wheels", w))), "wheel", { extractDir: site });
  }
  const copyTree = (src, dst, keep = () => true) => {
    py.FS.mkdirTree(dst);
    for (const e of fs.readdirSync(src, { withFileTypes: true })) {
      const s = path.join(src, e.name), d = dst + "/" + e.name;
      if (e.isDirectory()) { if (e.name !== "__pycache__") copyTree(s, d, keep); }
      else if (keep(e.name)) py.FS.writeFile(d, new Uint8Array(fs.readFileSync(s)));
    }
  };
  copyTree(path.join(PY, "vendor", "rapidfuzz"), site + "/rapidfuzz");
  copyTree(path.join(ROOT, "backend", "ufir"), "/app/backend/ufir", (n) => n.endsWith(".py") || n.endsWith(".json"));
  copyTree(path.join(ROOT, "data", "reference"), "/app/data/reference");
  for (const sub of ["eval", "scans", "cache"]) {
    if (fs.existsSync(path.join(PYDATA, sub))) copyTree(path.join(PYDATA, sub), "/app/data/" + sub);
  }
  let db;
  try { db = fs.readFileSync(SAVED_DB); log("Using the saved database from this deployment."); }
  catch { db = zlib.gunzipSync(fs.readFileSync(path.join(PYDATA, "ufir.db.gz"))); log("Starting from the demo database."); }
  py.FS.writeFile("/app/data/ufir.db", new Uint8Array(db));
  py.globals.set("JWT_SECRET", process.env.UFIR_JWT_SECRET || crypto.randomBytes(32).toString("hex"));
  await py.runPythonAsync(fs.readFileSync(path.join(PY, "boot.py"), "utf8"));
  handle = py.globals.get("handle");
  log(`Ready in ${((Date.now() - t0) / 1000).toFixed(1)} s.`);
})();
ready.catch((e) => { log("Could not start u-FIR: " + (e && e.stack || e)); });

// One request at a time through Python (it has a single thread anyway).
let queue = Promise.resolve();
function inTurn(fn) {
  const run = queue.then(fn, fn);
  queue = run.catch(() => {});
  return run;
}

// Save the database back to disk shortly after any change.
let saveTimer = null;
function saveSoon() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => inTurn(() => {
    try {
      fs.mkdirSync(RUNTIME, { recursive: true });
      fs.writeFileSync(SAVED_DB + ".tmp", Buffer.from(py.FS.readFile("/app/data/ufir.db")));
      fs.renameSync(SAVED_DB + ".tmp", SAVED_DB);
    } catch (e) { log("Could not save the database: " + e.message); }
  }), 3000);
}

async function api(req, res, url) {
  const chunks = [];
  let size = 0;
  for await (const c of req) {
    size += c.length;
    if (size > 25e6) { res.writeHead(413, { "Content-Type": "application/json" }); return res.end('{"detail":"File too large."}'); }
    chunks.push(c);
  }
  try { await ready; } catch {
    res.writeHead(503, { "Content-Type": "application/json" });
    return res.end('{"detail":"u-FIR could not start on this server. See the server log."}');
  }
  const headers = Object.entries(req.headers).filter(([, v]) => typeof v === "string");
  const [status, outHeaders, body] = await inTurn(async () => {
    const r = await handle(req.method, url.pathname, url.search.slice(1), py.toPy(headers), new Uint8Array(Buffer.concat(chunks)));
    const v = r.toJs();
    r.destroy();
    return [v[0], v[1], Buffer.from(v[2])];
  });
  const h = {};
  for (const [k, v] of outHeaders) if (k.toLowerCase() !== "content-length") h[k] = v;
  h["Content-Length"] = body.length;
  res.writeHead(status, h);
  res.end(body);
  if (req.method !== "GET" && status < 400) saveSoon();
}

// ---- web app files and map tiles ----
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml",
  ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".json": "application/json",
  ".ico": "image/x-icon", ".woff2": "font/woff2", ".woff": "font/woff", ".pdf": "application/pdf", ".txt": "text/plain" };
const BANNER = `<div id="ufir-online-note" style="position:sticky;top:0;z-index:9999;width:100%;box-sizing:border-box;
background:#4E080F;color:#F2EFDC;font:600 13px 'Segoe UI',system-ui,sans-serif;text-align:center;padding:6px 12px;letter-spacing:.2px">
Online demo copy &middot; AI and reading new scanned papers are off here</div>`;
const indexHtml = fs.readFileSync(path.join(DIST, "index.html"), "utf8").replace(/<body([^>]*)>/, (m) => m + BANNER);

const tileCache = new Map();
function tile(res, z, x, y) {
  const key = `${z}/${x}/${y}`;
  if (tileCache.has(key)) { res.writeHead(200, { "Content-Type": "image/png", "Cache-Control": "public, max-age=604800" }); return res.end(tileCache.get(key)); }
  https.get(`https://tile.openstreetmap.org/${key}.png`, { headers: { "User-Agent": "u-FIR-prototype/1.0" } }, (r) => {
    const parts = [];
    r.on("data", (c) => parts.push(c));
    r.on("end", () => {
      const b = Buffer.concat(parts);
      if (r.statusCode === 200) { if (tileCache.size > 3000) tileCache.clear(); tileCache.set(key, b); }
      res.writeHead(r.statusCode || 502, { "Content-Type": "image/png", "Cache-Control": "public, max-age=604800" });
      res.end(b);
    });
  }).on("error", () => { res.writeHead(502); res.end(); });
}

http.createServer(async (req, res) => {
  try {
    const url = new URL(req.url, "http://x");
    const p = url.pathname;
    if (p.startsWith("/api/")) {
      const t = p.match(/^\/api\/tiles\/(\d+)\/(\d+)\/(\d+)\.png$/);
      if (t) return tile(res, t[1], t[2], t[3]);
      return await api(req, res, url);
    }
    const f = path.join(DIST, path.normalize(decodeURIComponent(p)).replace(/^([\\/])+/, ""));
    if (f.startsWith(DIST + path.sep) && path.basename(f) !== "index.html" && fs.existsSync(f) && fs.statSync(f).isFile()) {
      const ext = path.extname(f).toLowerCase();
      res.writeHead(200, { "Content-Type": TYPES[ext] || "application/octet-stream",
        "Cache-Control": p.startsWith("/assets/") ? "public, max-age=31536000, immutable" : "no-cache" });
      return fs.createReadStream(f).pipe(res);
    }
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-cache" });
    res.end(indexHtml);
  } catch (e) {
    log("Request failed: " + (e && e.stack || e));
    if (!res.headersSent) { res.writeHead(500, { "Content-Type": "application/json" }); res.end('{"detail":"Something went wrong in the online copy."}'); }
  }
}).listen(PORT, () => log(`Listening on port ${PORT}; starting Python...`));
