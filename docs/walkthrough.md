# u-FIR walkthrough: everything, point by point

Updated 10 December 2026, after the department sent its second set of formats ("u-FIR Formats", seven Word files), and after four gaps were closed the same day: the Special Report and Arrest Card, Word files, AI drafting (built, not yet run) and the "sample drawn" column. Written to be read slowly, one point at a time, by someone who is not technical and will present this.

Each topic follows the same pattern:

- what the department asked for,
- what we built,
- how it works,
- the real numbers,
- how to see it on screen,
- what to say,
- what is not done,
- what to ask the department.

---

## Before you start: opening the app

1. The server must be running. To start it, open a terminal and run:
   `cd backend` then `.venv\Scripts\uvicorn ufir.api:app --port 8000`
2. Open **http://127.0.0.1:8000** in the browser. `http://localhost:8000` is the same thing.
3. The sign-in page shows two boxes:
   - **Department test data**: the department's own 5,098 cases. Use this for almost everything.
   - **Sample data**: made-up cases we generated. Used only to show repeat offenders and networks (topic I).
4. Pick an account from the list. There is no password: these are demo accounts. A real system would use the department's own sign-on.

The main accounts:

| Account | Who | Sees |
|---|---|---|
| SHO, Korukonda (`sho_eg02`) | Station House Officer | Korukonda station only (710 cases) |
| Constable, Korukonda (`pc_eg02`) | Constable | Korukonda, read only |
| DPEO, East Godavari (`dpeo_eg`) | District officer | Whole district |
| Commissioner's Office (`commissioner_dept`) | State | Both districts, all 14 stations (5,098 cases) |
| SHO, Palasa (`sho_skl01`) | Sample data only | Made-up cases, for repeat offenders and networks |

---

# A. The FIR portal

**Point A1. What they asked for.**
The Deputy Commissioner put this first in the orientation call (19 November 2026). A station officer detects a case, opens a web page and types the details once. The system gives the case a number and produces the FIR in the department's format. The officer must be able to correct it before it is final.

**Point A2. What we built.**
A screen called **Register a case**. The officer fills six parts on one page:

1. **The case**: the kind of offence and how it was detected.
2. **When and where**: date, time, village, mandal and the place.
3. **The accused**: name, age, address, and whether arrested or still to be arrested. A fold-out called **"More particulars for the FIR form"** holds the extra boxes the department's new FIR form asks for (date of birth, nationality, religion, caste, qualification, identification marks, door number, street, village, mandal, district, state, PIN, e-mail). All are optional.
4. **The property seized**: what and how much (litres, kg), what it was kept in, how many ml were drawn as a sample, any vehicle (number, kind, colour, owner, value), and the value of the property.
5. **The sections of law**: the charges that apply.
6. **The facts and officers**: a short account, who detected and registered it, the court, and the witnesses.

At the bottom is one button: **"Save and generate the FIR and documents"**.

**Point A3. The case number is automatic.**
The officer does not type the crime number. On saving, the system takes the highest number already used at that station this year and adds one. The department's register for Korukonda ends at 5075 for 2026. The demo database also holds one test case, 5076, entered on 9 December, so the next case gets **5077**. No duplicates, no looking up the register. If two officers of a station save at the same moment, the second waits a fraction of a second and gets the following number; this was tested with eight saves at the same instant.

**Point A4. Sections of law are suggested.**
When the officer picks the kind of offence, the system looks at which sections that station used before for the same kind of offence and suggests the most common ones.

- For illicit liquor (ID liquor) at Korukonda it suggests **"7-B r/w 8-B of AP Prohibition Act, 1995"**. That charge was used in **312 of 322** earlier such cases at the station (97%), and in 73% across all stations.
- The officer can accept it with one click, pick another suggestion, or type their own. **The system suggests; the officer decides.**
- **Test:** on 837 recent cases (July–October 2026), each checked only against cases before it, the first suggestion matched the charge actually used in **86.1%**, and the right charge was in the top three in **98.2%**.
- Stations have habits. Chintalapudi charges "7-A r/w 8(e)" for illicit liquor where most stations use "7-B r/w 8-B". The screen points this out, so a "miss" is not always a mistake.

**Point A5. Draft until finalised.**
After saving, the case is a **draft**. The officer can click **"Edit the entry"** as often as needed; the FIR is made again from the corrected entry. When it is right, **"Finalise the FIR"** locks the entry and the FIR, and records who finalised it and when. Every save, edit and finalise goes into the audit trail (topic F).

**Point A6. The FIR comes out in their form.**
The FIR follows the typed FIR form the department sent on 10 December (headed "Under Section 173 BNSS-2023"), line for line: district, station, FIR number and year, date and time; Acts and sections; when the offence happened and was reported; the place, with distance and direction from the station; complainant; a block of particulars for each accused; reasons for delay; property seized, including the sample bottle; value of the property; facts; action taken; signatures. Every line is filled from the one entry.

The first form they sent (4 December, a scanned form with 15 numbered items) carried the same information. u-FIR can still **read** an FIR typed in either layout (the "Read an FIR" screen) and say which parts were left blank.

