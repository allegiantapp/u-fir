// u-FIR online view-only copy, for Node.js hosting (Hostinger Web Apps).
// Serves the built web app (online/dist) and answers the screens from answers recorded on the
// owner's computer (online/data). Nothing is saved, no papers are read and no AI model is called:
// any action that would change something gets a polite "view-only" reply.
//
// Department-data accounts appear only when the host has UFIR_DATA_KEY set (Hostinger:
// Environment variables); without it, only the made-up "Sample" accounts are offered.

const http = require("http");
const https = require("https");
const fs = require("fs");
const path = require("path");
const zlib = require("zlib");
const crypto = require("crypto");

const PORT = process.env.PORT || 3000;
const DIST = path.join(__dirname, "dist");
const DATA = path.join(__dirname, "data");
const VIEW_ONLY =
  "This online copy is view-only: saving, uploading papers and the AI assistant are switched off here. " +
  "Everything works in the full version shown in the live demo.";
const NOT_RECORDED = "This page is not part of the online view-only copy. It works in the full version shown in the live demo.";

// ---- recorded answers ----
function unlock(file, pass) {
  // openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt (file starts with "Salted__" + 8-byte salt)
  const buf = fs.readFileSync(file);
  const salt = buf.subarray(8, 16);
  const kiv = crypto.pbkdf2Sync(pass, salt, 200000, 48, "sha256");
  const d = crypto.createDecipheriv("aes-256-cbc", kiv.subarray(0, 32), kiv.subarray(32));
  return Buffer.concat([d.update(buf.subarray(16)), d.final()]);
}
function norm(key) {
  const i = key.indexOf("?");
  if (i < 0) return key;
  const q = new URLSearchParams(key.slice(i + 1));
  q.sort();
  const s = q.toString();
  return s ? key.slice(0, i) + "?" + s : key.slice(0, i);
}
const users = {};   // username -> { user, answers: Map(normalised key -> JSON) , byPath: Map(path -> JSON) }
let publicAnswers = new Map();
function load(doc) {
  for (const [k, v] of Object.entries(doc.public || {})) publicAnswers.set(norm(k), v);
  for (const [name, u] of Object.entries(doc.users)) {
    const answers = new Map(), byPath = new Map();
    for (const [k, v] of Object.entries(u.answers)) {
      const n = norm(k);
      answers.set(n, v);
      const p = n.split("?")[0];
      if (!byPath.has(p) || !n.includes("?")) byPath.set(p, v);
    }
    users[name] = { user: u.user, answers, byPath };
  }
}
load(JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(DATA, "sample.json.gz")))));
const deptFile = path.join(DATA, "dept.json.gz.enc");
if (process.env.UFIR_DATA_KEY && fs.existsSync(deptFile)) {
  try {
    load(JSON.parse(zlib.gunzipSync(unlock(deptFile, process.env.UFIR_DATA_KEY.trim()))));
    console.log("Department-data accounts unlocked.");
  } catch (e) {
    console.log("UFIR_DATA_KEY did not unlock the department data; offering sample accounts only.");
  }
}
console.log("Accounts:", Object.keys(users).join(", "));

// ---- helpers ----
function json(res, status, body) {
  const s = JSON.stringify(body);
  res.writeHead(status, { "Content-Type": "application/json", "Cache-Control": "no-store" });
  res.end(s);
}
function who(req) {
  const h = req.headers.authorization || "";
  const name = h.startsWith("Bearer view.") ? h.slice(12) : null;
  return name && users[name] ? name : null;
}
function readBody(req) {
  return new Promise((resolve) => {
    let b = "";
    req.on("data", (c) => { b += c; if (b.length > 1e5) req.destroy(); });
    req.on("end", () => { try { resolve(JSON.parse(b || "{}")); } catch { resolve({}); } });
  });
}
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml",
  ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".json": "application/json",
  ".ico": "image/x-icon", ".woff2": "font/woff2", ".woff": "font/woff", ".pdf": "application/pdf", ".txt": "text/plain" };
const BANNER = `<div id="ufir-online-note" style="position:fixed;left:50%;bottom:10px;transform:translateX(-50%);z-index:9999;
background:#4E080F;color:#F2EFDC;font:13px 'Segoe UI',system-ui,sans-serif;padding:6px 14px;border-radius:16px;
box-shadow:0 2px 8px rgba(0,0,0,.25);opacity:.92;pointer-events:none">Online view-only copy · saving, uploads and AI are off here</div>`;
let indexHtml = fs.readFileSync(path.join(DIST, "index.html"), "utf8").replace("</body>", BANNER + "</body>");

const tileCache = new Map();
function tile(res, z, x, y) {
  const key = `${z}/${x}/${y}`;
  if (tileCache.has(key)) { res.writeHead(200, { "Content-Type": "image/png", "Cache-Control": "public, max-age=604800" }); return res.end(tileCache.get(key)); }
  https.get(`https://tile.openstreetmap.org/${key}.png`, { headers: { "User-Agent": "u-FIR-prototype-viewer/1.0" } }, (r) => {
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

// ---- server ----
http.createServer(async (req, res) => {
  const url = new URL(req.url, "http://x");
  const p = url.pathname;

  if (p.startsWith("/api/")) {
    const t = p.match(/^\/api\/tiles\/(\d+)\/(\d+)\/(\d+)\.png$/);
    if (t) return tile(res, t[1], t[2], t[3]);
    if (p === "/api/auth/login" && req.method === "POST") {
      const { username } = await readBody(req);
      if (!users[username]) return json(res, 404, { detail: "This account is not part of the online view-only copy." });
      return json(res, 200, { token: "view." + username, user: users[username].user });
    }
    if (p === "/api/auth/users" && req.method === "GET") {
      const list = publicAnswers.get("/api/auth/users") || [];
      return json(res, 200, list.filter((u) => users[u.username]));
    }
    if (req.method !== "GET") return json(res, 403, { detail: VIEW_ONLY });
    const name = who(req);
    const key = norm(p + url.search);
    if (!name) {
      if (publicAnswers.has(key)) return json(res, 200, publicAnswers.get(key));
      return json(res, 401, { detail: "Please sign in." });
    }
    const u = users[name];
    if (u.answers.has(key)) return json(res, 200, u.answers.get(key));
    if (u.byPath.has(p)) return json(res, 200, u.byPath.get(p));
    return json(res, 404, { detail: NOT_RECORDED });
  }

  // the web app itself
  const f = path.join(DIST, path.normalize(p).replace(/^([\\/])+/, ""));
  if (f.startsWith(DIST) && p !== "/" && fs.existsSync(f) && fs.statSync(f).isFile()) {
    const ext = path.extname(f).toLowerCase();
    res.writeHead(200, { "Content-Type": TYPES[ext] || "application/octet-stream",
      "Cache-Control": p.startsWith("/assets/") ? "public, max-age=31536000, immutable" : "no-cache" });
    return fs.createReadStream(f).pipe(res);
  }
  res.writeHead(200, { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-cache" });
  res.end(indexHtml);
}).listen(PORT, () => console.log(`u-FIR online view-only copy on port ${PORT}`));
