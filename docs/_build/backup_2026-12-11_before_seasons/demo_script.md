# u-FIR demo walkthrough (10 minutes)

Updated 10 December 2026. The order follows what the Deputy Commissioner asked for in the orientation call. Part 1 is the journey he described as a good demo: enter the details, see them captured correctly, generate the FIR at a click, edit it, then the case diary and the charge sheet. Then come the review-meeting counts, then questions in plain words, then the village forecast and how well it all works.

| Part | What | Time | Clock at end |
|---|---|---|---|
| 1 | Enter a case, FIR at a click, edit, case diary and charge sheet | 4 min 15 s | 4:15 |
| 2 | Review-meeting counts | 1 min 30 s | 5:45 |
| 3 | Ask the Assistant | 2 min | 7:45 |
| 4 | Village forecast and the Evaluation page | 1 min 15 s | 9:00 |
| 5 | What the test data cannot show | 1 min | 10:00 |

Rehearse it twice with a timer. If time runs short, drop part 5 and say one sentence about it.

## Start

```bash
cd backend
.venv\Scripts\uvicorn ufir.api:app --port 8000
```

Open http://127.0.0.1:8000. The sign-in page has two boxes:

- **Department test data:** the department's own 5,098 cases. Use this for parts 1 to 4.
- **Sample data (made up):** used only for part 5, to show what the test data cannot.

Everything runs offline and free. Only the map background needs internet. The header chip reads **"AI: off (fixed rules)"**: no AI model is switched on (see `switching_on_claude.md`).

## Part 1. Enter a case, FIR at a click, edit, case diary and charge sheet (4 min 15 s)

Sign in with **SHO, Korukonda** (`sho_eg02`). Say first: **"This is the journey you described in the call: enter the details, the FIR at a click, edit it, then the case diary and the charge sheet."**

| # | Where | What to do | What to say |
|---|---|---|---|
| 1 | Dashboard | Point at 710 cases, 694 accused, 225 still to be arrested. | "This is your test data for Korukonda station, loaded as given. The officer sees only their own station." |
| 2 | Register a case | Click **Register a case**, then **Fill a sample case**. | "The SHO enters the case once. For the demo I fill it with made-up values, and the system marks it as a sample so it is never counted with your register." |
| 2a | Optional: a case from a scanned paper | Click **Read an FIR**. Under **Test pictures**, click **FIR phone photo**. Watch for about 8 seconds, then click **Start a case from this**. | "Most FIRs today exist on paper. Here is a photo of one, taken with a phone. It is read on this laptop, line by line: each box is a line it found, the text appears on the right, and the names, property, vehicle and sections appear as their lines are read. Amber would mean it is less sure. Then the Register form opens already filled, for the officer to check." |
| 3 | Same form: Sections of law | Point at the first suggestion and its two bars. | "For illicitly distilled liquor, this station charged 7-B read with 8-B in 312 of 322 earlier cases. The suggestion comes from your own register. The officer can pick another or type their own." |
| 4 | Same form | Click **Save and generate the FIR and documents**. | "The crime number is the next number of the station: 5077. Nothing was typed twice." |
| 5 | Case page: Documents, **FIR** | Point at the accused's name and father's name, the place and the time 06:30 hrs. | "What the SHO typed is on the FIR, in the format you sent us. Blanks are what the officer still has to write; square brackets are notes to the officer." |
| 5a | Case page: Documents | Open the **Document** list and read out the papers. Pick **Special report** and point at the orange box. Say one sentence only. | "Nine papers from one entry: FIR, grounds and intimation of arrest, remand report, letter to the Chemical Examiner, vehicle confiscation, case diary. Two have no format from you yet, the Special Report and the Arrest Card; the orange box says they are in our layout." |
| 5b | Case page | Click **Edit the entry**. Change the time of occurrence to **07:45 hrs**. Click **Save changes and redo the documents**. | "Suppose the SHO typed the time wrong. Until the FIR is finalised, anything can be changed." |
| 5c | Case page: Documents, **FIR** | Point at **07:45 hrs**. | "The FIR and every other paper were redone from the corrected entry. A paper the officer has corrected by hand is kept, not overwritten." |
| 5d | Case page: Documents, **Case diary, Part I** | Pick it from the list. | "The first case diary came with the FIR, in your Case Diary Part I format." |
| 5e | Case page: Documents, **Charge sheet** | Pick **Charge sheet**, click **Generate**, then click **Word file** and open the download. | "The charge sheet is made when the investigation is complete: your format, with the accused, the seizures, the witnesses and the material objects from the case, filled by fixed rules, so nothing is invented. Every paper is also a Word file on your paper size and font, for the officer to correct and print." |
| 6 | Case page | Click **Finalise the FIR**, then **OK**. Point at the green note: the **Edit the entry** button has gone. | "Now it is locked. The lock and a fingerprint of the FIR text go into the audit trail." |
| 7 | Case page: After registration | Choose **Accused arrested**, pick A2, click **Record**. | "A2 had escaped. When he is arrested later, the officer records it here. The same place takes the charge sheet, confiscation and auction." |

