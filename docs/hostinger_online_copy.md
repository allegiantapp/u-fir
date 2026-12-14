# Putting u-FIR online on Hostinger (view-only copy)

Hostinger's **Web Apps** (deploy from GitHub) run Node.js only. The full u-FIR is a Python program, so
what goes on Hostinger is a **view-only copy**: the same screens, answered from records made on the
owner's computer. It needs no database and calls no AI model.

**Works online:** sign-in, dashboard, cases and case files (summary, next steps, to-dos as recorded),
networks with "How this network was found", people, villages, map, risk, reports, search examples,
audit and evaluation.

**Switched off online:** saving or editing anything, registering an FIR, uploading or reading papers,
the Assistant and every AI feature. These show: "This online copy is view-only..."

**Accounts online:** SHO Palasa (`sho_skl01`) and Commissioner (`commissioner`) on made-up Sample data.
SHO Korukonda (`sho_eg02`) and Commissioner (`commissioner_dept`) on the department's test data, but only
when the key below is set.

## Steps in Hostinger (hPanel)

1. **Websites → Add website → Web App** (or **Node.js Apps**), then **Import Git repository** and connect
   GitHub. Choose the repository **allegiantapp/u-fir**, branch **main**.
2. Build settings:
   - Framework: **Express.js** (or "Other" / custom Node.js).
   - Node.js version: **22**.
   - Application root / directory: **./** (the repository root).
   - Build command: **build** (it only prints a message: the web app in `online/dist` is already built).
   - Entry file / start file: **online/server.js**.
3. **Environment variables** (optional): add `UFIR_DATA_KEY` with the value from
   `deploy/DATA_KEY.txt` on the owner's computer. Without it, only the Sample accounts appear.
   Never put this key in GitHub.
4. **Deploy**. When it finishes, open the address Hostinger shows.

## Refreshing the online copy after changes

On the owner's computer, from the u-FIR folder:

```
cd frontend && npm run build && cd ..
backend\.venv\Scripts\python.exe online\tools\record.py
rmdir /s /q online\dist & xcopy /e /i frontend\dist online\dist
```

Then commit and push; Hostinger redeploys from GitHub.