**Point A7. The FIR heading uses BNSS.**
Our decision (9 December 2026): every case entered in u-FIR is headed **"Under Section 173 BNSS-2023"**, the new law since 1 July 2024. The department's new form, received the next day, uses the same heading, so this is settled. Only the department's old cases from before 1 July 2024 show "Section 154 Cr.P.C.", because that was the law then.

**Point A8. Who can register.**

| Role | Register or edit? | Sees |
|---|---|---|
| SHO | Yes | Own station |
| District officer (DPEO) | Yes | Whole district |
| Constable | No, view only | Own station |
| Commissioner's office | Views all | Both districts |

These limits are enforced by the server, not only hidden on screen. Someone who tries to get around the screen is still refused.

**Point A9. The "Fill a sample case" button.**
One click fills the whole form with a made-up but realistic case, for demos. Such a case is marked **"Sample"** everywhere, is **not counted** in the department's totals (their 5,098 stays 5,098), and is never used to fill gaps or measure accuracy.

**Point A10. Not built yet.**
- **Digital signing.** In the orientation call the department said FIRs would be issued online with "no manual typing, no manual signing". The prototype does not do this yet: the FIR is printed and signed by hand. Adding it needs the department to say which system (Aadhaar e-Sign or a DSC token). Say this plainly if asked; do not let it look as if signing by hand was our choice.
- **Caste and religion.** The department's new FIR form asks for them, so the entry screen now has optional boxes. If left empty they print as blanks. They are never used in any risk score or forecast. Whether officers should type them in is the department's decision.

**Point A11. See it on screen.**
1. Sign in as **SHO, Korukonda**.
2. **Register a case** → **Fill a sample case**.
3. Look at **Sections of law**: the suggestion and how often it was used.
4. **Save and generate the FIR and documents**. Note the crime number (5077).
5. On the case page, open the **FIR**.
6. **Edit the entry**, change the quantity, save. The FIR updates.
7. **Finalise the FIR**. The edit button disappears.

**Point A12. What to say.**
> "The officer enters the case once. The crime number, the suggested sections and the FIR in your format all come from that one entry. Nothing is final until the officer clicks Finalise, and every change is recorded with who did it and when."

**Point A13. What to ask.**
1. Is the crime number counted per station, per district or per state? (We built per station, per year.)
2. In the call you said there would be no manual signing. Which digital signature should the FIR carry (Aadhaar e-Sign, a DSC token, something else), and who signs: the SHO only?

---

# B. The other documents

**Point B1. What they asked for.**
Besides the FIR, a station writes several other papers per case, each typed by hand with the same names, dates and sections copied again and again. The department wants them produced from the one entry.

**Point B2. What we built.**
The same save button produces only the papers that case needs:

| Document | When it is made |
|---|---|
| Special report (our own layout, see B3) | Always |
| FIR | Always |
| Grounds of arrest (s.47(1) BNSS) | One per arrested accused |
| Intimation of arrest to a relative (s.48(1) BNSS) | One per arrested accused |
| Notice to appear (s.35(3) BNSS) | One per accused given notice instead of arrest |
| Arrest card (our own layout, see B3) | One per arrested accused |
| Remand report | If anyone was arrested |
| Letter of advice to the Chemical Examiner | If liquor or ganja was seized |
| Vehicle confiscation proposal | If a vehicle was seized |
| Case diary, Part I | Always |

Example: two people arrested, 20 litres seized on a motorcycle → special report, FIR, 2 grounds, 2 intimations, 2 arrest cards, remand report, letter of advice, vehicle confiscation proposal, case diary = **12 papers from one entry**.

The **charge sheet** comes at the end of an investigation, so it has its own **Generate** button on the case page.

One more paper covers many cases at once, so it lives under **Reports**: the **destruction proposal** (topic C, point C5a).

**Point B3. Which formats are theirs and which are ours.**
**All but two follow the department's own formats.**

- Sent on 4 December: notice to appear (their "Form No.1"), grounds of arrest, intimation of arrest.
- Sent on 10 December ("u-FIR Formats"): the FIR, Case Diary Part I, remand report, letter of advice, charge sheet, vehicle confiscation proposal (five parts: proposal, report, check list, certificate, covering letter) and the destruction proposal (letter, statement of cases, certificate, order).

The wording is theirs. Three things we did on purpose, each visible on the paper as a note in [square brackets] for the officer:

1. **Old law names.** Their remand report cites "50(A) of Cr.PC" and their charge sheet cites "41(A) Cr P C". Those were replaced on 1 July 2024. Our drafts print the BNSS section and say in brackets what their format cited, so the officer can choose.
2. **Left-over text in their files.** Their charge sheet has the station name "Machilipatnam" typed in, and their destruction proposal has an example row from 2019. We print the case's own station and cases instead.
3. **The punishment line on the remand report** is left blank; below it, in brackets, is what u-FIR's checked list of sections says, for the officer to confirm.

**The two that are ours: the Special Report and the Arrest Card.** The department's remand report lists both as enclosures, but no format for either was sent. So that the pack is complete, u-FIR prepares both in **its own layout**:

