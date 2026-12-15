# Putting u-FIR online on Hostinger

Hostinger's **Web Apps** (deploy from GitHub) run Node.js only. The online copy therefore runs the
real u-FIR Python code (`backend/ufir`) **inside Node.js with Pyodide** (Python compiled for the web),
on a database file. No separate database server is needed.

**Works online, as on the owner's computer:** every account (65 officers, both data sets), dashboard,
**Register a case → FIR and all documents → finalise → Word download**, case list and filters, case
files with Summary and next steps, to-do lists, comments, people, networks with "How this network was
found", villages and forecast, map, risk, reports, search, audit and evaluation.

**Off online:** the AI features (the app runs on fixed rules, as when AI is switched off) and reading
*new* scanned papers (the text reader cannot run inside Node). A bar at the top of every page says so.

**Saving:** changes are saved to `online/runtime/ufir.db` on the server and kept across restarts.
A new deployment starts again from the demo database (`online/pydata/ufir.db.gz`).

**Start-up:** about 10-20 seconds after each (re)start; pages wait until it is ready.

## Steps in Hostinger (hPanel)

1. **Websites → Add website → Web App**, then **Import Git repository** and connect GitHub.
   Choose the repository **allegiantapp/u-fir**, branch **main**.
2. Build settings:
   - Framework: **Express.js** (or "Other" / custom Node.js).
   - Node.js version: **22**.
   - Application root / directory: **./** (the repository root).
   - Build command: **build** (Hostinger installs `pyodide` from package.json first; the web app in
     `online/dist` is already built).
   - Entry file / start file: **online/server.js**.
3. **Deploy**, then open the address Hostinger shows. After a new push, choose **Redeploy**.

## Refreshing the online copy after changes

On the owner's computer, from the u-FIR folder:

```
cd frontend && npm run build && cd ..
rmdir /s /q online\dist & xcopy /e /i frontend\dist online\dist
backend\.venv\Scripts\python.exe online\tools\prepare.py
```

`prepare.py` packs the current demo database (`data/ufir.db`) and its papers into `online/pydata`.
Python code changes in `backend/ufir` are picked up automatically. Then commit and push.
