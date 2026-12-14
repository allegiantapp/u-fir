# u-FIR presentation: slide-by-slide content

Prepared 10 December 2026 for the presentation to the hackathon jury and the officers of the AP Prohibition & Excise Department. Application reference: APP_FEA97546A681AB6A (shortlisted).

---

## Instructions for the AI tool that builds the slides

Please turn the content below into a slide deck, one slide per "Slide" section, in the same order.

1. **Keep every number exactly as written.** Do not round, convert or "improve" any figure (for example, keep 86.1%, 3.8 times, 5,098, 7,61,169.946 litres). These figures will be checked against the department's own data.
2. **Do not add claims.** Do not add words such as "revolutionary", "best in class", "100% accurate", "fully automated" or comparisons with other products. Nothing here was compared with other products.
3. **Keep the honest notes.** Where a slide says something is "not yet built", "switched off", "sample data" or "modest", keep that wording. The audience includes the department that owns the data.
4. **Keep the bullets short.** Use the bullets as the slide text. Put the "Say" text in the speaker notes, not on the slide.
5. **Pictures:** where a slide says "Screenshot", leave a clearly marked placeholder with that caption; the presenter will paste the screenshot from the app.
6. **Style:** clean and official, suitable for a government department. Suggested colours: deep red or maroon with cream and dark grey. Plain fonts. No cartoon or stock images of police or handcuffs.

---

## Slide 1. Title

**u-FIR: one entry, every paper, every count**

- AI-Enabled Unified FIR for the AP Prohibition & Excise Department
- A working prototype, built on the department's own test data
- Application APP_FEA97546A681AB6A

**Picture:** the u-FIR sign-in page or dashboard.

**Say:** "We built a working system, not a design. Everything you will see runs today on this laptop, on your own test data of 5,098 cases."

---

## Slide 2. The problem

**The same case is written again and again, and the counts are done by hand**

- 208 excise stations. Each case needs the FIR plus several more papers: arrest forms, remand report, letter to the chemical examiner, case diary, charge sheet. Each is typed separately, with the same details again.
- Review meetings need counts such as "cases at this station under this section". Today these are put together by hand and must match the department's figures.
- What happens after the FIR (later arrests, confiscation, auction) is hard to follow.
- Officers cannot easily see which villages are likely to have cases next month, or which crime is common where.
- Records are written differently at each station, in English, Telugu or both, so finding a repeat offender means reading files by hand.

**Say:** "In the orientation call the Deputy Commissioner asked for one thing first: the SHO enters the case once, and the FIR and the other papers come from that entry, with counts that match the department's own."

---

## Slide 3. Our solution in one picture

**Enter once. Everything else comes from that entry.**

- The SHO enters the case once in a simple form.
- u-FIR gives the crime number, suggests the sections of law, and prepares the FIR and every other paper in the department's own formats, as Word files too.
- The same entry feeds the review-meeting reports, the Assistant (questions in plain words), the village profiles and next month's forecast.
- Every action is recorded in a tamper-evident audit trail.
- Each officer sees only their own station; district and head office see more.

**Picture:** a simple diagram. Centre: "Case entry (once)". Arrows out to: "FIR and papers", "Reports", "Assistant", "Village forecast", "Audit trail".

**Say:** "One entry, many uses. Nothing is typed twice."

---

## Slide 4. All the steps on one slide

**The journey of one case through u-FIR**

1. **Load** the department's register (5,098 cases, counts checked against the sheet)
2. **Register** a new case, typed or started from a scanned paper: the crime number is given automatically
3. **Suggest** the sections of law, learned from the station's own past cases
4. **Prepare** the FIR and all papers in one click, in the department's formats
5. **Finalise** the FIR: locked and recorded in the audit trail
6. **Track** what happens after: later arrests, charge sheet, confiscation, auction
7. **Report** for review meetings: any count, matching the department's figures
8. **Ask** questions in plain words: the Assistant
9. **Forecast** next month by village, with the reasons and the kind of crime to expect, on a list and a map
10. **Connect** people and networks (shown on sample data, because the test data masks names)

**Picture:** a horizontal flow of the ten steps with small icons.

**Say:** "I will take you through each step, and then show it live."

---

## Slide 5. Step 1: Load the department's register

**Your data, loaded as given, and checked**