- **Special report:** the first report of the detection, from the detecting officer to the superior officer: date, time and place, sections, the accused, what was seized and its value, the witnesses, the facts, and the SHO's endorsement that the case was registered.
- **Arrest card:** one per arrested accused: who was arrested, when, where and by whom, the safeguards followed (grounds told, relative informed, medical examination), production before the court, and the person's earlier cases known to u-FIR.

Each says at the top, in brackets, **"Layout by u-FIR. The department's own format for this document has not been received; this layout will be replaced when it is."** The screen says the same. The details are the case's own; only the arrangement on the page is ours.

By default no AI writes these papers. Each is fixed wording with the case's details placed in it. (An optional AI-written paragraph is described in B5b.)

**Point B4. Blanks stay blank.**
Anything the records do not hold prints as **"____"** for the officer to write in: caste, date of birth, exact times if not entered, the medical officer's name, the lab report number, the relative's name. These are legal papers, so **the system never invents a value**.

**Point B5. Editing, and papers added later.**
- Each document opens as text on the case page; the officer can fill blanks or correct wording and save. (The FIR is locked once finalised.)
- **Redraft** writes a paper again from the entry. If an officer has corrected that paper, u-FIR asks first, because the corrections would not be in the new version.
- **Print** opens the paper for printing. **Word file** downloads it as a Word document (B5a).
- If accused A2 escaped and is arrested a week later: record **"Accused arrested"** for A2 under **After registration** → A2 leaves the "still to be arrested" list → click **"Generate FIR and all documents"** again. The new papers for A2 are added; papers already made or edited are kept as they are.

**Point B5a. Word files.**
Every paper has a **Word file** button. The download is a real Word document the officer can open, correct and print:

- on the **paper size and font of the department's own file** for that document (FIR: A4, Times New Roman; remand report: Legal, Calibri; charge sheet: Legal, Maiandra GD; and so on),
- with the form rows as **ruled tables** (label on the left, value on the right) and the statement of cases as a table with a total row,
- each part of a multi-part paper (for example the five parts of the vehicle confiscation proposal) on its own page.

What it is **not**: a pixel-for-pixel copy of the department's file. It has no seal or emblem, and the column widths are ours. The words, order, paper and font are theirs. If the officer has edited the text on screen, the Word file carries the edits (save first).

**Point B5b. AI drafting of the account (built, switched off).**
The charge sheet and the case diary each contain one free paragraph: the account of what happened. Today that paragraph is assembled from the entry by fixed wording. A button, **"Draft the account with AI"**, lets an AI model write that one paragraph instead. Everything else on the paper stays the department's format.

Safeguards built in:

1. The model is given **only that case's entry** (date, place, accused, seizure, sections, witnesses) and is told to use nothing else.
2. u-FIR then **checks every figure** in the AI's paragraph (numbers, dates, quantities) against the entry. Any figure that is not in the entry is listed on the paper as **"[CHECK: …]"**.
3. The paragraph is followed by a note: **"drafted by an AI model … Officer to check every fact before signing."**
4. The audit trail records that AI was used, which model, and any figure it flagged.

**Status, plainly:** this is built and tested with a stand-in model. It has **never been run with a real AI model**, because that costs money (a first test is under $1) and needs the owner's yes. In the demo the button is greyed out with the words "The AI model is switched off", and the page says nothing leaves the computer.

**Point B6. See it on screen.**
1. On the case page from A11, find the **Documents** box. A green note lists every paper prepared.
2. Use the **Document** drop-down to open each one.
3. Open the **remand report**: the court heading, "Between … AND …", the account of the raid, and the "____" blanks.
4. Open the **vehicle confiscation proposal** (the sample case has a motorcycle).
5. Pick **Charge sheet** and click **Generate**: note the list of witnesses (L.W.1 to L.W.4), documents and material objects. The **"Draft the account with AI"** button is greyed out (B5b).
6. Pick **Special report**: the highlighted note says it is u-FIR's own layout.
7. Click **Word file** on any paper and open the download in Word.

**Point B7. What to say.**
> "From the same entry, one click prepares every paper this case needs, each in the format you sent us, on screen and as a Word file. Two papers, the Special Report and the Arrest Card, are in our own layout because we do not have yours yet; they say so at the top. Anything we don't know is left blank, never guessed, and anything we want the officer to check is in square brackets."

**Point B8. What to ask.**
1. Your remand report lists an **"Arrest Card"** and a **"Special Report"** as enclosures. We built both in our own layout. May we have your two formats, so that we can replace ours? (The "Arrest Card" is probably what we heard as "risk card" in the call.)
2. Your remand report and charge sheet cite the old law (Cr.P.C. sections 50(A) and 41(A)). Should the papers now cite the BNSS sections instead?
3. Is there a separate set of formats for NDPS (ganja) cases?

---

# C. The database and review-meeting reports

**Point C1. What they asked for.**
Head office and district officers run review meetings. They need questions answered at any time, such as "how many cases at this station under this section of this Act", with figures that **match the department's own**.

