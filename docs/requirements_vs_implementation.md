# u-FIR: what was asked and what we built

Updated 9 December 2026. Application reference: APP_FEA97546A681AB6A (shortlisted).

## 1. In short

The Andhra Pradesh Prohibition & Excise Department wants one portal where a Station House Officer (SHO) enters a case once, and the FIR, the other court documents, the review-meeting figures and the crime patterns all come from that one entry.

We built **u-FIR**, a working prototype that does this. It runs on one laptop at no cost.

Four things to know before reading further:

- **The department's own test data is loaded.** All 5,098 cases from its spreadsheet are in the prototype, and our counts match the sheet.
- **Two sets of data are kept apart and never mixed.** The department's test data is one. Made-up "sample" data is the other. Every screen and every document says which one it is showing.
- **The sample data exists because the test data masks who the accused are.** Finding repeat offenders and networks needs names, fathers' names and ages. Those parts are shown on the sample data only.
- **It runs in "offline mode".** The prototype uses fixed rules, statistics and templates. A mode that uses an AI language model is built but has never been switched on, because it costs money.

## 2. What the department asked for

There are two sources. Where they differ, the orientation call is the later and more specific one.

**The hackathon web page (October 2026)** lists ten things: structured searchable records, case summaries, legal section suggestions, repeat offenders and networks, drafted case diaries and charge sheets, a hotspot map, a role-aware assistant, an audit trail, a dashboard or API, and risk prediction above 90% accuracy.

**The orientation call (19 November 2026)**, where the Deputy Commissioner said what the department wants first:

1. A portal where the SHO enters a case and the FIR is generated in the department's format, with the number given automatically.
2. The other documents generated from the same entry: the letter to the chemical examiner, the remand report, and later a model charge sheet.
3. A database that answers review-meeting questions, such as "how many cases at this station under this section", with figures that match the department's own.
4. Tracking of what happens after registration: later arrests, confiscation and auction.
5. A village profile, and a forecast of where to concentrate the force next month.

The full list from the call, with timestamps, is in `Requirements.txt`.

## 3. What the call asked for, item by item

Status meanings: **Done** works in the prototype today. **Partly done** works with a stated limit. **Not yet** is not built.