- The department's test register: **5,098 cases, 14 stations** in East Godavari and Eluru, **January 2025 to October 2026**.
- Every row loaded; none left out. The counts match the sheet exactly:
  - **5,098** cases, and the same count for each of the 14 stations
  - **7,61,169.946** litres, **33,304.07** kg, **230** vehicles
- The sections of law written in many different ways ("7B r/w 8B", "7 (B) r/w 8(B)") are read as one charge.
- One difference was found inside the sheet itself: the "Total" row of the numbers column says **2,366**, but its rows add up to **2,369.07**. We report it and change nothing.
- Names of accused are masked in the test data, so they are never treated as real people.

**Picture:** Screenshot: the Evaluation page, "load check" table.

**Say:** "Before building anything on your data, we proved the data was loaded exactly. Every figure matches your sheet."

---

## Slide 6. Step 2: Register a case

**The SHO enters the case once**

- One form: station, date, kind of crime, place, accused, property seized, vehicles, facts, complainant, investigating officer.
- The **crime number is given automatically**: the next number of that station for the year.
- Tested: eight officers saving at the same moment all get different numbers, with no gaps.
- The entry stays a draft until the SHO finalises it, so mistakes can be corrected first.
- **Or start from a paper:** upload a scan or photo of a typed report. It is read on the laptop, with no internet, and fills the form. In our made-up sample it filled the village, sections, both accused, the seizures and the vehicle. The officer checks every field; the scan is kept with the case.
- Honest limit: it reads printed English. Handwriting and Telugu are not read yet.
- **A brief from the whole case folder:** upload all the papers of a case (FIR, mahazar, arrest memo, statements, chemical examiner's report, property sheet). u-FIR recognises each and writes a brief: who is who, a timeline, and where the papers disagree. In our made-up folder of **7** papers it found the mediator's **25 L** against **30 L** in every other paper, and the **3** papers a charge sheet still needed. Put together by fixed rules today; the AI version is built and switched off.

**Picture:** Screenshot: the "Register a case" form, and the form filled from the sample scan with its yellow "check every field" box.

**Say:** "This is the only typing the officer does. In the demo the next Korukonda number is 5077."

---

## Slide 7. Step 3: Suggest the sections of law

**Suggestions learned from the station's own practice**

- u-FIR looks at what was charged in similar earlier cases at that station and across the state.
- Example: for illicitly distilled liquor at Korukonda, "7-B r/w 8-B" was charged in **312 of 322** earlier cases.
- Suggestions come only from a checked list of sections verified against the official Acts.
- It points out when stations differ: Chintalapudi charges "7-A r/w 8(e)" where most stations charge "7-B r/w 8-B".
- **Tested fairly** on 837 cases from July to October 2026, each using only cases registered before it:
  - first suggestion correct in **86.1%**
  - correct within the first three in **98.2%**
- The officer always decides; every decision is recorded.

**Picture:** Screenshot: section suggestions with the two bars.

**Say:** "The system learns from how your own officers charge cases. It does not decide; it helps."

---

## Slide 8. Step 4: The FIR and all papers in one click

**Every paper in the department's own format, from the same entry**

- The **FIR** and **nine other papers** in the formats the department sent (4 and 10 December): grounds of arrest, intimation of arrest, notice to appear, remand report, letter of advice to the chemical examiner, Case Diary Part I, charge sheet, vehicle confiscation proposal, destruction proposal.
- Papers are made only when needed: a remand report when someone is arrested, a confiscation proposal when a vehicle is seized.
- Each paper is also a **Word file** on the department's paper size and font, for correcting and printing.
- Blanks ("____") are details the records do not hold, for the officer to fill. Nothing is invented.
- Two papers named in the remand report, the **Arrest Card** and the **Special Report**, have no department format yet. u-FIR prepares them in its own layout, with a clear warning box on screen and on paper, until the department's formats arrive.

**Picture:** Screenshot: the Documents panel, and one Word file next to it.

**Say:** "Hours of typing become one click. And where we did not have your format, the paper says so plainly."

---

## Slide 9. Step 5: Finalise, and the audit trail

**Locked, recorded, and checkable**

- "Finalise the FIR" locks the entry and the FIR, recording who did it and when.
- Every action (entry, edit, finalise, each paper, each question asked of the Assistant) is written to an audit trail.
- Each audit entry carries a digital fingerprint (SHA-256) of the entry before it. If anyone changes or deletes an entry, the check shows exactly where.
- Honest limit: this **detects** tampering; it does not prevent it. A pilot would keep a copy of the fingerprints outside the system.
- Not yet built: **digital signature** of the FIR. Today it is printed and signed by hand. We need to know which method the department uses (Aadhaar e-Sign or a DSC token).

**Picture:** Screenshot: the audit trail with "chain verified".

**Say:** "Nothing can be changed quietly."

---

## Slide 10. Step 6: Track what happens after the FIR

**The case does not stop at registration**

- On the case page the officer records later steps: an accused arrested later, notice served, remand, bail, samples sent to and report received from the Chemical Examiner, charge sheet filed, property confiscated or auctioned, case disposed by the court.
- When an accused is arrested, they leave the "still to be arrested" list straight away.
- Each step is dated and recorded in the audit trail.
- The department's register has no columns for these later steps, so this history starts from the day u-FIR is used.

**Picture:** Screenshot: "After registration" panel on a case.

**Say:** "In the demo, A2 escaped at the scene. When he is caught, the officer records it here in two clicks."

---

## Slide 11. Step 7: Reports for review meetings

**Any count, matching the department's figures**

- Counts of cases, accused, arrests, litres, kilograms and vehicles, by station, district, kind of crime, Act, section, month, mandal or village, with filters and an Excel download.
- Example at Korukonda: **607** cases under section 7-B out of **710**.
- **225** accused still to be arrested, oldest first.
- Head office sees all 14 stations: **5,098** cases, the same as the department's sheet.
- **Destruction proposal** for a whole period in one paper: Korukonda, January 2026, **16 cases, 186 litres**.
- New cases entered in u-FIR are kept apart unless the officer ticks a box, so the figures always match the department's register.
- A **chart** above every report shows the same figures: by month or year, or the top stations, mandals or villages. One click switches it from cases to litres, accused or vehicles.

**Picture:** Screenshot: Reports, "Cases by month" with the chart.

**Say:** "The figure on the screen is the figure in your register. That is what a review meeting needs."

---

## Slide 12. Step 8: Ask questions in plain words (the Assistant)

**Ask about any case, any section, any place or period**

- "Tell me about case 3374/2025": station, date, sections, seizure (400 litres), accused, papers prepared.
- "What is the punishment under section 8-B?": what it covers, **1 to 8 years** and a fine of at least **Rs 2 lakh**, how often it was charged (**396** cases at Korukonda), with a link to the official text.
- "Compare October 2026 with October 2025": **33** cases against **13**.
- "Accused waiting more than 180 days for arrest": **152** of 225.
- Every answer says how it was worked out, and only uses records the officer is allowed to see.
- It asks back when a question is unclear ("Rajamahendravaram: North or South?") instead of guessing.
- **Honest status:** today the Assistant runs on fixed rules and says so under every answer. With the AI model switched on, it takes any question, in English or Telugu, and the figures still come from the same records.

**Picture:** Screenshot: the Assistant with two answers and the "Answered by" line.

**Say:** "An officer can ask in plain words and get the same figure as the report."

---

## Slide 13. Step 9: Village profile and next month's forecast

**Which crime, where, and when to send the force**

- A page for every village: cases month by month, kinds of crime, sections charged, who detected them, and a map.
- Example: **Gadarada**: **32** cases, about **12,000** litres seized, **6** accused still to be arrested.
- Every village gets a chance of at least one case next month, with its reasons. Gadarada: **78%** for November 2026.
- **Tested fairly** on four months it had not seen (July to October 2026):
  - the top 10% of villages it picked had a case **43.3%** of the time
  - **3.8 times** better than picking at random
- Honest limit: for the 20 highest villages, a simple rule ("most cases in the last three months") does as well. With 22 months of data from 14 stations, the forecast is a starting point. The page also says that a seasonal pattern cannot yet be confirmed.
- **Kind of crime to expect** if a case happens, from the village's own past cases. Gadarada: **Fermented Jaggery Wash 70%**. Tested on **795** unseen cases: right first time in **54.6%**, against **36.7%** for a simple rule ("the most common kind everywhere").
- **Forecast map:** every village coloured High, Medium or Low for next month, with the kind of crime to expect.

**Picture:** Screenshot: the forecast map, and the Gadarada page.

**Say:** "This helps plan patrols. It is a prompt, not proof, and we measured it openly."

---

## Slide 14. Step 10: Repeat offenders and networks (sample data)

**What becomes possible once real names are available**

- The test data masks names, so this is shown on clearly marked made-up **sample data**, kept fully separate.
- One person written many ways (full name, initials, names in a different order, Telugu script) recognised as one, using name, father's name, age, village and phone. A namesake with a different father and age stays a different person.
- Example: **Kurra Ramesh**: **16** cases under different spellings, his network, and his risk score with reasons.
- Results on the sample data (made-up data, so these figures are higher than real records would give):
  - **98.5%** of the links between records of the same person were correct
  - **24 of 24** hidden networks found
  - top 5% of the "likely to be booked again" list correct **93.1%** of the time

**Picture:** Screenshot: the person page for Kurra Ramesh with the network graph.

**Say:** "When the department shares data with names, fathers' names and ages, this works on real records."

---

## Slide 15. What makes u-FIR different

**Built on the department's own data and formats, and measured honestly**

- **Your formats, not ours:** every paper follows the department's own format, and says so where a format has not been received.
- **Your figures, exactly:** counts match the department's sheet to the last litre.
- **Learns from your practice:** section suggestions come from how your own stations charge cases.
- **Tested on data it had not seen,** with the results shown in the app, including where a simple rule does as well.
- **Works offline and at no cost** on one laptop. The data does not leave the machine.
- **Safe by design:** each officer sees only their own station, and every action is in a tamper-evident audit trail.
- **AI is optional and switchable:** a cloud model (Claude) or a model on the department's own machines, only with the department's permission.

**Say:** "We did not chase a big number. We built what the department asked for, on its own data, and showed exactly how well it works."

---

## Slide 16. The AI inside

**Machine learning working today, and a language model ready to switch on**

Working today (machine learning and statistics):
- **Section suggestions** learned from past charging practice: **86.1%** first choice, **98.2%** within three, on 837 unseen cases.
- **Village forecast** (LightGBM, a machine-learning method built from many small decision trees): **3.8 times** better than chance on unseen months, with the reasons for each village.
- **Same-person matching** (probabilistic record linkage) across spellings and scripts: **98.5%** of links correct on sample data.
- **Network finding** (graph analysis): **24 of 24** networks found on sample data.
- **Risk scores with reasons** (LightGBM with SHAP explanations): each score shows why, for example "16 earlier cases, 4 in the last 12 months".
- **Reading scanned papers** (a text-recognition model, PP-OCR, running on the laptop): **99%** confidence on our made-up typed sample. Printed English only.
- **Kind of crime to expect** (statistics on each village's history): **54.6%** right first time against **36.7%** for a simple rule.

Built and ready, switched off until the department agrees (Claude Opus 5.5, or a model on department machines):
- Answer any question in English or **Telugu**.
- Draft the account of the case in the charge sheet and case diary, with u-FIR checking every figure against the entry.
- Write case summaries and explain section suggestions.

**Safeguards:** the model can only use figures from the records; it cannot add a section that is not on the verified list; the officer edits and decides; a spending limit stops it automatically.

**Say:** "Today, the learning comes from your own data. The language model is built in and can be switched on in minutes, once you allow a cloud service or give us a machine to run it on."

---

## Slide 17. How u-FIR can be improved

**Next steps for a pilot**

- **Digital signature** on the FIR (Aadhaar e-Sign or DSC), so there is no manual signing.
- **Switch on the AI model** with the department's permission, or run it on department machines.
- **The department's formats** for the Arrest Card and Special Report, and confirmation of **BNSS** sections in the remand report and charge sheet.
- **More data for a better forecast:** more years and all 208 stations.
- **Data with names, fathers' names and ages,** so repeat offenders and networks work on real records.
- **Telugu screens** checked by a native speaker; **reading handwritten and Telugu papers** (printed English is read today); search by meaning.
- **Scale up:** a proper server and database for about 300 users, department sign-on, security audit, links to other department systems.

**Say:** "Each of these is a known piece of work. Several only need an answer from the department."

---

## Slide 18. Thank you, and four questions for the department

**What we need from you to move to a pilot**

1. Which **digital signature** should the FIR carry (Aadhaar e-Sign, a DSC token, another), and who signs?
2. May a **cloud AI model** be used on real records, or must everything run on department machines?
3. The formats for the **Arrest Card** and the **Special Report**.
4. Should the remand report and charge sheet cite the **BNSS** in place of the old Cr.P.C. sections?

**Thank you.**

**Say:** "Thank you. With these four answers we can move straight to a pilot."
