# u-FIR — AI-Enabled Unified First Information Report (prototype)

A working prototype for the **AP Prohibition & Excise Department** hackathon challenge (AI Living Labs). A Station
House Officer enters a case once; the FIR, the other court documents, the review-meeting counts and the crime patterns
all come from that entry. It also turns free-text case records into searchable, linked intelligence.

| What it does | Where to see it |
|---|---|
| Registers a case: entry form, automatic crime number, section suggestions from earlier practice, edit, then finalise and lock the FIR. | Register a case |
| Prepares the FIR and the documents that go with it in one click: grounds of arrest, arrest intimation, notice to appear, remand report, letter to the Chemical Examiner, case diary; charge sheet later. | Case file → *Documents* |
| Counts for review meetings by station, Act, section, kind of crime, period, mandal or village, with CSV download; list of accused still to be arrested. | Reports |
| Records what happens after registration: later arrests, charge sheet, confiscation, auction. | Case file → *After registration* |
| Village profile and a forecast of the villages most likely to see a case next month, with reasons. | Villages & forecast |
| Reads FIRs, case diaries and charge sheets in English, Telugu or a mix, and extracts accused, seizures, vehicles and sections. Every value is linked to its exact place in the original text. | Case file → *Original documents* |
| Recognises the same person across records despite spelling, initials, word order and script ("Kolla Venkata Ramana" = "K. V. Ramana" = "కొల్ల వెంకట రమణ"). | Person page → *Same person, written differently* |
| Detects repeat offenders and criminal networks through co-accused, shared vehicles and shared phones. | Networks, Person → *Connections* |
| Suggests legal sections from a **verified** catalogue (India Code + AP Gazette), with earlier charging practice as evidence. Flags inconsistent practice between stations. | Case file → *Suggested sections* |
| Summarises cases and drafts charge sheets and case diaries; officer edits are recorded. | Case file → *Summary*, *Drafts* |
| Hotspot map with emerging villages, plus three backtested risk models (people, licensed outlets, villages) that explain their reasons. | Hotspot map, Risk |
| Role-aware assistant that only sees what the officer may see. | Assistant |
| Tamper-evident audit trail of every AI output and officer decision. | Audit trail |
| Measured accuracy for every component. | Evaluation |

> **Data: two sets, side by side, never mixed.** Every account works in one of them.
>
> - **Department test data** (`dept`): the department's own test register, 5,098 cases from 14 stations in East
>   Godavari and Eluru (Jan 2025 to Oct 2026), loaded as given by `ufir dept`. Names of accused are masked by the
>   department, so repeat offenders, networks and person risk are not available on it. The source files live in
>   `DatSets/` and are git-ignored.
> - **Sample data** (`sample`): synthetic people and cases from a seeded simulation (`ufir synth`), used to show what
>   the test data cannot. Villages are real (OpenStreetMap).
>
> Legal sections are verified against official texts. A case entered with "Fill a sample case" is marked *Sample* on
> every screen and document and is never counted with the department's register.

## Quick start (Windows, Python 3.12+, Node 20+)

```bash
# 1. Backend
cd backend
python -m venv .venv
.venv\Scripts\pip install -e ".[dev]"
.venv\Scripts\ufir all          # sample data: synth -> ingest -> extract -> resolve -> analyze -> eval (~2 min, free)
                                 # then loads the department's test data if it is found in DatSets/
.venv\Scripts\ufir dept         # reload only the department's test data, its forecast, sections and kind-of-crime backtests
.venv\Scripts\ufir kinds        # rebuild only the kind of crime to expect per village (and its backtest)

# 2. Frontend (production build, served by the API)
cd ..\frontend
npm install
npm run build

# 3. Run
cd ..\backend
.venv\Scripts\uvicorn ufir.api:app --port 8000
# open http://127.0.0.1:8000  ->  "Department test data" -> SHO, Korukonda   (or "Sample data" -> SHO, Palasa)
```

For frontend development, run `npm run dev` in `frontend/` (port 5173, proxies `/api` to port 8000).

### Demo accounts (role decides what you see)