**Point C2. What we built.**
A **Reports** screen with four tabs:
1. **Counts:** cases, accused, arrested, to be arrested, litres, kg, vehicles. Count by station, district, kind of crime, Act, section, sections charged together, month, year, who detected it, mandal or village. Filter by any of these and by dates. **"Download for Excel"** saves the table.
2. **Accused still to be arrested:** a list, oldest first, with days waiting.
3. **Follow-up:** later arrests, charge sheets, confiscation, auction (topic C5).
4. **Destruction proposal:** the paper a station sends to the Deputy Commissioner (point C5a).

**Point C3. The figures match the sheet.**
The department's 5,098 rows were loaded as given. After loading we compared our totals with the sheet's own "Total" row:

| What | Sheet | Ours |
|---|---|---|
| Cases | 5,098 | 5,098 ✓ |
| Cases per station (14) | — | Same for every station ✓ |
| Litres | 7,61,169.946 | 7,61,169.946 ✓ |
| Kilograms | 33,304.07 | 33,304.07 ✓ |
| Vehicles | 230 | 230 ✓ |
| "Numbers" column | 2,366 | rows add to 2,369.07 ✗ |

The one difference is **inside their sheet**: its Total row does not equal the sum of its own rows. We changed nothing and will raise it.

Korukonda: 710 cases, 694 accused, 469 arrested, 225 to be arrested, 607 cases under section 7-B.

**Point C4. Counts are always current.**
Counts are worked out from the database every time the page opens; there is no end-of-day batch. Cases entered in u-FIR are kept out of the register counts unless the officer ticks **"Also count the cases entered in u-FIR"**. This keeps our figures equal to their sheet.

A case charged under two sections is counted under each, so a by-section table can add to more than the total. The screen says so.

**Point C5. Tracking what happens after registration.**
On any case an officer can record: accused arrested, notice served, remand, bail, sample sent to lab, lab report received, charge sheet filed, confiscation, auction (with amount), disposal, or a note. Each has a date and who recorded it, and goes into the audit trail. The test data has no history after the FIR, so these lists start empty.

**Point C5a. The destruction proposal.**
Seized liquor cannot be destroyed case by case; the SHO sends the Deputy Commissioner one proposal covering all the cases of a period. In the department's format this is a letter, a statement listing every case (crime number and date, section, quantity seized, sample drawn, quantity remaining), a certificate and an order.

On the **Destruction proposal** tab the officer picks the period and what was seized. u-FIR lists the station's cases and writes the whole paper. Korukonda, January 2026, illicit liquor: **16 cases, 186 litres**. **The "sample drawn" column.** The department's sheet has no such column, so u-FIR does not know it for the department's cases, and nothing is estimated. Instead, each case in the list has a small box: the SHO **types the sample drawn in millilitres**, and the statement fills in that row, works out the quantity remaining, and totals the columns once every row is filled. A row left empty stays blank ("____") on the paper. Each entry is saved with who typed it and goes into the audit trail; the figures loaded from the department's sheet are not changed. **Word file** downloads the whole proposal with the statement as a table.

**Point C6. The assistant gives the same answer in words.**
Ask **"How many cases under section 7-B?"** → "607 case(s)", the same as Reports.

**Point C7. See it on screen.**
1. As SHO, Korukonda: **Reports**. Change "Count by" to **Section**. See 607 under 7-B.
2. Click the **Accused still to be arrested** tab: 225, oldest first.
3. Click the **Destruction proposal** tab, set From 1 January 2026 and To 31 January 2026: 16 cases, 186 litres, and the paper below it. Type **180** in the first "Sample (ml)" box and press Enter: that row of the statement fills in. **Print** opens it for printing; **Word file** downloads it.
4. Sign in as **Commissioner's Office** (department box): Reports shows 14 stations and 5,098 cases.

**Point C8. What to say.**
> "Your 5,098 cases are loaded as given, and every station's count matches your sheet. Any review-meeting question can be answered here, live, and downloaded for Excel."

**Point C9. What to ask.**
1. The list of queries you use in review meetings, so we can check each one.
2. Which total is right for the "numbers" column: 2,366 or 2,369.07?

---

# D. Village profile and forecast

**Point D1. What they asked for.**
For a village: which crimes are common there and in which part of the year. And a forecast of where to concentrate the force next month.

**Point D2. Village profile.**
Each village has a page with: cases month by month, cases by month of the year, kinds of crime, sections charged, who detected them, the latest cases and a map. Example: **Gadarada**, 32 cases.

**Point D3. The forecast.**
Every village gets a chance of at least one case next month (November 2026 for the test data), shown as:
- **High**: the top 10% (130 villages),
- **Medium**: the next 20% (260),
- **Low**: the rest (910).

Each comes with reasons in plain words, such as "11 cases in the last 6 months" or "rising in the last 3 months". Gadarada: **78%** chance.

**Point D4. How it works.**
A machine-learning method called **LightGBM** (explained in topic F) looks only at each village's own history: cases last month, in the last 3 and 6 months, in how many of the last 6 months there was a case, time since the last case, its average rate, cases in its mandal, and the trend. Nothing made up and no outside data is used.

