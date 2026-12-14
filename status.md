# u-FIR status

Last updated: 2026-12-11. Read this first when resuming. **The demo is now on Monday 14 December 2026.**

## 2026-12-11 (afternoon): Claude switched on; handwritten and Telugu papers read by the AI model

- **Claude is on** (owner's decision, 11 Dec): `.env` has `UFIR_LLM_PROVIDER=claude`, `UFIR_PAID_API_APPROVED=true`, `UFIR_SPEND_LIMIT_USD=2.00`, the owner's key (never shown or logged). Limit reached is visible: red header chip "AI: limit reached · $x of $y · fixed rules answering", red box on the Assistant, fallback note; `/api/system` gives `ai_stopped`, `ai_stop_reason`. Strict tool schemas fixed after a real 400 (too many union-typed parameters): optional parameters are plain types, `strict` only on tools whose every parameter is required, `assistant._checked` turns "2026" into 2026.
- **Handwriting and Telugu** (`ufir/handwriting.py`): `read(data, filename)` sends each page picture (max 3 pages, long side max 2576 px) to the reasoning model through `LLMProvider.read_image` (new; Claude implementation in `llm/claude.py`: same spending guard, usage logged as kind `image`, refusal fallback, readings cached by picture fingerprint + instructions, so a repeat is free and works without internet). Returns the writing line by line in its own script with unsure words, crossings-out, an English version (S/o, R/o, Ltrs, hrs, ID liquor, FJ wash; nothing added), the model's note, and `figures_not_on_paper` (English figures not in the writing; Telugu numerals counted). `text` = English version, so the FIR reader, prefill and case brief work unchanged.
- **API:** `POST /api/documents/read-scan?ai=true` and `POST /api/papers/read?ai=true` (Word/Excel/text never sent). Model off, limit reached or not approved -> 503 "Handwriting and Telugu need the AI model ... the offline reader can still try"; nothing kept. Kept meta gets `how: ai_vision`, `model`, `original_text`; audit entry has the model and the figures not on the paper.
- **Screens:** Read an FIR: box "Handwritten or in Telugu: read with the AI model" (ticked by the handwritten test pictures), "Try the offline reader instead" after a refusal, `AiReadingPanel` (model, figure check, struck out, unsure words, note), the replay shows the writing as on the paper. Case papers: same box; the sample folder's Telugu statement goes to the model when it is on; the full-size view shows the Telugu writing and the checks.
- **Samples (all made up, marked SAMPLE / నమూనా):** `docs/_build/make_telugu_handwritten_fir.py` (drawn in Chrome for correct Telugu, fonts Timmana and Mallanna, OFL, in `docs/_build/fonts/`): 09 Telugu FIR scanned, 10 the same photographed on a desk, with 120 struck out and 150 written; `08 Statement LW3 mediator (handwritten Telugu).jpg` for the Gadarada case folder (now 8 papers). Test pictures 06 to 10 added to `frontend/public/sample-scans/index.json` with `"ai": true`.
- **Real test readings (approved by the owner):** 09 Telugu scan $0.109, 10 Telugu phone photo $0.075, 08 English cursive $0.069, Telugu statement $0.066 (via the screen). All read correctly: every line, the crossing-out, no figure outside the writing. The Telugu FIR fills the form: Burugupudi matched, A1 arrested / A2 to be arrested, 20 L + 150 L, AP 05 BQ 1234, 7-B r/w 8-A. Offline reader on the same Telugu page: nonsense ("m0o a" as an accused). The English handwritten samples use handwriting-style fonts, so the offline reader manages them (99%); the Telugu page is the real showcase. **Total spent on 11 Dec: $0.34 of $2.00** (including the owner's own Assistant tests).
- **Small fixes found on the way:** sections read when the paper writes "Act: A.P. ..." (colon); the old 15-item form takes an entry from the line below its label ("a. Name" / "K. Suresh"); the case brief accepts a bilingual label's gloss ("Recorded on (date) ...") and "(second mediator)". With paper 8 the brief now lists LW3 M. Satyam, his statement on 06-11-2026 10:30, and 2 missing papers (remand report, RC), not 3.
- **Checks:** 91 tests pass (new `tests/test_handwriting.py`, a stand-in model, no network). Headless Chrome on the live server: Telugu FIR read and replayed, case folder of 8 read with the Telugu statement.
- **Docs:** `docs/demo_script.md` steps 2b and 7b++ (New), Q&A "Is this AI?" and "Can it read our handwritten papers?" rewritten; `docs/switching_on_claude.md` cost per page; `docs/u-FIR_presentation_prep.docx` section 9.7 and corrected lines (screenshot `docs/diagrams/08_handwriting_telugu.png`).
- **Owner's own test (16:00):** an AI-generated Telugu/English case diary page (Grok mark) uploaded without the AI box ticked was read by the offline reader as junk. Read by the model ($0.067): correct, and it flagged the raid time 9.30 vs 9.15-10.15. Added: a "Read it again with the AI model" button when the offline reading is below 85% confidence or has Telugu (Read an FIR and per paper in Case papers). Known gap: the automatic fact-picking is tuned to FIR/statement wording; on that page it found only the date ("Accused K. Siva Reddy, S/o ..., occupation: ..." not matched; the 25 L is on a separate line). Total spent: $0.41.
- **Still needs the owner's yes:** sending any real department paper to the model (department permission); raising the limit; any git commit.

## 2026-12-11: review brief, season calendar, patrol planner, "taken out" view, maps kept on the laptop

- **Review-meeting brief** (`ufir/briefing.py`, `ReviewBrief.tsx`; Dashboard button and Reports tab): 8 or 9 lines on the last 90 days from the same counts as Reports, each with where to check it; one forecast line stamped as a forecast; a "Same month last year" line from the season calendar. `GET /api/reports/brief` (audited); `POST /api/reports/brief/ai` rewords with the AI model (409 while offline; never run).
- **Season calendar** (`ufir/seasons.py`, `Seasons.tsx`; Reports tab): cases by calendar month, one figure per year, rows by kind of crime, station or mandal. "Above usual" = at least a quarter above the row's monthly average of the same year and at least 3 cases more; a repeat only when every year agrees. Whole months only. `GET /api/reports/seasons?rows=nature|station|mandal`. On the department data: Public Consumption in June (70, 213); stations Chintalapudi (Jan), Korukonda and Rajamahendravaram North (Jun), Nuzvid (Apr, Jun); ten stations show no repeat. The screen says two years is not a proven season.
- **Patrol planner** (`MapPage.tsx`, forecast mode): teams 3/5/8/10, reach 0/3/5/10 km, greedy placement by forecast covered; three figures (villages, share of forecast, cases of the last 12 months inside). Browser-side arithmetic; nothing saved. Korukonda, 5 teams of 5 km: 79 of 103 villages, 76% of the forecast, 235 of 318 cases.
- **"What if this person is taken out?"** (`ufir/whatif.py`, `Person.tsx`, `GraphView.tsx`): removes the person from the link graph and counts the pieces and who then sits between the most people. Sample data only (404 on department accounts). No risk score changes.
- **Maps without internet** (`ufir/tiles.py`, `GET /api/tiles/{z}/{x}/{y}.png`): map squares served from `data/cache/tiles`; fetched once from OpenStreetMap when missing; enlarged from a wider kept square when there is no internet. `python -m ufir.tiles` keeps the squares that hold villages (912 kept, 18 MB; `--count` only counts). Both maps use it.
- **Start files** (repo root): `start_rehearsal.bat` runs on a fresh copy (`data/ufir.backup-rehearsal.db`), `start_demo.bat` on the demo database. Next crime number at Korukonda: 5080 (5076 is an unfinished draft; 5077 to 5079 final, from testing).
- **Checks:** 82 tests pass (new `tests/test_review_tools.py`). Headless Chrome: brief, season calendar (head office and SHO), planner, "taken out", maps. Tile cache checked with the internet cut off (kept / enlarged / none outside the area). `/api/audit/verify` ok.
- **Docs:** `docs/demo_script.md` (steps marked New, timings, 5080), `docs/u-FIR_presentation_prep.docx` Part 9 (built by `docs/_build/build_prep.py`), opening slide `docs/diagrams/00_what_your_register_told_us.*`. Originals of changed files: `docs/_build/backup_2026-12-11_before_wow/` and `..._before_seasons/`.
- **Not built, on purpose:** a time-saved calculator (no measured minutes) and a mock digital signature (a pretend "signed" entry does not belong in the audit trail).
- **Still needs the owner's yes:** a real AI run (paid Claude capped at $1, or installing a free local model); any git commit.

## 2026-12-10 (night): live scan view, live brief

- **Read an FIR:** five made-up test pictures (`ufir/synth/sample_scan.py --tests` -> `frontend/public/sample-scans/` and `Sample scans/`: clean, tilted photocopy, phone photo on a desk, second case Kotikesavaram NDPL 4.32 L auto AP 05 TB 4521 s.34(a) Excise Act, scanned PDF). The picture shows at once with a moving scan line; when the reader returns, the reading is replayed (`components/LiveScan.tsx`): a box per line at its place, amber below 80% confidence, transcript beside it, "Found so far" items appearing as their lines are reached; Skip button; respects reduced motion. Results below appear after the replay.
- **Case papers:** thumbnails of every paper (waiting / reading / kind); the paper being read shown large with the same replay (PDF pages drawn by the server, Word/Excel as a page of text); "Brief so far" from `POST /api/papers/brief` with `partial: true` after each paper (not audited; each paper's reading is); full brief when all are in (audited). Paper numbers in the brief and the paper list open a full-size view with the lines marked.
- **Server:** `scan.read` returns `layout` (per page, lines with box as page fractions; `_group`, `_pdf_lines`, `layout_of`); `papers/read` returns it; `GET /api/scans/{id}/page/{n}` (PDF page as PNG, same access rule as the file). `scan.tidy` puts back spaces the reader drops on photos ("FIRSTINFORMATIONREPORT", "7-Br/w", "Date05-11-2026"); with it the phone photo is read as the official format and the sections are found.
- **Checks:** 76 tests pass (new `tests/test_live_scan.py`). Browser check on a data copy (`scratchpad/pw/t17.mjs`, `t18.mjs`): phone photo replay ends about 8 s after the click; PDF about 4 s to first line; second case fills the Register form (Kotikesavaram, NDPL 4.32 L, auto, 34(a)); sample folder read with live brief in about 18 s; brief so far flags 25 L vs 30 L at paper 5; full-size view opens from thumbnails and paper numbers.

## 2026-12-10 (after midnight): case papers -> brief

- **`ufir/papers.py`** + screen **Case papers** (`/papers`, `CasePapers.tsx`): upload a folder or files of one case (images, PDF, .docx, .xlsx, .txt; up to 25). Each is read (`papers.read`: Word/Excel/text directly, else `scan.read`), kept via `scan.keep` with its kind in the meta file, and recognised by heading (FIR, mahazar, arrest memo, statement, chemical examiner's report, property sheet, remand report, RC, case diary, charge sheet). `papers.analyse` reads them together: summary paragraph, facts with paper numbers, people (accused A1/A2 with arrest status, complainant, mediators, witnesses), seizures paper by paper with differences, vehicles, lab findings, timeline, papers a charge sheet needs, next steps. All fixed rules; label "Put together by fixed rules (no AI)". `ai_brief` (AI model, off; 409 while offline) with `unsupported_figures` against the papers.
- **API:** `POST /api/papers/read`, `POST /api/papers/brief` (`ai` flag), `POST /api/papers/prefill` (form from the FIR among the papers, `scan_ids` = all), `GET /api/cases/{id}/papers-brief`. `CaseIn.scan_ids` attaches every paper on save. Case page tabs show "<kind> · <file>" and a "Brief from the papers" button.
- **Sample folder** (`ufir/synth/sample_bundle.py`): 7 made-up papers of the Gadarada case in `Sample case folder/` (for Choose a folder) and `frontend/public/sample-case/` (for the button). Planted for the demo: LW2's statement says 25 L (others 30 L); LW3 has no statement; no remand report; no RC. The brief finds exactly these.
- **Checks:** 72 tests pass (new `tests/test_papers.py`). Browser check on a data copy (`scratchpad/pw/t16.mjs`): folder read and briefed in about 6 s; case started, saved with all 7 papers, brief reopened from the case.

## 2026-12-10 (late night): scanned papers, report charts, forecast map, kind of crime to expect

- **Scanned paper → case** (`ufir/scan.py`): offline OCR (RapidOCR PP-OCRv6 small on ONNX Runtime; PyMuPDF for PDFs: text layer, else OCR at 200 dpi, max 10 pages; 15 MB limit). `POST /api/documents/read-scan` reads and keeps the file as `data/scans/<sha256>.<ext>` + `.json`; `POST /api/documents/prefill` fills a `CaseIn` (station, dates, village, sections, accused with arrested/escaped, seizures, vehicle, complainant, facts; "Sample"+"made-up" on the paper marks the case sample) and lists what to check. `CaseIn.scan_id` attaches the scan as a `Document(doc_type="scan")`; the extraction pipeline skips scans; `GET /api/scans/{id}` only for its uploader or readers of a case it is attached to. Screens: Read an FIR → "Use a sample scan" / upload → "Start a case from this" → Register form with a yellow "check every field" box → case page tab "Scanned paper" with "Open the original scan". Sample paper: `frontend/public/sample-scan.jpg` from `ufir/synth/sample_scan.py`. OCR gives "Al" for "A1"; the arrest reading allows for it. Printed English only; no handwriting or Telugu; no real department paper tried.
- **Report charts** (`Reports.tsx` `ReportChart`): above the table; months/years as columns, other groupings as top-12 bars; a menu picks cases, litres, kg, accused, still to be arrested, vehicles.
- **Forecast map** (`MapPage.tsx`): "Cases so far" / "Next month's forecast"; forecast mode colours villages by band (High/Medium/Low, said in words too), popup with chance, kind to expect and link; side list. `/api/villages` limit raised to 3000 (1,300 department villages); map uses canvas.
- **Kind of crime to expect** (`ufir/kinds.py`, `ufir kinds`, also run by `ufir dept`; `data/eval/dept_kinds.json`): village's last 12 months, else its earlier cases, else its mandal. Backtest on 795 cases Jul-Oct 2026: first choice right **54.6%** vs 36.7% for the simple rule (most common kind overall); in first two 74.0% vs 69.6%. Shown on the village list, village page, map, Evaluation (section 4) and in the Assistant (village answer and forecast list). Forecast figures unchanged.
- **Checks:** 67 tests pass (new `tests/test_scan_kinds.py`). Browser check on a copy of the data folder and database (`scratchpad/pw/t14.mjs`, `t15.mjs`): scan read at 99% confidence, form filled (Gadarada, 7-B r/w 8-A, A1 arrested/A2 to be arrested, 30 L + 200 L, AP 05 CD 6789), case saved with the scan tab and the original opening; charts, forecast map, kind-of-crime panels and chat answers as above. `ufir kinds` was run on the demo database (one audit entry, like `ufir dept`). New dependencies in `pyproject.toml`: rapidocr, onnxruntime, pymupdf, pillow, python-multipart.

## 2026-12-10 (night): Assistant for any case or section; Claude ready to switch on

- **Assistant:** new `ufir/chat_tools.py` (read-only look-ups) and a rewritten `assistant.py`. Fixed rules answer: one case by crime number (`3374/2025`, `EG-PS02/3374/2025`), a section explained (title, penalty, official link, cases charged, legal-cell caution), counts and breakdowns by station/district/mandal/village/section/Act/kind of crime/period, two periods compared, arrests pending (optionally over N days), village profile with forecast, latest cases. Ambiguous places ask back; unknown places are refused rather than answered with the total. Section spelling follows the register: `8B`/`8 (B)` = 8-B, `8(b)` = clause, `8b` asks.
- **Honest labelling:** every reply shows "Answered by fixed rules (no AI)" or "Answered by AI model …", the steps taken, and a note if the model failed and rules answered. Example buttons match the data set and role. Header chip: "AI: off (fixed rules)", or model and spend when on.
- **Claude ready, not run:** same look-ups exposed as strict tools; `UFIR_SPEND_LIMIT_USD` hard stop checked before every call; key read from `.env`; `ufir ai-status`; `/api/system` reports spend. No paid call made.
- **Own-layout warning:** Special Report and Arrest Card show an orange "Layout not yet the department's" box on screen and a bordered shaded box at the top of the Word file.
- **Docs:** new `docs/switching_on_claude.md`; demo script rewritten as a timed 10-minute run with an Assistant part, the Evaluation page and answers for signing, AI status and the 2,366 vs 2,369.07 total; briefing questions now lead with signature method, cloud-AI permission, missing formats, BNSS.
- **Checks:** 62 tests pass (new: chat answers on the fixture, strict tool schemas, a stand-in model answering and falling back, spending limit). Browser check on a copy of the database (`scratchpad/pw/t13.mjs`): 15 questions as SHO Korukonda and head office gave the figures in the demo script; warning box seen on screen and in the Word file.

## 2026-12-10 (evening): outside review checked; four quick fixes

An outside documentation review (`uFIR_Hackathon_Review_and_Improvement_Plan`) was checked against the code. Much of it was written from older documents (it still calls four formats provisional). Acted on:

- **Signing:** the transcript (00:10:32) says "no manual typing, there is no manual signing"; the prototype prints for hand signature. Now stated in the walkthrough, brief, requirements table, demo script ("If asked") and the first six briefing questions.
- **Crime number under simultaneous saves:** `register.next_crime_no` writes the station row to itself first, so the save holds SQLite's write lock until commit and a second save waits and reads the number just used. Before the fix the unique rule on `cases.crime_key` prevented duplicates but the second save failed with an IntegrityError. New test saves eight cases at the same instant (58 tests pass). For PostgreSQL the equivalent is `SELECT ... FOR UPDATE` on the station row.
- **Redraft:** the Redraft and AI buttons ask first when the paper was corrected by an officer or has unsaved edits (`CaseFile.tsx` `redraft`). The corrected version stays in the drafts table.
- **Wording:** "likely organisers" removed from the documents (the screen already said "who connects the group"); the audit trail is described as detecting, not preventing, a change.

Left for later, in the reviewer's order of usefulness: a station "work waiting" list (lab report / charge sheet pending), correction of a finalised FIR by a recorded amendment, more assistant question types (pending over 30 days, month against month), a data-quality screen. Pilot-stage items (sign-on, encryption, PostgreSQL, load test, integrations) are unchanged.

## 2026-12-10 (later): four gaps closed after the seven-format build

- **Special Report and Arrest Card** (`forms.py`: `draft_special_report`, `draft_arrest_card`, `OWN_LAYOUT`): no department format was sent, so both are in u-FIR's own layout, with a bracketed note at the top and a note on the screen. In the pack: special report for every case, arrest card for each arrested accused.
- **Word files** (`wordfile.py`, python-docx): `GET /api/drafts/{id}/word` and `GET /api/reports/destruction/word`. Paper size and font per document are taken from the department's files; form rows and the statement become ruled tables; `RULE` becomes a page break. Not pixel copies (no seal, our column widths). "Word file" button beside Print.
- **AI drafting of the account** (`casefile.ai_narrative`, `generate_draft(..., ai=True)`): charge sheet and case diary only; the model gets the case's entry as JSON; figures not in the entry are printed as "[CHECK: ...]"; the paragraph is marked AI-drafted; audited. Offline the API answers 409 with a plain message and the button is greyed out. **Never run with a real model** (tested with a fake provider only).
- **Sample drawn** (`register.record_sample_drawn`, `PUT /api/cases/{id}/sample-drawn`): the SHO types ml per case on the destruction tab; stored in `case.extra["sample_drawn"]` with who and when; audited; the statement fills in and totals when every row has a figure. Needs `register_case`, so the Commissioner's office gets 403.
- **Checks:** 57 tests pass. Browser check on a copy of the database (`scratchpad/pw/t11.mjs`): samples 180 and 375 ml filled the statement and one was cleared again; Word files downloaded for FIR, special report, arrest card and destruction proposal; pack for the owner's draft case (5076, one arrest) produced 8 papers; AI button disabled. The demo database was not written to. Server restarted on port 8000.
- **Docs updated:** walkthrough (B3, B5a, B5b, C5a, J, K; crime number in the demo steps is now 5077), requirements_vs_implementation, brief (step 8b), briefing_questions, demo_script (steps 5a, 5b, 11a), README, `u-FIR_given_and_done.docx`.
- **Still needs the owner's yes:** a real AI run (paid Claude test capped at $1, or installing the free local model); any git commit.

## 2026-12-10: second set of department formats built in (`DatSets/u-FIR Formats.zip`, seven Word files)

- **Formats received:** typed FIR form ("Under Section 173 BNSS-2023"), Case Diary Part I, remand report, letter of advice, charge sheet, destruction proposal, vehicle confiscation proposal. No format for the "Arrest Card" (probably the "risk card" heard in the call) or the "Special Report", both listed as enclosures in the remand report.
- **`backend/ufir/forms.py`:** every draft is now a department format filled by fixed rules; no provisional layouts, no language-model rewriting. `FORM_KINDS` = `fir`, `case_diary`, `notice_35_3`, `arrest_grounds`, `arrest_intimation`, `remand_report`, `lab_letter`, `vehicle_confiscation`, `chargesheet`. `destruction_proposal()` builds the per-period proposal.
- **Choices made, each printed as a note in square brackets:** BNSS 48(1) / 35(3) in place of the formats' Cr.P.C. 50(A) / 41(A); left-over "Machilipatnam" and the 2019 example row are not reproduced; punishment line on the remand report left blank with the penalty from the checked list shown below; vehicle confiscation under s.13 AP Prohibition Act (s.46 AP Excise Act), marked "confirm".
- **Entry (`register.py`, `RegisterCase.tsx`):** optional boxes for the accused (dob, nationality, religion, caste, qualification, marks, door no., street, locality, village, mandal, district, state, PIN, e-mail), seizure (container, sample ml), vehicle (kind, colour, owner, owner address, value), value of liquor / vehicles, reason for delay, "offence continued up to", witnesses, laboratory, complainant's sex and mobile. Stored in the mention's `extra` and in `case.extra`. Caste and religion are never used in scoring.
- **Pack:** adds the vehicle confiscation proposal when a vehicle was seized. The remand report names only the accused in custody.
- **Reports:** new tab "Destruction proposal" (`GET /api/reports/destruction`), one station, a period and a material. Korukonda, January 2026, illicit liquor: 16 cases, 186 litres. "Sample drawn" is blank for register cases (no such column).
- **Reader (`extract/fir_form.py`):** reads the typed layout as well as the 15-item one. The heading "Under Section 173 BNSS" is no longer read as a charge; a sample bottle is no longer read as a second seizure; "Illicitly Distilled - Liquor" is recognised as ID liquor.
- **Checks:** 53 tests pass. Browser check on a copy of the database: nine case documents for a sample case, extra particulars printed and restored on edit, destruction proposal, "Read an FIR" on the new layout. All six case-level drafts also generate for department rows. The demo database was not written to.
- **Note:** the demo database still holds one draft case the owner made on 9 Dec (Korukonda 5076/2026). Its stored drafts are in the old layout until "Generate FIR and all documents" is pressed. The next new case at Korukonda will be 5077.
- **Docs updated:** `docs/walkthrough.md`, `docs/requirements_vs_implementation.md`, `docs/u-FIR_brief_and_details.md` (step 8a), `docs/briefing_questions.md` (section 5), `docs/demo_script.md` (step 11a), `docs/u-FIR_given_and_done.docx`, `README.md`.
- **Still needs the owner's yes:** the paid AI test run (asked, capped at $1, no answer yet); any git commit.

## 2026-12-09: department test data loaded; the orientation-call priorities are built

- **Two data sets, never mixed.** `dataset` column (`dept` | `sample`) on districts, stations, users and cases; every query goes through `auth.case_scope`. The department's 5,098 cases load with `ufir dept` (source found in `DatSets/`, git-ignored). Sample data is unchanged.
- **Load check:** 5,098 rows = 5,098 cases; per-station counts, litres, kg and vehicles match the sheet. The sheet's own "Total" for the numbers column (2,366) differs from the sum of its rows (2,369.07): raise with the department.
- **Built (backend + screens):** Register a case (auto crime number, charge suggestions from the register, edit, finalise/lock); one-click document pack (FIR, grounds of arrest, arrest intimation, notice, remand report, lab letter, case diary; charge sheet separately); Reports (counts by station/Act/section/kind/period/mandal/village, CSV, pending arrests, follow-up); follow-up events on a case; Villages & forecast; village profile; Evaluation page for the department data; assistant answers "how many cases under section X (at station Y)" with the same number as Reports.
- **Results on the department data:** section suggestions 86.1% first / 98.2% top-3 on 837 cases (Jul-Oct 2026); forecast top-10% villages 43.3% (3.8x chance, AUC 0.80) vs simple rule 37.3%, but the simple rule matches or beats it for the top 20 villages. Stated openly on the Evaluation page.
- **Provisional (as on 9 Dec; replaced on 10 Dec, see above):** remand report, lab letter and charge sheet layouts.
- **Agreed rules for made-up data:** label it "Sample"; keep it out of the department's counts; never fill blanks in the department's rows; never mix it into results; do not try to identify the masked accused.
- **Checks (9 Dec):** 48 tests passed. Browser click-through of the full journey (44 checks) passes, run against a copy of the database so the demo database has no test cases in it.
- **Accounts:** department data `sho_eg02`, `pc_eg02`, `dpeo_eg`, `commissioner_dept` (plus one SHO and constable per station); sample data `sho_skl01`, `pc_skl01`, `dpeo_skl`, `commissioner`.
- **Docs updated:** `docs/requirements_vs_implementation.md`, `docs/demo_script.md`, `docs/u-FIR_brief_and_details.md` (section 2.3a), `docs/briefing_questions.md` (section 0), `README.md`.
- **Backup:** `data/ufir.backup-before-dept.db` is the database before the department data was loaded (git-ignored).
- **Still needs the owner's yes:** the paid AI test run; any git commit.

## Hackathon status

- Application submitted 30 Oct 2026, reference `APP_FEA97546A681AB6A`. **Shortlisted.**
- The owner has a briefing in the week of 23 Nov. Questions to ask: `docs/briefing_questions.md`. Demo click path: `docs/demo_script.md`.
- For now the work stays local (laptop, offline mode). What data the department provides is not yet known.
- 17 Nov check: 27 tests pass; every demo screen verified through the API as all four roles. Fixed the offline assistant so "Repeat offenders in Tarlakota village?" works, and so it understands common Telugu questions (it still replies in English offline).
- 17 Nov, browser check: sign-in was broken in the built app (clicking a demo officer did nothing); fixed in `frontend/src/auth.tsx`. Whole rows in the case, search, risk and dashboard lists now open the record. A 19-step click-through in Chrome passes for all four roles.
- Plain-language check sheet of what was asked vs what is built: `docs/requirements_vs_implementation.md`.
- **2026-12-08: department test data found in `DatSets/`** (loaded on 2026-12-09, see the top of this file). `Datasets for u-FIR (1).zip` = `TESTDATA.xlsx` (5,098 register rows, 14 stations, East Godavari + Eluru, Jan 2025 to Oct 2026, accused masked as "Test Accused-N", lat/long on every row, no father's name/age/phone, no documents) + 3 Acts + 5 G.O.s on shop/bar licence rules. Profiled in `docs/u-FIR_brief_and_details.md` section 2.1a. Earlier docs saying "no case records given" are out of date.
- Orientation meeting of 2026-11-19 (transcript: `docs/orientation_meeting_transcript.txt`): the Deputy Commissioner's priorities are (1) SHO enters a case and the portal generates the FIR and the other court documents, (2) a database with exact counts by station/section/period for review meetings, (3) village profile and "where to concentrate force next month", (4) AI charge sheet later. Web only, no mobile app; handwritten records not needed for the demo; demo about two weeks after the data was shared, schedule to be announced; contact is Inspector Venu Madhav.
- One-page brief plus step-by-step detail (requirement, what was done, method, data, result, limits): `docs/u-FIR_brief_and_details.md` (written 2026-12-04).
- **4 Dec: department formats received** (`FIR Format.zip`: blank FIR form as two images; blank Word forms for BNSS s.35(3) notice, s.47(1) grounds of arrest, s.48(1) arrest intimation). They are layouts, not case records, so no accuracy figure changed. Built from them:
  - `backend/ufir/forms.py`: drafts in the four official formats. Draft kinds `fir`, `notice_35_3`, `arrest_grounds`, `arrest_intimation`; the last three are stored per accused as `kind/A<n>`. Official drafts are never rewritten by a language model.
  - `backend/ufir/extract/fir_form.py`: reads an FIR typed into the 15-item form and reports blank items. `rules.extract` calls it; none of the 1,497 existing documents match the form, so stored extraction is unchanged.
  - `POST /api/documents/read-fir` and the "Read an FIR" screen (`frontend/src/pages/ReadFir.tsx`): paste an FIR, see what was read. Nothing is saved.
  - Catalogue is now 130 sections: added BNSS ss.35, 47, 48 and AP Prohibition Act ss.22, 23, read from India Code. The submitted proposal still says 125.
  - Vehicle reader no longer takes "or 14" for a number plate (0 of 1,497 documents affected).
  - Tests: 36 passing. Browser check of the new drafts and reader passes.
  - Not done: `ufir all` was not re-run (not needed). Charge sheet and case diary formats not yet supplied.
- The proposal stays as submitted. The scripts that generated the Word doc were lost with the temp folder, so any future edit goes directly into the .docx.

## Where things stand

The prototype is built and works end to end in **offline mode** (free; no AI model calls).
No paid API call has been made.

| Plan milestone | Status |
|---|---|
| M0 Foundation (config, switchable LLM layer, spending guard, cache, DB, roles, audit log) | Done |
| M1 Reference data + synthetic world | Done. 130 verified sections (125 at submission); 3 districts / 36 mandals / 252 real villages; 8,433 cases; 1,497 documents |
| M2 Ingest + extraction (rules engine; LLM engine coded) | Done (rules). LLM path untested: needs approval |
| M3 Entity resolution + review queue | Done (own probabilistic matcher; Splink dropped, as the plan allowed) |
| M4 Search, summaries, networks | Done. Semantic (embedding) search **not** built: keyword + Telugu-aware name search instead |
| M5 Legal suggestions + drafts | Done (template drafts; Opus versions untested) |
| M6 Risk models + hotspots | Done |
| M7 Assistant | Done (offline intent mode; Opus tool-use mode untested) |
| M8 Evaluation page, polish | Done |
| M8 Proposal | **Done (30 Oct), in the Allegiant format:** `docs/u-FIR_Proposal_Allegiant.docx` (22 pages, editable, Allegiant letterhead, applicant Ram K) plus a PDF copy `docs/u-FIR_Proposal_Allegiant.pdf` (2.2 MB, under the 4 MB limit). 6 flowcharts in `docs/proposal/flowcharts/` (PNG + editable SVG). Earlier version: `docs/u-FIR_Proposal.pdf` |
| Department data (9 Dec): load, register a case, document pack, reports, follow-up, village profile, forecast | Done. All documents in the department's formats since 10 Dec |
| Tests | 53 passing (`cd backend && .venv\Scripts\python -m pytest -q`) |
| Git | Repo initialised, **nothing committed yet** (waiting for the owner's OK) |

## Measured results (synthetic data, rule extractor)

| Component | Result |
|---|---|
| Extraction | People P 100% / R 98.6%; seizures 98.3%; vehicles 100%; sections P 100% / R 95% |
| Same person across records | Link precision 98.5%, recall 94.5%; repeat offenders found 97.1% |
| Networks | 24 / 24 hidden networks recovered; 33 flagged |
| Section suggestions | Top-1 charged 92.4%; all charged sections in top 3: 99% |
| Person risk | Top-5% list 93.1% correct; AUC 0.89; 3.6× random |
| Outlet risk | Top-5% list 63%; AUC 0.74; 2.8× random |
| Village risk | Top-5% list 87%; AUC 0.70; 2.1× random |

These numbers flatter real performance. The data is synthetic, and the rule extractor is tuned to its templates. The Evaluation page says so too.

## Open decisions (owner)

1. **Paid test run.** The owner switches Claude on themselves (decided 10 Dec). Steps, cost and test questions: `docs/switching_on_claude.md`. API use is billed on a Claude Console account, not by the Max plan. A hard stop at `UFIR_SPEND_LIMIT_USD` (default $1.00) refuses further calls; `ufir ai-status` shows readiness and spend without calling the API.
   - To do it: put `ANTHROPIC_API_KEY` in `.env`, then set `UFIR_LLM_PROVIDER=claude` and `UFIR_PAID_API_APPROVED=true` for that run only, and back to `false` afterwards.
   - Rule: never make a paid call without an explicit "yes" for that specific run.
2. **Commit to git?** Nothing is committed yet.
3. **Proposal.** Done as a Word document in the owner's earlier proposal format (Allegiant IT Export Services letterhead, same 10 sections plus "Working Prototype & Measured Results" and "Expected Impact"). The owner edits it in Word and saves as PDF for upload (deadline 30 Oct 2026, 16:53 IST). If headings change, right-click the Table of Contents → Update Field.

## Next steps (suggested order)

1. If approved, run the paid test. Compare AI extraction with the rule extraction on the evaluation page, especially Telugu and mixed documents, and fix anything the live run exposes.
2. Get from the department: its own "Arrest Card" and "Special Report" formats (ours are a stand-in); a decision on Cr.P.C. vs BNSS citations in the remand report and charge sheet; the list of review-meeting queries.
3. After the briefing, adapt the prototype to the answers (hosting, AI model rules, how accuracy is measured).
3. Optional extras:
   - semantic search (BGE-M3)
   - a local-model demo (needs Ollama installed, with the owner's OK)
   - Telugu strings reviewed by a native speaker

## How to run

```bash
cd backend
.venv\Scripts\ufir all                                  # rebuild sample data + models + eval, then load the department data
.venv\Scripts\ufir dept                                 # reload only the department data, forecast and sections backtest
.venv\Scripts\uvicorn ufir.api:app --port 8000          # app + API at http://127.0.0.1:8000
# Frontend dev mode: cd frontend && npm run dev (port 5173). After UI changes: npm run build
```

Demo login: "Department test data → SHO, Korukonda" (`sho_eg02`), or "Sample data → SHO, Palasa" (`sho_skl01`).
A server started in the earlier session may still be running on port 8000; stop it before starting a new one.

## Key facts and gotchas

- **Hackathon:** AP Prohibition & Excise Dept, "AI-Enabled Unified FIR (u-FIR)".
  - Dates: application deadline 30 Oct 2026, 16:53 IST; shortlist 3 Nov; presentation 13 Nov; winners 16 Nov.
  - Prizes: ₹5 lakh, ₹3 lakh, ₹2 lakh.
  - Full details are in the plan file `~/.claude/plans/the-folder-has-text-hazy-lerdorf.md`.
- **Machine:** Python 3.14 (all wheels work), Node 25, no Docker or Postgres (SQLite used), RTX 3050 6 GB.
- **Anthropic SDK 2.0 is installed.** `messages.parse(output_format=..., output_config=...)` works. Opus calls use `client.beta.messages.*` with `fallbacks="default"`.
- **Git Bash:** prefix commands that pass `/paths` as arguments with `MSYS_NO_PATHCONV=1`.
- **Chrome:** `scrollIntoView` now returns a Promise. Never return it from a `useEffect`.
- **Data on disk:**
  - The answer key (`data/synthetic/answer_key/`) is read **only** by `ufir/evals`.
  - Generated data, the cache and the DB are gitignored and rebuilt by `ufir all`.
- **Legal reference:** `data/reference/sections.json` lists the questions that remain open. The most notable is the "notified quantity" for AP Excise Act s.34(a) penalty tiers.
- **Map tiles:** OpenStreetMap, which needs internet and an attribution (ODbL).

## Where to look

- `README.md`: overview, architecture, module map, AI modes.
- `backend/ufir/`: pipeline and API (`cli.py` lists every command).
- `frontend/src/pages/`: one file per screen.
- `data/eval/report.json`: the latest metrics.

## 2026-12-11 (evening): new look for the sign-in page and the inner pages

- Sign-in page rebuilt to the owner's design: AP emblem (file supplied by the owner), u-FIR logo, four feature tiles, drawn landscape, two tinted data-set sections with role cards. Fits one screen at every size checked (1920x960 down to 1280x600); "Choose another station or role" opens a window with all accounts. New public page /help ("Help & Guide").
- Inner pages: white top bar (emblem, station, language, night mode, account menu with sign-out) and navy side menu with the same menu items as before. Dashboard laid out as in the owner's reference: four KPI cards, quick actions, cases per month, hotspots, trend by kind of crime, recent cases, cases by offence, case trend (6/12/24/all months). All figures are the existing real calculations; one addition on the server: property seized (litres of liquor, FJ wash, kg ganja) summed from the register's seizure entries.
- Charts restyled for every page (Chart/Table switch, whole-number axes). Night mode kept.
- Backups: _backup/login_before_redesign_2026-12-11/ and _backup/inner_pages_before_redesign_2026-12-11/. Tests: 91 passed.