| Account | Role | Can see / do |
|---|---|---|
| `sho_skl01` | Station House Officer, Palasa | Own station; accepts sections, edits drafts, sees risk |
| `pc_skl01` | Constable, Palasa | Own station; phones masked; no risk scores |
| `dpeo_skl` | District officer, Srikakulam | Whole district; resolves identity matches |
| `commissioner` | Commissioner's office | All districts; audit trail |

The four above are the sample-data accounts. The department-test-data accounts follow the same roles:
`sho_eg02` / `pc_eg02` (Korukonda), `dpeo_eg` (East Godavari), `commissioner_dept` (both districts), and one SHO and one
constable for each of the 14 stations (`sho_eg01`..`07`, `sho_elr01`..`07`, `pc_...`). Station House Officers and
district officers can register cases; constables cannot.

## AI models: offline by default, with a spending guard

| `UFIR_LLM_PROVIDER` | What runs | Cost |
|---|---|---|
| `offline` (default) | Rule-based extraction, template summaries and drafts, rule-based assistant | Free |
| `claude` | Claude Haiku 5.5 for bulk extraction (Batch API), Claude Opus 5.5 for reasoning, summaries, drafts and the assistant | Paid, needs approval |
| `local` | Any self-hosted model behind an OpenAI-compatible endpoint (Ollama now, vLLM for an on-prem pilot) | Hardware only |

**Spending guard.** The Claude provider refuses every call unless `.env` contains `UFIR_PAID_API_APPROVED=true`.
Cached responses (`data/cache/llm/`) are reused for free, so an unchanged request is never paid for twice.
Estimate before you run:

```bash
.venv\Scripts\ufir estimate extract
# 1497 calls to claude-haiku-5-5 [batch (50% off)]: ~0.79M input + ~2.1M output tokens ≈ $0.56
```

To enable Claude for one approved run, copy `.env.example` to `.env` and set `UFIR_LLM_PROVIDER=claude`,
`ANTHROPIC_API_KEY=...` and `UFIR_PAID_API_APPROVED=true`. Then run, for example, `ufir extract --engine llm --limit 20`,
and set the approval back to `false`.

## Architecture

```
department records ─▶ ingest (originals stored unchanged, SHA-256)
                        │
                        ├─ register (semi-structured)  ─┐
                        └─ documents (free text, EN/TE) ─┴─▶ extract (rules | LLM, every value linked to source)
                                                              │
                                     resolve: Telugu-aware probabilistic record linkage
                                     (name, father, age→birth year, village, phone, alias; guarded merging; officer review)
                                                              │
               ┌──────────────────────────┬───────────────────┼───────────────────┬────────────────────┐
           networks                 legal sections        risk models          hotspots         summaries/drafts
       (Louvain + centrality)  (verified catalogue +   (LightGBM + SHAP,    (village counts,   (templates | LLM)
                                practice + NDPS tiers)  time-split backtest)  emerging alerts)
               └──────────────────────────┴───────────────────┼───────────────────┴────────────────────┘
                                                              │
                      FastAPI (role scoping on every endpoint and assistant tool) ── hash-chained audit log
                                                              │
                              React app (EN / తెలుగు, mobile, light/dark) · REST API for integration
```