**Point D5. It was tested fairly, and the result is mixed.**
It learned from July 2025–June 2026, then was tested on July–October 2026, which it had not seen. We compared it with a simple rule an officer would use anyway: "rank villages by cases in the last 3 months".

| Measure | Forecast | Simple rule |
|---|---|---|
| Top 10% of villages that had a case | **43.3%** | 37.3% |
| Better than picking at random | **3.8×** | 3.3× |
| Top 20 villages per month that had a case (average) | 10.5 of 20 | **12 of 20** |

In a normal month only about 11% of villages have a case. Plainly: **the forecast is better for the wider list; for the top 20 the simple rule does as well or better.**

**Point D6. Limits, said honestly.**
- 22 months from 14 stations is little. The department said so in the call; our test agrees.
- Each calendar month appears at most twice, so a **seasonal pattern cannot be confirmed**. The village page says so.
- It forecasts where cases are **booked**, which also depends on where raids happen.
- 338 cases with no village written are left out.
- A forecast says where to look first. It is not evidence against anyone.

**Point D7. See it on screen.**
**Villages & forecast** → sorted by chance → click **Gadarada** → see the charts, the 78%, and "Why this forecast". Then **Evaluation** to show the fair test.

**Point D8. What to say.**
> "Each village has a profile and a chance for next month, with its reasons. We tested it honestly against a simple rule. It helps on the wider list; for the top 20 the simple rule is as good. With more years of data it will learn seasons."

**Point D9. What to ask.**
At least three years of history, and more stations, if the forecast is to learn seasons.

---

# E. Users, roles and scale

**Point E1. What they asked for.**
About 300 users and 200 visits a day, several roles, the SHO enters the data, a web application (no mobile app), data reflected minute to minute.

**Point E2. What we built.**
- Four roles (see A8). 31 demo accounts on the department data (one SHO and one constable per station, plus district and state), 34 on the sample data.
- A web application that also works on a phone browser, in English and Telugu.
- Live counts (C4).

**Point E3. Not done.**
- **Not tested with 300 users.** It runs on one laptop.
- No department sign-on; demo accounts have no password.
- The new screens (Register a case, Reports, Villages) are in English only. The Telugu text on other screens has not been checked by a native speaker.

**Point E4. What a pilot would use.**
A proper database server (PostgreSQL), the department's sign-on (for example Keycloak), hosting in the State Data Centre, and a security audit (CERT-In).

---

# F. Technology: what it is built with, and why

**Point F1. The overall picture.**
Three layers:
1. **The screens** the officer sees in the browser.
2. **The server**, which checks who you are, applies the rules and does the work.
3. **The database**, one file holding every case.

Everything runs on one laptop, with no internet needed except for the map background.

**Point F2. The tools.**

| Part | Tool | Why this one |
|---|---|---|
| Server | **Python** with **FastAPI** | Python is the standard language for data and AI work; FastAPI is a fast, widely used way to build a web server. |
| Database | **SQLite** (one file) | Needs no installation; ideal for a prototype on one laptop. A pilot would move to PostgreSQL. |
| Screens | **React** with **TypeScript** | The most widely used way to build web screens; TypeScript catches mistakes before they reach the user. |
| Map | **Leaflet** with **OpenStreetMap** | Free and open; no licence fees. |
| Network diagrams | **Cytoscape** | Draws who-is-linked-to-whom diagrams. |
| Network analysis | **NetworkX** | Finds groups and key people in a network. |
| Prediction | **LightGBM** | See F3. |
| Name matching | **RapidFuzz** and our own Telugu rules | Compares names spelt differently or written in Telugu. |
| Search | Full-text search built into SQLite (**FTS5**) | Fast word search with no extra software. |
| Sign-in tokens | **JWT** | A standard, signed "pass" the browser carries after sign-in. |
| Audit trail | **SHA-256** hash chain | See F6. |

Everything is free or open source, except the optional AI language model (F4).

**Point F3. The "AI" that is actually running today.**
Today the prototype runs in **offline mode**: no AI language model is switched on. The intelligent parts are standard, proven methods:

| What it does | Method, in plain words |
|---|---|
| Suggest sections | Counts what was charged in earlier similar cases, leaning on the officer's own station (60%) and the whole state (40%), and only from a **checked list of 130 sections** verified against the official texts. |
| Forecast villages, rank risk | **LightGBM**: a machine-learning method made of many small decision trees ("if more than 3 cases last quarter, then…"). It works well on small tables of numbers, trains in seconds on a laptop, and its reasons can be shown. |
| Explain each score | **SHAP values**: a standard way of showing how much each input pushed a score up or down. This produces reasons like "11 cases in the last 6 months". |
| Same person, different spellings | **Probabilistic record linkage** (the Fellegi–Sunter method): weighs name, father's name, age, village and phone into a probability that two entries are one person. |
| Find networks | **Louvain method** to find tight groups; **betweenness** to find the people who connect groups. |
| Read documents | Pattern rules in English and Telugu (for example "Name S/o Father, aged 55, R/o Village"). |
| Assistant | Reads the crime number, section, place, kind of crime and period in the question with fixed rules, then fetches the answer with the same look-ups the AI model would use. It asks back when a place is ambiguous ("Rajamahendravaram: North or South?") and says so when it does not recognise one, rather than answering with the overall total. |
| Summaries and drafts | Templates filled from the facts. |