| What was asked | What we built | Where to see it | Status |
|---|---|---|---|
| A portal where the SHO enters the case | A "Register a case" form: station, date, kind of crime, place, accused, property seized, facts, complainant and investigating officer. | Register a case | **Done** |
| A brief of a case from all its papers (not asked in the call) | Upload every paper of one case at once (FIR, seizure mahazar, arrest memo, statements, chemical examiner's report, property sheet; as scans, PDFs, Word or Excel files). Each is read and recognised; then they are read together into a brief: the facts with the papers they come from, who is who, a timeline, the chemical examiner's findings, where the papers disagree, and which papers a charge sheet still needs. Each paper is shown while it is read and the brief builds up paper by paper; any paper number in the brief opens that paper. The papers can then start a case, and are kept with it. | Case papers | **Partly done.** Put together by fixed rules; tried only on a made-up folder of seven papers. An AI version is built but switched off. |
| Start a case from a paper (not asked in the call) | Upload a scan or photo of a typed paper (or a PDF). It is read on the laptop, with no internet. The picture is shown while it is read, then the reading is replayed line by line: a box on each line found, the text beside it, and the names, property, vehicles and sections as their lines are reached. Five made-up test pictures are provided (clean scan, tilted photocopy, phone photo, a second case, a scanned PDF). "Start a case from this" fills the Register form; a yellow box lists what was filled and what to check. The officer checks and saves, and the scan is kept with the case. | Read an FIR → Scanned paper | **Partly done.** Reads printed English. Handwriting and Telugu are not read. |
| FIR number generated automatically | The next crime number of that station for the year is given when the entry is saved. Two officers saving at the same moment get different numbers (tested with eight saves at once). | Register a case | **Done** |
| FIR generated in the prescribed format | The FIR is produced in the department's typed FIR form (received 10 December, headed "Under Section 173 BNSS-2023"), filled from the entry. The entry form has optional boxes for the extra particulars that form asks for. | Case page → Documents | **Done.** Digital signing is not built: the FIR is printed and signed by hand, although the department said in the call there would be "no manual signing". |
| The SHO can edit before the FIR is finalised | The entry stays a draft and can be changed. "Finalise the FIR" locks it, and the lock is recorded in the audit trail. | Case page → Edit the entry, Finalise the FIR | **Done** |
| Letter to the chemical examiner | The department's "Letter of advice" (9 items), filled from the seizure and sample details. | Case page → Documents | **Done.** Follows the format received on 10 December. |
| Remand report | The department's remand report, made when an accused is arrested. | Case page → Documents | **Done.** Follows the format received on 10 December. The format cites the old law (50(A) Cr.P.C.); the draft prints the BNSS section with a note. |
| A third document heard as "risk card" | Probably the "Arrest Card" that the department's remand report lists as an enclosure, with a "Special Report". No format for either was sent, so u-FIR prepares both in its own layout: an arrest card for each arrested accused and a special report for every case. Each says at the top that the layout is u-FIR's. | Case page → Documents | **Partly done.** The details are the case's own; the layout is ours until the department sends its formats. |
| Papers as Word files (not asked for in the call; the formats were sent as Word files) | Every paper has a "Word file" button. The download uses the paper size and font of the department's file for that document, with the form rows and the statement of cases as ruled tables. | Case page → Documents; Reports → Destruction proposal | **Done**, with a limit: not a pixel copy of the department's files (no seal or emblem, our column widths). |
| Model charge sheet from the case history | The department's charge sheet: narrative, list of witnesses, documents and material objects. | Case page → Documents | **Done** as a filled format, by fixed rules. An option to have an AI model write the account paragraph (charge sheet and case diary) is built, with a check of every figure against the entry, but is switched off and has never been run with a real model. |
| Case diary | The department's "Case Diary Part I", filled from the entry. | Case page → Documents | **Done.** Follows the format received on 10 December. |
| Vehicle confiscation proposal (format sent on 10 December) | Proposal, report, check list, certificate and covering letter, made when a vehicle was seized. | Case page → Documents | **Done** |
| Destruction proposal (format sent on 10 December) | One proposal for all the cases of a station in a period: letter, statement of cases, certificate, order. | Reports → Destruction proposal | **Done.** The department's register has no "sample drawn" column, so the SHO types it per case on this screen; the statement then fills in and totals. A row left empty stays blank. |
| Documents come with "Generate FIR" | One button prepares the FIR and every document the case needs. | Register a case; Case page → Generate FIR and all documents | **Done** |
| A repository that answers queries at any time | Every case, loaded or entered, is in one database and counted live. | Reports | **Done** |
| Review meetings run from the portal | Counts by station, district, kind of crime, Act, section, month, mandal or village, with filters and a download for Excel. A chart above the table shows the same figures: bars by month or year, or the top 12 stations, villages and so on. A menu changes what it counts: cases, litres, kilograms, accused, still to be arrested, vehicles. | Reports | **Done** |
| "Cases at a station under a section of an Act", matching the department's figures | The report answers it, and so does the assistant. Our counts match the sheet for every station. | Reports; Assistant | **Done** |
| Track later arrests, confiscation and auction | An officer records each later step on the case. A list shows every accused still to be arrested. | Case page → After registration; Reports → Accused still to be arrested | **Done** for recording. The test data itself has no such history, so the lists start empty. |
| A dashboard now; a chatbot as an extra | Dashboard for each role. The Assistant answers questions about any case, any section, and counts by station, village, section and period; every answer says how it was worked out and whether rules or AI answered. | Dashboard; Assistant | **Done** (dashboard). **Partly done** (Assistant: fixed rules today, so set question types in English; the AI model for free questions and Telugu is built but switched off). |
| Village profile: which crimes, and in which part of the year | A page per village: cases month by month, kinds of crime, sections charged, who detected them, a map, and the kind of crime to expect next month. | Villages & forecast → a village | **Partly done.** 22 months of data cannot confirm a seasonal pattern, and the page says so. |
| Forecast for the coming month | A list of villages by the chance of a case next month, each with its reasons, and the same on a map. Each village also shows the kind of crime to expect if a case happens. | Villages & forecast; Hotspot map → Next month's forecast | **Partly done.** Tested fairly. The chance of a case gives mixed results. The kind of crime does clearly better than a simple rule (section 6). |
| About 300 users, 200 visits a day | Not tested. The prototype runs on one laptop. | | **Not yet** |
| Several roles; the SHO enters the data | Four roles. A constable can view but not register. | Sign-in page | **Done** |
| Data reflected minute to minute | Counts are worked out from the database each time a page is opened. There is no end-of-day batch. | Reports | **Done.** The forecast is the exception: it is rebuilt by a command. |
| Web application, no mobile app | A web application. | | **Done** |
| Data security "of the highest order" | Role and jurisdiction limits applied where data is read; phone numbers hidden from constables; a tamper-evident audit trail. | Audit trail (Commissioner sign-in) | **Partly done.** No department sign-on, no encryption at rest and no security audit yet. |
| Later: links to other department systems | An API offers the same information to other systems. | | **Not yet** connected to anything. |

## 4. The ten items on the web page

| # | What was asked | Status | On which data |
|---|---|---|---|
| 1 | Structured, searchable records | **Partly done.** Typed text, and scanned or photographed papers in printed English (read offline). Not handwriting or Telugu. | Both. Reading of full documents is shown on the sample data, because the test data has no documents. |
| 2 | Quick case summary | **Partly done.** Template, not AI-written. A brief from all the papers of a case is also made (Case papers), by fixed rules; the AI version is built but off. | Both. The papers brief is shown on a made-up folder. |
| 3 | Legal section suggestions | **Done.** | Both. Tested on the department's data (section 6). |
| 4 | Repeat offenders and networks | **Done** on the sample data. **Not possible** on the test data, because names are masked. | Sample only |
| 5 | Drafted case diaries and charge sheets | **Done** as filled formats: ten documents, all in the department's own formats. Filled by fixed rules, not by an AI model. | Both |
| 6 | Hotspot map | **Done.** It shows cases so far, or next month's forecast with the kind of crime to expect. | Both. The forecast is on the test data. |
| 7 | Role-aware assistant | **Partly done.** Cases, sections, counts, comparisons, arrests pending, villages and forecast, by fixed rules in English. Free questions and Telugu need the AI model (built, off). | Both |
| 8 | Audit trail | **Done.** | Both |
| 9 | Dashboard or API | **Done.** Not connected to department systems. | Both |
| 10 | Risk prediction above 90% | **Partly done.** See section 6. The 90% target was not mentioned in the call. | Village forecast on the test data; people and outlets on the sample data |

## 5. How to check each item yourself

Start the demo and open http://127.0.0.1:8000. A shorter presenter's version is in [demo_script.md](demo_script.md).

Sign in with **SHO, Korukonda** (in the "Department test data" box) unless a step says otherwise.

| # | What to check | Steps | What you should see |
|---|---|---|---|
| 1 | The data is the department's | Look at the Dashboard. | 710 cases for Korukonda station, 694 accused, 225 still to be arrested. A green strip says "Department test data". |
| 2 | Register a case | Click **Register a case**, then **Fill a sample case**. | The form fills with made-up values and a note says the case will be marked "Sample". |
| 3 | Section suggestions | Look at "Sections of law" on the right of the form. | "7-B r/w 8-B of AP Prohibition Act, 1995", used in 312 of 322 earlier cases of this kind at this station (97%), and in 73% across all stations. |
| 4 | Automatic number and documents | Click **Save and generate the FIR and documents**. | The case opens with a new crime number. Under Documents, the FIR, grounds of arrest, arrest intimation, remand report, letter to the Chemical Examiner and case diary are ready. |
| 5 | Edit, then finalise | Click **Edit the entry**, change something, save. Then click **Finalise the FIR**. | The FIR is locked and can no longer be changed. |
| 6 | Later arrest | Under "After registration", choose **Accused arrested**, pick A2, click **Record**. | A2 is shown as arrested, with the date and who recorded it. |
| 7 | Review-meeting counts | Click **Reports**. Change "Cases by" to **Section**. | 607 cases under section 7-B. The station total stays 710, because cases entered in u-FIR are counted separately unless you tick the box. |
| 8 | Same count from the assistant | Click **Assistant** and ask `How many cases under section 7-B?` | "607 case(s)". |
| 9 | Accused still to be arrested | In Reports, click the second tab. | 225 accused, oldest first. |
| 10 | Village profile and forecast | Click **Villages & forecast**, then **Gadarada**. | 32 cases, a 78% chance of a case in November 2026 with reasons, and a note that 22 months cannot confirm a season. |
| 11 | The whole department | Sign in as **Commissioner's Office (State)** in the same box. Open **Reports**. | 14 stations and a total of 5,098 cases. |
| 12 | Honest results | Click **Evaluation**. | The load check, the section-suggestion test and the forecast test, described in section 6. |
| 13 | Repeat offenders and networks | Sign in as **SHO, Palasa** in the "Sample data" box. Search `89/2026`, open the case, click the accused **Kurra Ramesh**. | 16 cases under different spellings, his network and his risk score. A yellow strip says the data is made up. |
| 14 | The two sets are separate | Still as SHO, Palasa, look at the Dashboard and Reports. | Only sample cases. Nothing from Korukonda or the test data appears. |
| 15 | A case from a scanned paper | As SHO, Korukonda, click **Read an FIR**, then the test picture **FIR clean scan** (a made-up typed FIR). Watch the reading for about 8 seconds, then click **Start a case from this**. Then click **Save and generate the FIR and documents**. | The picture appears with a moving scan line; then a box is drawn on each line as it is read, the text fills in on the right, and the names, property, vehicle and sections appear in "Found so far". Read with 99% confidence. The Register form opens already filled: Gadarada village, sections 7-B r/w 8-A, two accused (A1 arrested, A2 to be arrested), 30 L and 200 L seized, and the motorcycle. A yellow box says to check every field. The saved case is marked Sample. It has a "Scanned paper" tab and an **Open the original scan** button. |
| 16 | Charts | As the Commissioner's Office, open **Reports**. Change "Cases by" to **Month**, then change the chart's menu to **Litres seized**. | A bar chart above the table, matching the table's figures. |
| 17 | Forecast map | Click **Hotspot map**, then **Next month's forecast**. Click a circle. | Villages coloured High, Medium or Low. Each popup gives the chance, the kind of crime to expect and a link to the village. |
| 18 | Kind of crime to expect | Open **Villages & forecast**, then **Gadarada**. Then open **Evaluation**, section 4. | Gadarada: Fermented Jaggery Wash 70%, Illicitly Distilled Liquor 22%, from its 23 cases in the last 12 months. Evaluation: right first time in 54.6% of cases, against 36.7% for the simple rule. |
| 19 | Brief from a folder of papers | As SHO, Korukonda, click **Case papers**, then **Use the sample case folder**. Wait about 20 seconds (or click **Skip the animation**). Then click a paper number in the brief. | The papers appear as small pictures and are read one by one, each shown large while it is read; a "Brief so far" grows beside it and flags the 25 L / 30 L difference when paper 5 is read. Clicking a paper number opens that paper full size, with the lines read marked. The full brief: the facts, each with the papers it comes from; who is who (A1 arrested, A2 to be arrested, complainant, two mediators); a timeline from 06:15 on 5 November to the chemical examiner's report on 20 November; the property paper by paper, with the mediator's "25 L" marked against "30 L" everywhere else; and what is missing: the remand report, the second mediator's statement and the vehicle owner's papers. Then **Start a case from these papers** fills the Register form; after saving, the case page lists all seven papers and has a **Brief from the papers** button. |

## 6. Measured results

### On the department's test data

**Does the load match the sheet?**

| What | The sheet | Loaded | Result |
|---|---|---|---|
| Cases | 5,098 rows | 5,098 cases, none left out | Matches |
| Cases per station | 14 stations | The same count for each station | Matches |
| Quantity in litres | 7,61,169.946 | 7,61,169.946 | Matches |
| Quantity in kg | 33,304.07 | 33,304.07 | Matches |
| Vehicles | 230 | 230 | Matches |
| Quantity in numbers | 2,366 in the sheet's "Total" row | 2,369.07 when the rows are added | Differs. The difference is inside the sheet itself. We raise it with the department and change nothing. |

**Section suggestions.** We tested 837 cases registered from July to October 2026. Each was given suggestions built only from cases registered before it.

- The first suggestion was the charge the officer actually used in **86.1%** of cases.
- The charge used was among the first three suggestions in **98.2%**.
- Stations differ in habit. For example, Chintalapudi charges "7-A r/w 8(e)" for illicit liquor where most stations charge "7-B r/w 8-B". The screen points this out. So a miss is not always an error.

**Village forecast.** The question is "will this village have at least one case next month?". The forecast learned from July 2025 to June 2026 and was tested on July to October 2026, which it had not seen. We compared it with a simple rule: rank villages by their cases in the last three months.

| Measure | Forecast | Simple rule |
|---|---|---|
| Of the top 10% of villages, how many had a case | 43.3% | 37.3% |
| Better than picking villages at random | 3.8 times | 3.3 times |
| Of the top 20 villages each month, how many had a case (average) | 10.5 of 20 | 12 of 20 |

Plainly: the forecast ranks the wider list better, but for the 20 worst villages the simple rule does as well or better. With 22 months of data from 14 stations, this is a starting point, not a finished predictor. The department said in the call that two years of data cannot predict much; our test agrees.

**Kind of crime to expect.** The question is "if a case happens in this village, what kind of crime will it be?". The answer uses the village's own cases in the 12 months before. If it had none, it uses the village's earlier cases, and if it has none at all, its mandal's. It was tested on the 795 cases of July to October 2026. Each case was judged only from the months before it. The simple rule to beat: expect the most common kind of crime in the whole register.

| Measure | Village history | Simple rule |
|---|---|---|
| First choice was the kind actually booked | 54.6% | 36.7% |
| Kind booked was in the first two choices | 74.0% | 69.6% |

Plainly: the village's history names the kind of crime clearly better than the simple rule. It is still wrong almost half the time, so it is a guide for planning a raid, not proof. It also reflects where raids were carried out before.

### On the sample data

These figures are from made-up data and flatter what real records would give.

| What was measured | Result |
|---|---|
| Accused found in documents | 98.6% found, none wrong |
| Seizures and vehicles read correctly | 98.3% and 100% |
| Links between records of the same person | 98.5% of links correct; 94.5% of true links found |
| Repeat offenders identified | 97.1% |
| Hidden networks found | 24 out of 24 |
| People booked again within 12 months: top 5% of the list correct | 93.1% |

## 7. What is not done yet

- **The "Arrest Card" and the "Special Report"** are in u-FIR's own layout, and say so, because the department's formats for them have not been received. (The "Arrest Card" is probably the "risk card" heard in the call.)
- **The remand report and charge sheet formats cite the old law** (Cr.P.C. 50(A) and 41(A)). The drafts print the BNSS section with a note; the department must say which it wants.
- **The Word files are not pixel copies.** They use the department's paper size, font, wording and order, with ruled tables, but have no seal or emblem and use our column widths.
- **The sample drawn in the department's cases is not known.** The register has no such column; the SHO types it per case for the destruction statement.
- **Repeat offenders, networks and risk scores for people cannot be shown on the test data**, because the names are masked.
- **The forecast is modest**, as section 6 shows. It needs more years and more stations.
- **AI-model mode has never been run.** It is built for reading messy text, writing summaries, drafting the account in the charge sheet and case diary, and answering free questions. It was tested only with a stand-in model. A first test would cost under $1, stops itself at a $1 spending limit, and needs the owner's approval ([switching_on_claude.md](switching_on_claude.md)).
- **The Assistant** runs on fixed rules today: the question types shown on its screen, in English. It says so under every answer. Free questions and Telugu need the AI model; steps to switch it on are in [switching_on_claude.md](switching_on_claude.md).
- **Handwritten and Telugu papers are not read.** Scanned or photographed papers in printed English are read on the laptop, with 99% confidence on our made-up sample. Handwriting is for a later stage, as the department said. The officer must check every field filled from a paper. No real department paper has been tried yet.
- **It runs on one laptop.** There is no department sign-on, no test with 300 users, no link to other department systems and no security audit.
- **Telugu screen text has not been checked** by a native speaker. The new screens (Register a case, Reports, Villages) are in English only.
- **The list of legal sections has not been reviewed** by the department's legal cell.

## 8. What we need from the department

The questions are in [briefing_questions.md](briefing_questions.md). The step-by-step account of how each part works is in [u-FIR_brief_and_details.md](u-FIR_brief_and_details.md).
