# u-FIR demo walkthrough (10 minutes)

Updated 11 December 2026 (new: review-meeting brief, season calendar, patrol planner, "taken out" view, map kept on the laptop, handwritten and Telugu papers read by the AI model; marked **New** below). The order follows what the Deputy Commissioner asked for in the orientation call. Part 1 is the journey he described as a good demo: enter the details, see them captured correctly, generate the FIR at a click, edit it, then the case diary and the charge sheet. Then come the review-meeting counts, then questions in plain words, then the village forecast and how well it all works.

| Part | What | Time | Clock at end |
|---|---|---|---|
| 1 | Enter a case, FIR at a click, edit, case diary and charge sheet | 4 min | 4:00 |
| 2 | Review meeting: the brief, the counts, the season calendar | 2 min | 6:00 |
| 3 | Ask the Assistant | 1 min 15 s | 7:15 |
| 4 | Village forecast, patrol planner and the Evaluation page | 1 min 45 s | 9:00 |
| 5 | What the test data cannot show | 1 min | 10:00 |

Rehearse it twice with a timer. To make room for the new steps: in part 1 skip step 5d (say "the case diary came with the FIR") and in part 3 ask three questions, not five (11, 13 and 15). If time runs short, drop part 5 and say one sentence about it.

## Start

- **To practise:** double-click `start_rehearsal.bat` in the project folder. It starts u-FIR on a fresh copy of the demo database, so the cases you register while practising never reach the demo database. Every start makes a new copy, so the next crime number at Korukonda is 5080 every time.
- **On the day:** double-click `start_demo.bat`. It starts u-FIR on the demo database itself.

Close the black window to stop u-FIR; only one of the two can run at a time. Open http://127.0.0.1:8000 in Chrome. The sign-in page has two boxes:

- **Department test data:** the department's own 5,098 cases. Use this for parts 1 to 4.
- **Sample data (made up):** used only for part 5, to show what the test data cannot.

The map background for both districts is kept on the laptop, so the maps work without internet (zoomed in closer than a town, the background gets blurred instead of sharper; with internet it is sharp).

**The AI model is switched on** (`UFIR_LLM_PROVIDER=claude`, approved, limit $5.00; see `switching_on_claude.md`). The header chip shows the model and what has been spent, not "AI: off". Three steps use it:

- **The handwritten and Telugu pictures (2b, 7b++).** Every picture offered under **Test pictures** has been read before, so it comes back from the cache: instant, free, and it works with the internet unplugged. Do not read a picture that is not in that list during the demo; a new one is a live call of about half a minute.
- **The Assistant (part 3).** Every question is a live call of a few seconds. It is not cached, so rehearsing does not make it faster. If it fails, the fixed rules answer and the screen says so.
- **The section suggestions.** The candidates and the evidence come from your register. The model may reorder them and rewrites the reason under each one. Any failure of the model (limit, network, timeout) falls back to the register's own ranking without interrupting the save.

## Part 1. Enter a case, FIR at a click, edit, case diary and charge sheet (4 min 15 s)

Sign in with **SHO, Korukonda** (`sho_eg02`). Say first: **"This is the journey you described in the call: enter the details, the FIR at a click, edit it, then the case diary and the charge sheet."**