**Point F4. The AI language models (built, never switched on).**
The prototype can also use a large language model for the harder language work. There is a switch with three positions:

| Setting | What runs | Cost |
|---|---|---|
| **offline** (default, in use) | Rules, templates, rule-based assistant | Free |
| **claude** | **Claude Haiku 5.5** reads documents in bulk (cheap and fast, at half price through the batch service). **Claude Opus 5.5** handles the harder reasoning: summaries, charge sheets, explaining section suggestions and answering free questions in English or Telugu. | Paid |
| **local** | Any model running on the department's own machines, for example **Qwen3 4B** through Ollama today, or a larger model through vLLM on a department server | Hardware only |

Why two Claude models: Haiku is fast and cheap for reading thousands of documents; Opus is the most capable for work where judgement and good writing matter.

Why a "local" option: if the department does not allow records to leave its machines, the same features run on a model inside the department.

**Point F5. Safeguards on the AI.**
- **Spending guard.** The paid model refuses every call unless the owner switches on approval for that run. A first test reading 1,497 documents is estimated at about **$0.56**.
- **Answers are cached**, so the same request is never paid for twice.
- **The AI cannot invent a section.** It may only re-order and explain sections from the checked list.
- **The AI only sees what the officer may see.** Every tool it uses goes through the same role check.
- **Every AI output is recorded** in the audit trail with which model produced it.
- **The officer always decides.** Suggestions are accepted or rejected by a person, and that decision is recorded.

**Point F6. Security and the audit trail.**
- Role and station limits are applied where data is read, so the screens, the API and the assistant all obey the same rule.
- Constables cannot see phone numbers or risk scores.
- **Tamper-evident audit trail:** every entry carries a digital fingerprint (SHA-256) of the entry before it, like links in a chain. Changing or deleting any entry breaks the chain, and the check shows where. The Commissioner's office can view and verify it. This **detects** a change; it does not **prevent** one. Someone with full control of the database could rewrite the whole chain, so a pilot would also keep a copy of the fingerprints outside the system.
- **Not yet:** department sign-on, encryption of the stored data, a security audit.

**Point F7. How we know it works.**
- **48 automated tests** run in seconds and check matching, reading, roles, the audit chain, the department data, reports, registering, finalising, documents and the forecast.
- **A 44-step browser check** clicks through the whole journey as an officer would, on a copy of the data.
- **Fair tests of accuracy** (A4, D5), where the system only ever uses cases from before the one being checked.

**Point F8. What to say.**
> "It runs today on standard, free tools: no data leaves the laptop and nothing is paid for. The forecast and suggestions use proven statistical methods that show their reasons. A language model is built in behind a switch: cloud if you allow it, or on your own servers if you don't, and it can never invent a legal section or see what the officer can't."

**Point F9. What to ask.**
May a cloud AI model be used on real records, or must everything run on department machines?

---

# G. The data they gave

**Point G1. What we received.**
- **`FIR Format.zip`** (4 December): four blank formats, namely the FIR (a scanned form of 15 items), notice to appear s.35(3), grounds of arrest s.47(1) and intimation of arrest s.48(1).
- **`u-FIR Formats.zip`** (10 December): seven Word files, namely the typed FIR form, Case Diary Part I, remand report, letter of advice, charge sheet, destruction proposal and vehicle confiscation proposal. All seven are built into the app.
- **`Datasets for u-FIR (1).zip`** (dated 24 November): **`TESTDATA.xlsx`**, the case register; the text of three Acts (AP Excise 1968, AP Prohibition 1995, NDPS 1985); five Government Orders on shop and bar licences.
- **A recording of the orientation call** (19 November).

**Point G2. What the spreadsheet holds.**
5,098 cases, 14 stations, 2 districts (East Godavari 2,983, Eluru 2,115), 1 January 2025 to 31 October 2026 (22 months). Each row has station, crime number, date, place, kind of crime, section, who detected it, accused arrested and to be arrested, a short description, items seized and quantities, number of vehicles, and a map position.

Kinds of case: ID liquor 1,781; duty-paid liquor 1,490; fermented jaggery wash 1,051; public consumption 657; others 119 (40 shop or bar violations, 6 ganja).

**Point G3. What we found when loading.**
- 1,300 villages in 52 mandals. 338 cases have no village; 38 share one placeholder map point and are kept off maps.
- 5,619 accused entries: 4,181 arrested, 1,438 to be arrested; 390 cases name nobody.
- Sections written 91 different ways, tidied to 73. 9,959 of 9,960 are in our checked list. 17 cases had no readable section.