If time runs short in Part 1, drop step 7 and say it in one sentence at step 9.

### If you want to show a case brief from a folder of papers (adds about 1 minute)

| # | Where | What to do | What to say |
|---|---|---|---|
| 7a | Case papers | Click **Case papers**, then **Use the sample case folder (7 made-up papers)**. Let it run for about 20 seconds (**Skip the animation** if short of time). | "This is the folder of one case: the FIR and a mediator's statement as scans, the mahazar and the chemical examiner's report as PDFs, the arrest memo and the complainant's statement as Word files, and the property sheet in Excel. You can see each paper being read on this laptop and recognised. On the right, the brief grows with every paper. Watch: when paper 5, the mediator's statement, is read, it flags that he says 25 litres where the others say 30." |
| 7b | Same screen: the brief | Point at the paragraph, then **Needs attention**. | "u-FIR reads them together. Here is the case in one paragraph, who is who, and a timeline. And it checks the papers against each other: the mediator says 25 litres where every other paper says 30. The remand report, the second mediator's statement and the vehicle owner's papers are not in the folder. That is what a charge sheet would be returned for." |
| 7b+ | Same screen | Click a small paper number next to any fact, for example the **5** in the property table. | "Every fact says which paper it came from. Click the number and the paper itself opens, with the lines it was read from marked." |
| 7c | Same screen | Point at the grey **Write it with AI** button. | "Today this is done by fixed rules, and it says so. With the AI model switched on, it also writes the brief in its own words, and every figure it writes is checked against the papers." |

## Part 2. Review-meeting counts (1 min 30 s)

| # | Where | What to do | What to say |
|---|---|---|---|
| 8 | Reports | Click **Reports**. Change "Cases by" to **Section**. Then change it to **Month** and point at the chart. | "607 cases under section 7-B at this station. The total stays 710: cases entered in u-FIR are kept apart unless you tick this box, so the figures match your register. The chart shows the same figures; this menu switches it to litres seized or accused." |
| 9 | Reports: second tab | Click **Accused still to be arrested**. | "225 accused, oldest first. The one we just arrested is not in this list." |
| 10 | Reports: fourth tab | Click **Destruction proposal**. Set From 1 January 2026, To 31 January 2026. | "One proposal to the Deputy Commissioner for all the cases of the period, in your format: 16 cases, 186 litres. The SHO types the sample drawn; the balance is worked out." |

## Part 3. Ask the Assistant (2 minutes)

Still as **SHO, Korukonda**. Click **Assistant**. Say first, plainly: **"Today this runs on fixed rules, not AI. It says so under every answer. With an AI model switched on, it takes any question, in Telugu too, and the figures still come from the same records."**

Click the example buttons; each answer is checked against the Reports screen.

| # | Question (example button) | Answer you will see |
|---|---|---|
| 11 | `Tell me about case 3374/2025` | Korukonda, registered 01-01-2025; 7-B r/w 8-A; nobody named (UDC); 400 L of illicitly distilled liquor seized; documents prepared in u-FIR. |
| 12 | `What is the punishment under section 8-B of the Prohibition Act?` | Sale, import, export or transport of illicitly distilled liquor; 1 to 8 years and a fine of at least Rs 2 lakh (Rs 5 lakh for a second offence); 396 cases at this station; link to the official text; a note that the department's legal cell has not yet reviewed u-FIR's list. |
| 13 | `How many cases under section 7-B in 2026?` | 246 cases, with "How this was worked out". |
| 14 | `Compare October 2026 with October 2025` | 33 cases against 13: 154% more. |
| 15 | `Accused waiting more than 180 days for arrest` | 152 of the 225 still to be arrested, longest waiting first (662 days). |