| # | Where | What to do | What to say |
|---|---|---|---|
| 1 | Dashboard | Point at 710 cases, 694 accused, 225 still to be arrested. | "This is your test data for Korukonda station, loaded as given. The officer sees only their own station." |
| 2 | Register a case | Click **Register a case**, then **Fill a sample case**. | "The SHO enters the case once. For the demo I fill it with made-up values, and the system marks it as a sample so it is never counted with your register." |
| 2a | Optional: a case from a scanned paper | Click **Read an FIR**. Under **Test pictures**, click **FIR phone photo**. Watch for about 8 seconds, then click **Start a case from this**. | "Most FIRs today exist on paper. Here is a photo of one, taken with a phone. It is read on this laptop, line by line: each box is a line it found, the text appears on the right, and the names, property, vehicle and sections appear as their lines are read. Amber would mean it is less sure. Then the Register form opens already filled, for the officer to check." |
| 2b **New** (optional, needs the AI model on) | Read an FIR | Click **Read an FIR**. Under **Test pictures**, click **FIR handwritten Telugu** (marked "Read by the AI model"). Wait for the reading (a few seconds, as it was read once before; about half a minute for a new paper). Point at the Telugu lines on the right, then at **Struck out on the paper**, then scroll to the English version and **What was found**. | "This FIR is handwritten in Telugu. The offline reader cannot read Telugu, so this page goes to the AI model. It writes out every line as it is on the paper, in Telugu, and an English version that the rest of u-FIR works on. It noticed that 120 litres was struck out and 150 written. Every figure in the English version is checked against the Telugu writing; any that is not there would be shown in red. The names, property, vehicle and sections are picked out, and **Start a case from this** fills the form as before. The officer checks it against the paper; it is marked as read by the AI model." |
| 3 | Same form: Sections of law | Point at the first suggestion and its two bars. | "For illicitly distilled liquor, this station charged 7-B read with 8-B in 312 of 322 earlier cases. The suggestion comes from your own register. The officer can pick another or type their own." |
| 4 | Same form | Click **Save and generate the FIR and documents**. | "The crime number is the next number of the station: 5080. Nothing was typed twice." |
| 5 | Case page: Documents, **FIR** | Point at the accused's name and father's name, the place and the time 06:30 hrs. | "What the SHO typed is on the FIR, in the format you sent us. Blanks are what the officer still has to write; square brackets are notes to the officer." |
| 5a | Case page: Documents | Open the **Document** list and read out the papers. Pick **Special report** and point at the orange box. Say one sentence only. | "Nine papers from one entry: FIR, grounds and intimation of arrest, remand report, letter to the Chemical Examiner, vehicle confiscation, case diary. Two have no format from you yet, the Special Report and the Arrest Card; the orange box says they are in our layout." |
| 5b | Case page | Click **Edit the entry**. Change the time of occurrence to **07:45 hrs**. Click **Save changes and redo the documents**. | "Suppose the SHO typed the time wrong. Until the FIR is finalised, anything can be changed." |
| 5c | Case page: Documents, **FIR** | Point at **07:45 hrs**. | "The FIR and every other paper were redone from the corrected entry. A paper the officer has corrected by hand is kept, not overwritten." |
| 5d | Case page: Documents, **Case diary, Part I** | Pick it from the list. | "The first case diary came with the FIR, in your Case Diary Part I format." |
| 5e | Case page: Documents, **Charge sheet** | Pick **Charge sheet**, click **Generate**, then click **Word file** and open the download. | "The charge sheet is made when the investigation is complete: your format, with the accused, the seizures, the witnesses and the material objects from the case, filled by fixed rules, so nothing is invented. Every paper is also a Word file on your paper size and font, for the officer to correct and print." |
| 6 | Case page | Click **Finalise the FIR**, then **OK**. Point at the green note: the **Edit the entry** button has gone. | "Now it is locked. The lock and a fingerprint of the FIR text go into the audit trail." |
| 7 | Case page: After registration | Choose **Accused arrested**, pick A2, click **Record**. | "A2 had escaped. When he is arrested later, the officer records it here. The same place takes the charge sheet, confiscation and auction." |

If time runs short in Part 1, drop step 7 and say it in one sentence at step 9.

> **Saying the accuracy figure correctly (step 3 and step 17).** The 86% and 98% figures were measured on the ranking worked out from your register alone (`evals/sections.py` scores `rank()`). With the AI model on, it may reorder those same candidates and rewrites the reason under each one, so the order on screen is not exactly the order that was measured. Say "the candidates and the evidence come from your own register; we measured that ranking at 86% first time and 98% within three." Do not say the AI model is 86% accurate, and do not claim the screen you are pointing at was the thing measured.

### If you want to show a case brief from a folder of papers (adds about 1 minute)