| Module | Purpose |
|---|---|
| `backend/ufir/synth/` | Seeded 5-year simulation: people, networks, outlets, cases, decoy checks; renders messy records and an answer key |
| `backend/ufir/nlp/` | Telugu transliteration, name folding and comparison, parsers (vehicles, phones, quantities, sections, dates) |
| `backend/ufir/extract/` | Rule extractor, LLM extractor (structured output with source quotes), validators, review queue |
| `backend/ufir/resolve/` | Entity resolution engine |
| `backend/ufir/graph.py`, `risk.py`, `legal.py`, `search.py`, `casefile.py`, `assistant.py` | Intelligence services |
| `backend/ufir/chat_tools.py` | Read-only look-ups shared by the Assistant's fixed rules and the AI model: one case by crime number, a section explained, counts, breakdowns, two periods compared, arrests pending, village profile |
| `backend/ufir/dept.py`, `datasets.py` | Loader for the department's test register; the rules that keep the two data sets apart |
| `backend/ufir/register.py` | Case entry, crime number, charge suggestions, finalise/lock, document pack, follow-up events |
| `backend/ufir/forms.py` | Drafts in the department's formats: FIR, BNSS notices, Case Diary Part I, remand report, letter of advice, charge sheet, vehicle confiscation proposal, destruction proposal |
| `backend/ufir/wordfile.py` | Turns a draft into a Word file on the department's paper size and font |
| `backend/ufir/reports.py` | Review-meeting counts, pending arrests, follow-up, destruction proposal, village profile |
| `backend/ufir/forecast.py` | Next-month village forecast on the department's data, with a backtest against a simple rule |
| `backend/ufir/kinds.py` | Kind of crime to expect per village next month (village's last 12 months, else earlier cases, else mandal), backtested against the most common kind overall |
| `backend/ufir/papers.py` | All the papers of one case (scans, PDFs, Word, Excel, text) read and recognised, then read together into a brief: facts with their papers, who is who, timeline, chemical examiner's findings, disagreements between papers, papers a charge sheet still needs; `ai_brief` (off unless approved) with figures checked against the papers. Sample folder: `ufir/synth/sample_bundle.py` -> `Sample case folder/` and `frontend/public/sample-case/` |
| `backend/ufir/scan.py` | Offline reading of scanned or photographed typed papers and PDFs (RapidOCR on ONNX Runtime, PyMuPDF), with where each line sits on the page for the live view, kept by SHA-256 in `data/scans/`, and filling the Register form from the text for the officer to check. Test pictures: `python -m ufir.synth.sample_scan --tests ../frontend/public/sample-scans` (copies in `Sample scans/`) |
| `backend/ufir/llm/` | Provider interface (offline / Claude / local), spending guard, disk cache, cost estimates |
| `backend/ufir/evals/` | Scoring against the answer key (the only code that reads it) |
| `frontend/` | Officer web app |
| `data/reference/` | `sections.json` (130 verified sections, 5 acts) and `gazetteer.json` (3 districts, 36 mandals, 252 villages) |

## Measured results on the department's test data (Evaluation page, department accounts)

| Check | Result |
|---|---|
| Load against the sheet | 5,098 rows = 5,098 cases; every station's count matches; litres, kg and vehicles equal the sheet's "Total" row. The "numbers" column's Total row (2,366) differs from the sum of its rows (2,369.07): an inconsistency inside the sheet. |
| Section suggestions (837 cases, Jul-Oct 2026, built only from earlier cases) | First suggestion was the charge used 86.1% · charge used in top 3: 98.2% |
| Village forecast (trained Jul 2025-Jun 2026, tested Jul-Oct 2026) | Top-10% villages had a case 43.3% (base rate 11.4%, 3.8x chance), AUC 0.80. Simple rule (cases in last 3 months): 37.3%, AUC 0.70, but it does as well or better for the top 20 villages (12.0 vs 10.5 of 20). |
| Kind of crime to expect (795 cases, Jul-Oct 2026, each judged from earlier months only) | First choice right 54.6% (simple rule, most common kind overall: 36.7%) · in first two 74.0% (69.6%) |

Reports are in `data/eval/dept_load.json`, `dept_sections.json`, `dept_forecast.json` and `dept_kinds.json`.

## Measured results (synthetic data, rule extractor; see the Evaluation page, sample accounts)

| Component | Result |
|---|---|
| Extraction (1,497 documents) | People P 100% / R 98.6% · seizures 98.3% / 98.3% · vehicles 100% / 100% · sections 100% / 95% · father/age 100%, residence 99.3% |
| Same person across records (12,876 mentions) | Link precision 98.5%, recall 94.5% · repeat offenders found 97.1%, flagged correctly 98.9% |
| Networks | 24 of 24 hidden networks recovered (mean overlap 0.82); 33 flagged for verification |
| Section suggestions (500 held-out cases) | Top suggestion was charged 92.4% · all charged sections in top 3: 99.0% |
| Person risk (held-out year) | Top-5% list correct 93.1% · AUC 0.89 · 3.6× better than random · accuracy 83.2% (always-no: 76.3%) |
| Outlet risk | Top-5% list correct 63% · AUC 0.74 · 2.8× better than random |
| Village risk | Top-5% list correct 87% · AUC 0.70 · 2.1× better than random |

**Read these honestly.** The data is realistic but synthetic, and the rule extractor is tuned to its writing styles.
Real records will be messier; that is what the LLM extractor is for. The pilot's first task is to repeat this
evaluation on 300+ hand-checked real documents. The pilot target of ">90% accuracy" is reported, but plain accuracy is
misleading when most people never re-offend, so the precision of the top-ranked list and the gain over random selection
are reported alongside it.

## Tests

```bash
cd backend && .venv\Scripts\python -m pytest -q     # 76 tests
```

They cover name matching (Telugu, initials, compounds), parsers, rule extraction (English and Telugu), the spending
guard, audit tamper detection, entity resolution, and role scoping through both the API and the assistant's tools.
`tests/test_dept.py` covers the department-data path with made-up rows in the sheet's layout: loading and the check
against the sheet total, separation of the two data sets, report counts, suggestions, register/edit/finalise/lock, the
document pack, follow-up, sample marking, the forecast, the extra particulars of the December FIR form, the
destruction proposal, the special report and arrest card, the Word files, the sample drawn typed by the officer, and
AI drafting of the account (with a stand-in model). `tests/test_forms.py` covers reading both official FIR forms and the drafts made from them. `tests/test_scan_kinds.py`
covers reading a scanned paper (OCR on the made-up sample), filling the Register form from it, attaching the scan to
the case, who may open a scan, and the kind-of-crime backtest. `tests/test_live_scan.py` covers the live scan view (where each line sits on the page, the test
pictures, PDF pages as pictures, the brief so far not being recorded, and words run together on photos).
`tests/test_papers.py` covers the case-papers brief
on the made-up folder: recognising each paper, the disagreement and missing papers found, Word and Excel reading, who
may use uploaded papers, starting a case that keeps every paper, and the AI brief with a stand-in model.

## Not done yet / next steps

- All drafts follow the department's formats (received 4 and 10 December 2026). Each downloads as a Word file on the
  department's paper size and font with ruled tables (`backend/ufir/wordfile.py`), but not as a pixel copy of its
  files. The "Arrest Card" and "Special Report" named in the remand report format are in u-FIR's own layout and marked
  as such (formats not received). The sample drawn for register cases is typed by the SHO in the destruction proposal
  (`PUT /api/cases/{id}/sample-drawn`). The remand report and charge sheet formats cite Cr.P.C. sections; the drafts print the BNSS
  sections with a note, pending the department's decision.
- Not load-tested (the department expects about 300 users); no digital signing of the FIR.
- **LLM paths are implemented but have not been run live** (spending guard). This includes AI drafting of the account
  paragraph of the charge sheet and case diary (`casefile.ai_narrative`, figures checked against the entry), which is
  tested with a stand-in model only. First approved run: about 20 documents, to
  compare with the rule extractor.
- OCR reads printed English only (about 3-4 s a page on the laptop). Handwriting and Telugu would need another
  reader (e.g. Bhashini) first; no real department paper has been tried yet.
- Semantic (embedding) search is not integrated. Search uses SQLite full-text plus Telugu-aware name matching.
- Pilot hardening: PostgreSQL with row-level security, Keycloak SSO, on-prem model serving (vLLM), State Data Centre
  deployment, CERT-In audit.
- Telugu interface strings and Telugu record templates need review by a native speaker.

## Sources and licences

Villages: © OpenStreetMap contributors (ODbL), cross-checked with Wikidata. Legal texts: India Code (indiacode.gov.in),
AP Gazette amendment Acts (PRS compilation), NDPS quantity notification S.O. 1055(E). Source URLs are listed per section
in `data/reference/sections.json`, along with questions that remain open.