Point at the line under each answer: **"Answered by fixed rules (no AI)"** and the steps taken ("looked up the case", "counted the cases").

If there is time, one more as head office (sign in as **Commissioner's Office (State)**): `Which station has the most cases?` gives Rajamahendravaram (South) 781, Chintalapudi 711, Korukonda 710, out of 5,098.

## Part 4. Village forecast and the Evaluation page (1 min 15 s)

| # | Where | What to do | What to say |
|---|---|---|---|
| 16 | Villages & forecast | Click **Villages & forecast**, then **Gadarada**. | "32 cases, almost 12,000 litres, 6 accused still to be arrested. A 78% chance of at least one case in November 2026, with the reasons listed. If a case happens, it is most likely fermented jaggery wash: 70%, from its 23 cases in the last year. With 22 months of data we cannot yet confirm a seasonal pattern, and the page says so." |
| 16a | Hotspot map | Click **Hotspot map**, then **Next month's forecast**. Click the Gadarada circle. | "The same forecast on the map: the darker and bigger, the more likely. Each circle says what kind of crime to expect." |
| 17 | Evaluation | Click **Evaluation**. | "We tested ourselves on your data. The load matches your sheet. Section suggestions: first choice right in 86% of cases, right within three in 98%. The forecast is about 3.8 times better than chance, but a simple rule does as well for the top 20 villages. The kind of crime to expect was right first time in 55% of cases, against 37% for a simple rule. We show that openly." |

## Part 5. What the test data cannot show (1 minute)

Sign out. Sign in with **SHO, Palasa** (`sho_skl01`) in the **Sample data** box.

| # | Where | What to do | What to say |
|---|---|---|---|
| 18 | Search | Type `89/2026` and open the case. | "Your test data masks the names of accused, so it cannot show repeat offenders. This made-up data shows what the system does once real names are available." |
| 19 | Person: Kurra Ramesh | Click the accused. | "One man, written many ways across 16 cases, recognised as one. His network and risk are shown with reasons." |
| 20 | Audit trail | (If time) Sign in as **Commissioner's Office (State)** in the Sample box. Click **Audit trail**. | "Every action is recorded, including every question asked of the Assistant. A change to any entry shows up when the chain is checked." |

## More Assistant questions that work (department test data)

As **SHO, Korukonda** (checked 10 December 2026):

| Question | Answer |
|---|---|
| `Which villages had the most cases in 2026?` | Gadarada 21, then Bobbillanka, Butchempeta 12 each (61 villages, 273 cases) |
| `How many litres of illicit liquor were seized this year?` | 1,875 L in 132 cases (2026, the year of the last record) |
| `Tell me about Gadarada village` | 32 cases, 11,963.2 L, 20 accused (6 still to be arrested), forecast 78% |
| `Cases by month in 2026` | Jan 25, Feb 26, Mar 22, Apr 29, May 20, Jun 38, Jul 22, Aug 29, Sep 29, Oct 33 |
| `Which villages are likely to have cases next month?` | Gadarada 78%, Burugupudi 72%, Kanupuru 68% … |
| `Explain section 8B` | Same as 8-B (the register's way of writing it) |

As **Commissioner's Office (State)**:

| Question | Answer |
|---|---|
| `How many cases in Eluru district in 2025?` | 1,356 |
| `How many cases at Rajamahendravaram?` | Asks back: North or South? (it never guesses) |
| `How many cases at Xyzpuram?` | "I do not recognise 'xyzpuram' …" (it never answers with the overall total) |

On the sample data: `Repeat offenders in Tarlakota village?`, `Show networks`, `AP39WY0326` (a vehicle number).

The fixed rules do not understand free questions outside these types, or Telugu on the department data; they say so and list what they can answer. That is what the AI model adds.

## If asked, say plainly

**The three questions to be ready for**

- **"Is the FIR signed digitally?"** Not yet. Today the FIR is finalised in u-FIR (locked, with a fingerprint in the audit trail) and then printed and signed by hand. Signing it digitally is a short piece of work once you tell us which method the department uses: Aadhaar e-Sign or a DSC token. That is one of our questions for you.
- **"Is this AI?"** Today, no AI model is running. The Assistant, the papers and the suggestions run on fixed rules and your own register, on this laptop, free. The AI model is built in and tested with a stand-in, and can be switched on in five minutes, with a spending limit that stops it at $1. We have not switched it on because it sends the question and the records it looks up to a cloud service, and we need your permission for that first. Every Assistant answer says on screen whether rules or AI answered.
- **"One figure differs from your sheet."** Your sheet's "Total" row for the numbers column says 2,366, but its rows add up to 2,369.07. Everything else matches exactly: 5,098 cases, litres, kilograms, vehicles and station counts. We load the rows as given and report the difference rather than hide it.

**Others**

- **"Does AI write the charge sheet?"** No. It is your format with the case's details placed in it by fixed rules, so nothing is invented. An AI model can draft the one paragraph telling what happened, for the officer to edit; that is built, with a check of every figure in it, but not switched on.
- **"Why is some data made up?"** Your test data masks names and has no fathers' names or ages, so repeat offenders and networks cannot be worked out from it. The sample data is kept separate and marked on every screen.
- **"How accurate is the forecast?"** Modest. See step 17. It needs more years and more stations. The kind of crime to expect is right first time in 54.6% of cases, against 36.7% for a simple rule: useful for planning, wrong almost half the time.
- **"Is the case brief AI?"** Not today. The papers are read by an offline text reader, and the brief is put together by fixed rules from the papers' own words, so nothing is invented and each fact shows the paper it came from. The AI model can write the brief in plain words once you allow it; it is built and checked, but switched off. It has been tried only on our made-up folder.
- **"Is it really reading line by line?"** The reader finishes a page in a second or two. The screen then replays what it found, line by line and at the places it found them, so that you can follow it. The boxes and the text are what it really read.
- **"Can it read our handwritten papers?"** Not yet. It reads typed or printed English papers, scanned or photographed, on the laptop with no internet. Handwriting and Telugu need a different reader; you said handwriting is a later stage. Whatever it reads, the officer checks before saving.
- **"Can the audit trail be altered?"** A changed or deleted entry is detected. It is not prevented: a pilot would keep a copy of the fingerprints outside the system so that nobody inside can rewrite them.
- **"Will it take 300 users?"** Not tested. The prototype runs on one laptop. A pilot would move it to a proper database and server.
- **"Do the papers follow our formats?"** Yes, all of them, from the two sets you sent (4 and 10 December). Two things to settle: your remand report and charge sheet still cite Cr.P.C. sections, so for now our papers print the BNSS sections with a note of what your format said, for your legal cell to confirm, and the Arrest Card and Special Report are in our own layout until you send your formats.

## Before the demo

- The demo database holds one test case entered on 9 December (Korukonda 5076/2026), so the next case in part 1 gets crime number **5077**. Each run of part 1 adds one sample-marked case at Korukonda, so after a rehearsal the number will be 5078 and so on. That is expected; say whatever number appears.
- Part 1 was checked end to end on a copy of the demo database on 10 December 2026 (28 checks, through the same requests the screens send): crime number 5077, the entered details on the FIR, the edit shown on the redone FIR, case diary, charge sheet and three Word files, the lock after finalising, the later arrest, and the department's totals unchanged (5,098; Korukonda 710). Rehearse it once in the browser as well.
- Do not type sample figures into the destruction proposal before the demo unless you want them to stay: they are saved.
- The sample case folder is also on the laptop, in the project folder as **Sample case folder**, if you prefer to show **Choose a folder** and pick it yourself. Starting a case from it saves one more Sample case.
- The five test pictures for step 2a are also in the project folder as **Sample scans**, if you prefer to show **Upload a scan or photo** and pick one yourself. All are made up and marked SAMPLE.
- Step 2a saves a case too, also marked Sample. If you do both 2 and 2a, the numbers are 5077 and 5078. The first scan after starting the server takes a few seconds longer while the reader loads.
- Assistant answers do not change the records, but every question is written to the audit trail.
- If the map shows grey squares, the laptop has no internet. Everything else still works.
- If Claude has been switched on for a test, decide before the demo whether to leave it on. The header chip shows which.