| # | Where | What to do | What to say |
|---|---|---|---|
| 7a | Case papers | Click **Case papers**, then **Use the sample case folder (8 made-up papers)**. Let it run for about 25 seconds (**Skip the animation** if short of time). | "This is the folder of one case: the FIR and a mediator's statement as scans, the mahazar and the chemical examiner's report as PDFs, the arrest memo and the complainant's statement as Word files, the property sheet in Excel, and the second mediator's statement, handwritten in Telugu. You can see each paper being read and recognised: the first seven on this laptop, the Telugu one by the AI model. On the right, the brief grows with every paper. Watch: when paper 5, the mediator's statement, is read, it flags that he says 25 litres where the others say 30." |
| 7b | Same screen: the brief | Point at the paragraph, then **Needs attention**. | "u-FIR reads them together. Here is the case in one paragraph, who is who, and a timeline. And it checks the papers against each other: the mediator says 25 litres where every other paper says 30, including the second mediator's Telugu statement. The remand report and the vehicle owner's papers are not in the folder. That is what a charge sheet would be returned for." |
| 7b++ **New** | Same screen | Click the thumbnail of paper **8**. | "The Telugu statement, as the AI model read it: the writing on the left in Telugu, and the checks on the right. It is marked as read by the AI model, for the officer to check against the paper." |
| 7b+ | Same screen | Click a small paper number next to any fact, for example the **5** in the property table. | "Every fact says which paper it came from. Click the number and the paper itself opens, with the lines it was read from marked." |
| 7c | Same screen | Point at the grey **Write it with AI** button. | "Today this is done by fixed rules, and it says so. With the AI model switched on, it also writes the brief in its own words, and every figure it writes is checked against the papers." |

## Part 2. Review meeting: the brief, the counts, the season calendar (2 minutes)

| # | Where | What to do | What to say |
|---|---|---|---|
| 7z **New** | Dashboard | Click **Review-meeting brief**. Read out the first line and the **Arrests pending** line. Point at one green stamp and its "Where to check". | "You said you want to run review meetings from this, without disturbing the field offices. This is the page a review would open with. 90 cases in the last 90 days, up 14% from 79. 225 accused still to be arrested; the longest pending is from 8 January 2025, 662 days. Every line is counted from your register and says where to check it. Nothing is worded by AI; the one forecast line is stamped as a forecast." |
| 8 | Reports | Click **Reports**. Change "Cases by" to **Section**. Then change it to **Month** and point at the chart. | "607 cases under section 7-B at this station. The total stays 710: cases entered in u-FIR are kept apart unless you tick this box, so the figures match your register. The chart shows the same figures; this menu switches it to litres seized or accused." |
| 9 | Reports: second tab | Click **Accused still to be arrested**. | "225 accused, oldest first. The one we just arrested is not in this list." |
| 10 | Reports: fourth tab | Click **Destruction proposal**. Set From 1 January 2026, To 31 January 2026. | "One proposal to the Deputy Commissioner for all the cases of the period, in your format: 16 cases, 186 litres. The SHO types the sample drawn; the balance is worked out." |

| 10a **New** | Reports: third tab | Click **Season calendar**. Point at the **June** box of the first row (dark border), then at **April** in the Fermented Jaggery Wash row. Point at one box so the sentence under the table changes. Then point at **What repeated**. | "You asked: at what part of the year, what crime, in which area. Each box is one month: 2025 and 2026 side by side. Red means above this station's usual level, blue below. A dark border means it was above usual in both years. For Korukonda: June, 52 and 38 cases against a usual 36 and 27; and jaggery wash in April, 24 and 18. Three of the five rows show no repeat, and the screen says that too: two years is twice, not yet a proven season. November and December are in the register only once." |
| 10b **New** (if time) | Same screen | Sign in as **Commissioner's Office (State)**, open **Reports > Season calendar**, click **Station**. | "For head office, one row per station. Chintalapudi in January, Korukonda and Rajamahendravaram (North) in June, Nuzvid in April and June were above usual in both years. The other ten stations show no repeat yet." |

## Part 3. Ask the Assistant (1 min 15 s)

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

## Part 4. Village forecast, patrol planner and the Evaluation page (1 min 45 s)