**Point G4. What it lacks, and why that matters.**
- **Who the accused are.** Names are masked as labels like "Test Accused-1281". One label appears in 1,189 cases in 422 villages, so labels are not real identities. **Repeat offenders and networks cannot be shown on this data.** We did not try to find out who they are.
- **Documents.** No FIRs, case diaries or charge sheets, only short descriptions.
- **History.** 22 months is too short for seasons or "booked again within 12 months".
- **Outlets.** No list of licensed shops or decoy-check results.
- **What happened next.** No charge-sheet dates, court results or property disposal.
- **Coverage.** 14 of 208 stations; almost no ganja cases.

**Point G5. Why there is also "sample" data.**
To show what the test data cannot (the same person across cases, networks, reading full documents), we generated made-up data: 8,433 cases over five years, 3 districts, 15 stations, 3,744 people, 1,497 written documents in English, Telugu and mixed, 24 hidden networks. Villages are real (OpenStreetMap). It comes with an **answer key** that only the measuring code reads, so accuracy can be scored honestly.

**The rules we keep:** sample data is labelled "Sample"; it is kept apart from the department's 5,098 rows so their counts match exactly; it is never used to fill blanks in their rows; it is never mixed into results on their data; and the forecast uses no made-up history.

**Point G6. What to ask.**
- Data with names, fathers' names and ages, even for a few hundred cases, to show repeat offenders on their own data.
- At least three years of history.
- The list of licensed outlets and decoy-check results.

---

# H. The demo

The full click-by-click script, with what to say at each step, is in [demo_script.md](demo_script.md). The short version:

**Point H1. Part 1: register a case (SHO, Korukonda).**
Dashboard (710 cases, 225 to be arrested) → Register a case → Fill a sample case → show section suggestion (312 of 322) → Save → crime number 5077 → open the FIR and documents → Word file → Finalise → record a later arrest of A2.

**Point H2. Part 2: review-meeting counts.**
Reports by section (607 under 7-B) → accused still to be arrested (225) → destruction proposal for January 2026 (16 cases, 186 litres).

**Point H3. Part 3: the Assistant (fixed rules, labelled as such).**
Tell me about case 3374/2025 → punishment under section 8-B (1 to 8 years, 396 cases here) → cases under 7-B in 2026 (246) → October 2026 against October 2025 (33 against 13) → accused waiting over 180 days (152). Point at "Answered by fixed rules (no AI)". Optionally, as Commissioner: which station has the most cases (Rajamahendravaram (South) 781).

**Point H4. Part 4: villages and honest results.**
Villages & forecast → Gadarada (32 cases, 78%, reasons, season note) → Evaluation page (load check, section test, forecast vs simple rule).

**Point H4a. Part 5: what the masked data cannot show (SHO, Palasa, sample data).**
Search `89/2026` → accused **Kurra Ramesh**: 16 cases under different spellings, his network, his risk score. The yellow strip says the data is made up.

**Point H5. If asked something we haven't built, say it plainly.**
> "Not built yet. Here is what we would need from you to build it."

---

# I. The extras (from the original ten requirements)

These are shown mostly on the **sample data**, because the department's data masks names.

**Point I1. Repeat offenders.**
The system recognises one person across spellings, initials and Telugu script ("Kolla Venkata Ramana" = "K. V. Ramana" = "కొల్ల వెంకట రమణ"). It weighs name, father's name, age, village and phone. Sure matches (97%+) are merged; unsure ones (60–97%) go to a district officer to decide; contradictions (different fathers, ages ten years apart) block a merge.
Result on sample data: 98.5% of links correct, 94.5% of true links found, 97.1% of repeat offenders identified.

**Point I2. Networks.**
People are linked if booked in the same case, used the same vehicle, or share a phone. Groups are found and the people who connect groups are highlighted for an officer to look at. The system does not call anyone an organiser. All **24 of 24** hidden networks were found; 9 extra groups were flagged for an officer to review. A link is a lead, not proof.

**Point I3. Reading documents.**
Typed FIRs, case diaries and charge sheets in English, Telugu or mixed are read, and the accused, seizures, vehicles and sections are picked out. Each fact links to the exact words it came from. Sample-data result: accused 98.6% found with none wrong; seizures 98.3%; vehicles 100%; sections 95%. A scanned or photographed typed paper in English is first read on the laptop, and "Start a case from this" fills the Register form for the officer to check; the scan is kept with the case. Not handled: handwriting and Telugu scans.

**Point I4. Search.**
One box finds a case number, a person in any spelling or script, a vehicle, a phone, or words in a document. It matches words, not meaning.

**Point I5. Case summary.**
Each case has a short summary, a timeline and a "needs attention" list (for example, a missing charge sheet). Written from a template today.

**Point I6. Risk lists (sample data).**
People likely to be booked again, outlets likely to fail a decoy check, villages likely to see a case. On the held-out year, the top 5% of the people list was right **93.1%** of the time (3.6× better than random). Plain accuracy was 83.2%, but answering "no" for everyone already scores 76.3% and finds nobody. That is why we report the top of the list. **How the department wants "90% accuracy" measured is an important question to ask.**

**Point I7. Assistant.**
On the department test data, as SHO, Korukonda (the example buttons on the screen):

| Question | Answer |
|---|---|
| Tell me about case 3374/2025 | Korukonda, 01-01-2025, 7-B r/w 8-A, nobody named (UDC), 400 L seized |
| What is the punishment under section 8-B of the Prohibition Act? | 1 to 8 years and a fine of at least Rs 2 lakh (Rs 5 lakh second offence); 396 cases here; official text linked; legal-cell caution |
| How many cases under section 7-B in 2026? | 246 |
| Compare October 2026 with October 2025 | 33 against 13, 154% more |
| Accused waiting more than 180 days for arrest | 152 of 225 |
| Tell me about Gadarada village | 32 cases, 11,963.2 L, 6 accused still to be arrested, 78% forecast |
| Which villages are likely to have cases next month? | Gadarada 78%, Burugupudi 72%, Kanupuru 68% … |

On the sample data: "Repeat offenders in Tarlakota village?", "Show networks", a vehicle number, a name in Telugu.

Under each answer: **"Answered by fixed rules (no AI)"** and the steps taken. It only sees what the officer may see, and every question goes into the audit trail. Free questions and Telugu on the department data need the AI model, which is built and tested with a stand-in but switched off; see [switching_on_claude.md](switching_on_claude.md). With it on, the line reads "Answered by AI model claude-opus-5-5", the header shows the spend against a $1 limit, and if the model fails the fixed rules answer and say why.

**Point I8. Audit trail.**
Every summary, suggestion, draft, answer and officer decision is recorded with who, when and how. The Commissioner's office can view it and check that the chain is unbroken (F6).

---

# J. What is not done, in one list

- The **"Arrest Card"** and the **"Special Report"** are built in **u-FIR's own layout**, and say so in an orange box on screen and a bordered box at the top of the Word file. The department's formats for them have not been received.
- The remand report and charge sheet formats cite the **old law**; our drafts show the BNSS section with a note. The department must say which it wants.
- The **Word files** use the department's paper size, font, wording and order, with ruled tables. They are not pixel copies of the department's files: no seal or emblem, and our column widths.
- The **"sample drawn"** for the department's cases is not in its register. The SHO types it case by case; until then that column is blank.
- **No digital signing**, although the department said in the call that there would be no manual signing; the FIR is printed and signed by hand.
- **Repeat offenders, networks and person risk cannot be shown on the department data** (names masked).
- The **forecast is modest**; it needs more years and stations.
- The **AI language model has never been run.** AI drafting of the account in the charge sheet and case diary is built and tested with a stand-in, but switched off. A first real test costs under $1 and needs the owner's yes.
- The **Assistant** runs on fixed rules: the question types on its screen, in English, and it says so under every answer. Free questions and Telugu need the AI model (built, off).
- **Handwritten and Telugu papers are not read.** Scans of printed English are.
- **Search** does not work by meaning.
- **Runs on one laptop**: not tested with 300 users, no department sign-on, no link to other department systems, no security audit.
- The **new screens are English only**; Telugu text elsewhere is not checked by a native speaker.
- The **list of legal sections** has not been reviewed by the department's legal cell.

---

# K. All the questions for the department, in one place

1. Is the crime number per station, per district or per state?
2. You said there would be no manual signing. Which digital signature should the FIR carry, and who signs?
3. Your formats for the "Arrest Card" and the "Special Report" named in your remand report (ours are a stand-in). Is the sample drawn per case recorded anywhere we could load?
4. Should the remand report and charge sheet cite BNSS in place of Cr.P.C. 50(A) and 41(A)? Is there a separate set of formats for NDPS cases?
5. The list of review-meeting queries you use.
6. Which "numbers" total is right: 2,366 or 2,369.07?
7. May a cloud AI model be used on real records, or must it run on your machines?
8. How should "90% accuracy" be measured?
9. Data with names, fathers' names and ages (even a few hundred cases), three or more years of history, and the outlet and decoy-check lists.
10. The demo date.

The full list with background is in [briefing_questions.md](briefing_questions.md).

---

# L. Words you may hear

| Word | Meaning |
|---|---|
| SHO | Station House Officer, the officer in charge of a station |
| DPEO | District Prohibition & Excise Officer |
| BNSS | Bharatiya Nagarik Suraksha Sanhita, 2023: the procedure law that replaced the Cr.P.C. on 1 July 2024 |
| ID liquor | Illicitly distilled liquor |
| FJW | Fermented jaggery wash, the raw material for ID liquor |
| r/w | "read with", joining two sections in one charge |
| API | A way for other computer systems to ask u-FIR for information |
| Machine learning | A computer method that learns patterns from past records |
| Language model (LLM) | An AI that reads and writes text, such as Claude |
| Offline mode | Running without any AI language model: free, nothing leaves the laptop |
| Backtest / fair test | Training on earlier months, then checking on later months the system has not seen |
| Audit trail | A record of every action, with who and when |
| Hash / SHA-256 | A digital fingerprint of a piece of text; any change gives a different fingerprint |