| # | Where | What to do | What to say |
|---|---|---|---|
| 16 | Villages & forecast | Click **Villages & forecast**, then **Gadarada**. | "32 cases, almost 12,000 litres, 6 accused still to be arrested. A 78% chance of at least one case in November 2026, with the reasons listed. If a case happens, it is most likely fermented jaggery wash: 70%, from its 23 cases in the last year. With 22 months of data we cannot yet confirm a seasonal pattern, and the page says so." |
| 16a | Hotspot map | Click **Hotspot map**, then **Next month's forecast**. Click the Gadarada circle. | "The same forecast on the map: the darker and bigger, the more likely. Each circle says what kind of crime to expect." |
| 16b **New** | Hotspot map, still on **Next month's forecast** | In **Patrol planner**, leave 5 teams and 5 km. Click **Place 5 teams where the forecast is highest**. Point at the three figures, then at the dashed circles. | "You asked where to concentrate the force next month. Five teams, each covering 5 km: placed here, they cover 79 of the station's 103 villages, 76% of next month's forecast, and the places where 235 of the last year's 318 cases happened. Change it to three teams or ten and it recounts. It is arithmetic on the forecast, with straight-line distance; real patrol beats would replace that." |
| 17 | Evaluation | Click **Evaluation**. | "We tested ourselves on your data. The load matches your sheet. Section suggestions: first choice right in 86% of cases, right within three in 98%. The forecast is about 3.8 times better than chance, but a simple rule does as well for the top 20 villages. The kind of crime to expect was right first time in 55% of cases, against 37% for a simple rule. We show that openly." |

## Part 5. What the test data cannot show (1 minute)

Sign out. Sign in with **SHO, Palasa** (`sho_skl01`) in the **Sample data** box.

| # | Where | What to do | What to say |
|---|---|---|---|
| 18 | Search | Type `89/2026` and open the case. | "Your test data masks the names of accused, so it cannot show repeat offenders. This made-up data shows what the system does once real names are available." |
| 19 | Person: Kurra Ramesh | Click the accused. | "One man, written many ways across 16 cases, recognised as one. His network and risk are shown with reasons." |
| 19a **New** | Same person page: Connections | Click **What if this person is taken out?** Then **Put this person back**. | "This man is linked to ten others through shared cases, vehicles and phone numbers. Take him out of the picture: the other ten stay linked, so arresting him alone does not break the group, and it names who then sits between the most people: Nalla Mahesh. This is counting on recorded links, not a prediction. It runs on made-up people because your test data masks names." |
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

- **"Is the season calendar a prediction?"** No. It is the register counted by month, 2025 beside 2026. "Above usual" means at least a quarter above that row's monthly average of the same year, and at least 3 cases more. A dark border means that happened in both years. With 22 months, each month is seen twice at most (November and December once), so a repeat is worth watching, not a proven season. The forecast for next month is a separate screen, tested on the Evaluation page.
- **"How were the patrol teams placed?"** Each team goes to the village that adds the most forecast not already covered by an earlier team, counting every village within the chosen distance in a straight line. No new prediction is made.
- **"Does the map need internet?"** No. The background for East Godavari and Eluru is kept on the laptop. It is OpenStreetMap, credited on the map.
- **"Is the FIR signed digitally?"** Not yet. Today the FIR is finalised in u-FIR (locked, with a fingerprint in the audit trail) and then printed and signed by hand. Signing it digitally is a short piece of work once you tell us which method the department uses: Aadhaar e-Sign or a DSC token. That is one of our questions for you.
- **"Is this AI?"** Mostly fixed rules: the register, the papers, the suggestions and the reports run on this laptop, free. The AI model (Claude) is used where rules cannot work: handwritten and Telugu papers, and, when switched on, the Assistant's answers and plain-words drafts. The header chip says whether it is on and how much has been spent; a spending limit ($2.00) stops it. When it is used, the question or the page picture goes to a cloud service, which needs the department's permission before any real paper is sent. Every answer and every reading says on screen whether rules or the AI model produced it.
- **"One figure differs from your sheet."** Your sheet's "Total" row for the numbers column says 2,366, but its rows add up to 2,369.07. Everything else matches exactly: 5,098 cases, litres, kilograms, vehicles and station counts. We load the rows as given and report the difference rather than hide it.

**Others**

- **"Does AI write the charge sheet?"** No. It is your format with the case's details placed in it by fixed rules, so nothing is invented. An AI model can draft the one paragraph telling what happened, for the officer to edit; that is built, with a check of every figure in it, but not switched on.
- **"Why is some data made up?"** Your test data masks names and has no fathers' names or ages, so repeat offenders and networks cannot be worked out from it. The sample data is kept separate and marked on every screen.
- **"How accurate is the forecast?"** Modest. See step 17. It needs more years and more stations. The kind of crime to expect is right first time in 54.6% of cases, against 36.7% for a simple rule: useful for planning, wrong almost half the time.
- **"Is the case brief AI?"** No. The typed papers are read by an offline text reader (the handwritten Telugu statement by the AI model, and marked so), and the brief is put together by fixed rules from the papers' own words, so nothing is invented and each fact shows the paper it came from. The AI model can write the brief in plain words once you allow it; it is built and checked, but switched off. It has been tried only on our made-up folder.
- **"Is it really reading line by line?"** The reader finishes a page in a second or two. The screen then replays what it found, line by line and at the places it found them, so that you can follow it. The boxes and the text are what it really read.
- **"Can it read our handwritten papers?"** Yes, with the AI model, in Telugu and English. Typed or printed English is read on the laptop with no internet. Handwriting and Telugu go to the AI model, about half a minute and about 10 cents a page. It writes out each line as it is on the paper, marks the words it is unsure of and anything struck out, and every figure in its English version is checked against the writing. It has been tried only on our made-up pages (two Telugu FIR pictures, one English, one Telugu statement), all read correctly; your real papers, with real handwriting, will be harder, and that is what a pilot would measure. Whatever it reads, the officer checks before saving. Without the AI model, the screen says so and offers the offline reader, which cannot read Telugu.
- **"Can the audit trail be altered?"** A changed or deleted entry is detected. It is not prevented: a pilot would keep a copy of the fingerprints outside the system so that nobody inside can rewrite them.
- **"Will it take 300 users?"** Not tested. The prototype runs on one laptop. A pilot would move it to a proper database and server.
- **"Do the papers follow our formats?"** Yes, all of them, from the two sets you sent (4 and 10 December). Two things to settle: your remand report and charge sheet still cite Cr.P.C. sections, so for now our papers print the BNSS sections with a note of what your format said, for your legal cell to confirm, and the Arrest Card and Special Report are in our own layout until you send your formats.

## Before the demo

- The demo database holds one unfinished test case entered on 9 December (Korukonda 5076/2026; do not open it in the demo) and three finished ones from testing (5077 to 5079), so the next case in part 1 gets crime number **5080**. Practise with `start_rehearsal.bat`: it works on a copy, so the demo database stays at 5080. If you practise on the demo database itself, each run of part 1 adds one sample-marked case and the number moves on; say whatever number appears.
- Part 1 was checked end to end on a copy of the demo database on 10 December 2026 (28 checks, through the same requests the screens send): crime number 5077, the entered details on the FIR, the edit shown on the redone FIR, case diary, charge sheet and three Word files, the lock after finalising, the later arrest, and the department's totals unchanged (5,098; Korukonda 710). Rehearse it once in the browser as well.
- Do not type sample figures into the destruction proposal before the demo unless you want them to stay: they are saved.
- The sample case folder is also on the laptop, in the project folder as **Sample case folder**, if you prefer to show **Choose a folder** and pick it yourself. Starting a case from it saves one more Sample case.
- The test pictures for steps 2a and 2b are also in the project folder as **Sample scans** (01 to 05 typed, 06 to 08 handwritten in English, 09 and 10 handwritten in Telugu), if you prefer to show **Upload a scan or photo** and pick one yourself; for 06 to 10, tick **Handwritten or in Telugu** first. All are made up and marked SAMPLE.
- **New.** The AI readings of test pictures 08, 09 and 10 and of the Telugu statement in the sample case folder were made on 11 December and are kept on the laptop, so showing them again costs nothing and takes a few seconds, even without internet, as long as the AI model is switched on in `.env`. Test pictures 06 and 07, or any other paper, go to the AI model afresh: about half a minute and 7 to 11 cents each. If the AI model is off, step 2b shows a message and offers the offline reader, and paper 8 in the case folder cannot be read (the brief then lists the second mediator's statement as missing).
- Step 2a saves a case too, also marked Sample. If you do both 2 and 2a, the numbers are 5080 and 5081. The first scan after starting the server takes a few seconds longer while the reader loads.
- Assistant answers do not change the records, but every question is written to the audit trail.
- The maps work without internet for both districts. If a part of the map is grey, it lies outside the area kept on the laptop and there is no internet; everything else still works.
- The brief, the season calendar and the patrol planner run on the department's register. The "taken out" view runs on the sample data only, because the register masks names.
- If Claude has been switched on for a test, decide before the demo whether to leave it on. The header chip shows which.
