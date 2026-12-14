# u-FIR briefing questions

Application reference: APP_FEA97546A681AB6A. Updated 10 December 2026. Each question is tied to something the prototype currently assumes.

Some questions below were answered in the orientation call of 19 November and by the test data. Those are marked **Answered**.

If time is short, ask these four first. Each one blocks something the department asked for:

1. **Digital signature.** In the call you said FIRs would be issued online with "no manual signing". Which digital signature should the FIR carry (Aadhaar e-Sign, a DSC token, another), and who signs? Today u-FIR locks the FIR and records a fingerprint of it, then prints it for signature by hand.
2. **Cloud AI permission.** May a cloud AI model (such as Claude) be used on real records, or must everything run on department machines? The AI parts are built but switched off: with a cloud model, the question and the records it looks up are sent to the provider. An on-premises model is the alternative.
3. **Missing formats.** Your remand report lists an "Arrest Card" and a "Special Report" as enclosures, but their formats were not in either set you sent (4 and 10 December). Can we have them? Until then both are in u-FIR's own layout, marked as such on screen and on paper. (Received and built in: FIR, arrest forms, remand report, letter of advice, case diary, charge sheet, vehicle confiscation and destruction proposals.)
4. **BNSS or the old law.** Your remand report and charge sheet formats cite Cr.P.C. sections (50(A), 41(A)). Should papers for cases after 1 July 2024 cite the BNSS sections instead? For now u-FIR prints the BNSS sections (48(1) and 35(3)) with a note of what your format said, for the legal cell to confirm.

Then, if there is time:

5. Which queries does the department want for review meetings? (The Assistant and the Reports screen answer counts by station, section, Act, period, village and kind of crime today.)
6. Can we have some data with names, fathers' names and ages, so repeat offenders can be shown on the department's own data?

## 0. Questions from loading the test data (9 December)

We loaded all 5,098 cases. Counts per station, litres, kilograms and vehicles match the sheet.

- **One total differs inside the sheet.** The "Total" row of the numbers column says 2,366. Its rows add up to 2,369.07. Which is right?
- **Masked names.** One label, such as "Test Accused-1281", appears in many unrelated cases. Is that only the masking, or does it mean something? Will the real data carry father's name and age, as said in the call?
- **Sections differ by station.** For illicit liquor, Chintalapudi charges "7-A r/w 8(e)" where most stations charge "7-B r/w 8-B". Is that a real difference in practice, and should the portal point it out?
- **Cases with no accused named.** 390 cases name nobody. Are these "unknown accused" cases, or is the name missing from the test data?
- **Cases with no village.** 338 cases have no village written, and 38 share one map point outside both districts. Should the portal require the village at entry?
- **The crime number.** We give the next number of the station for the year. The test data has numbers such as 5075 for one station. Is the number per station, per district or statewide?
- **Follow-up.** The test data has nothing after the FIR. Where are later arrests, charge sheets, confiscation and auction recorded today?
- **Remand report.** We cite section 187 of the BNSS for cases from 1 July 2024. Please confirm the section the department cites.
- **Signing.** The call said "no manual typing or signing". Is a digital signature expected on the FIR, and of what kind?

## 1. Data to be provided

- **Answered:** the department gave a case register in Excel: 5,098 cases, 14 stations, 22 months, names masked, map positions on every row. No documents.
- **Which records:** will FIRs, case diaries, charge sheets and decoy-check results follow, or only the register?
- **Form:** typed text, Word/PDF, scanned images or handwritten? The prototype reads typed text only; scans and handwriting need a Telugu OCR step first.
- **Language:** roughly what share is English, Telugu or mixed?
- **Volume and period:** how many cases and documents, covering how many years and which districts or stations?
- **Structured data:** is there an existing case register or database export (CSV, Excel, database dump), and what are its columns?
- **Identifiers:** do records carry father's name, age, village, phone, Aadhaar or any existing person ID? Our matching relies on father's name, age, village and phone.
- **Location data:** are village and mandal names standardised (LGD codes), and do records have coordinates?
- **Outlets:** will we get the licensed outlet list and past decoy-check or inspection results?
- **Known answers:** is there any verified list of repeat offenders, known networks or final charged sections we can measure accuracy against?
- **When and how:** when do we get the data, by what channel, and is a sample available before the full set?
- **Handling rules:** can the data sit on our laptop for development, or must it stay on department machines? Must it be anonymised?

## 2. Implementation

- **Where it runs:** our laptop for the next round, a department server, or the State Data Centre? We are local today.
- **AI models:** is a cloud AI model allowed on real records, or must everything run on-premise? Is a GPU server available?
- **Internet:** will the deployment have internet access? The map currently needs it.
- **Existing systems:** which system holds cases today (CCTNS or a department application), and should u-FIR read from it, write back to it, or stand alone?
- **Users and sign-in:** which roles will use it, how many officers, and is there a department single sign-on?
- **Jurisdiction rules:** who may see what across stations, districts and the state? We assumed four levels: constable, station officer, district officer and state.
- **Answered:** web application only, no mobile app; about 300 users in 208 stations and about 50 offices; at least 200 visits a day; any tech stack; cloud and open-source models allowed in principle.
- **Devices:** is offline use at stations required when the network is down?
- **Document formats:** **Answered** on 10 December: case diary and charge sheet formats received.
- **Legal catalogue:** who in the legal cell will validate our 130 sections, and what is the notified quantity for the AP Excise Act s.34(a) penalty tiers?
- **Security:** is a security audit (CERT-In) needed before real data is loaded, and what audit-log and retention rules apply?

## 3. Evaluation and next round

- **Accuracy target:** the ">90% accuracy" on the web page was not mentioned in the call. Does it still apply? If so, how is it measured, on which data and for which task?
- **Forecast:** on the test data our forecast is about 3.8 times better than chance but no better than a simple rule for the top 20 villages. The department said two years cannot predict much. What would it count as useful?
- **Next round format:** live demo or slides, how long, on our own laptop, and who is on the jury?
- **Pilot:** which three districts, when does it start, and who nominates the officers?
- **After the hackathon:** who owns the IP, and does winning lead to a pilot contract or a separate procurement?

## 4. Questions raised by the formats received on 4 December

The department sent the blank FIR form and three arrest forms (sections 35(3), 47(1) and 48(1) of the BNSS). The prototype now drafts all four.

- **Filled examples:** can we have filled FIRs, even 20 to 50, with personal details masked if needed? Blank forms show the layout but cannot be used to measure accuracy.
- **How FIRs are written today:** typed into this form on a computer, or written by hand and scanned? Is it the same in every station?
- **FIR heading:** decided by our team (9 Dec 2026): every case entered in u-FIR is headed "Section 173 BNSS". Only the department's old cases registered before 1 July 2024 keep "Section 154 Cr.P.C", because that was the law then. No need to ask.
- **Grounds of arrest:** the form cites section 23 of the AP Prohibition Act with section 47(1) of the BNSS, but section 23 still names the Cr.P.C. Is that the legal cell's settled reading? Did the 2024 amendment change sections 21 to 23?
- **Fields the forms ask for:** caste, religion, date of birth, qualification, identification marks, e-mail and more. The entry screen now has optional boxes for all of them; empty ones print as blanks. Should officers type caste and religion into u-FIR, or write them by hand on the print? Either way they are kept out of all risk scoring.
- **"Properties stolen" (FIR items 9 and 10):** how do officers fill these for a seizure case?
- **Other formats:** charge sheet, case diary and remand report were received on 10 December. Still to ask: the seizure (mediators') report, and the department's own Arrest Card and Special Report (ours are a stand-in). Is there a separate set for NDPS (ganja) cases?
- **Telugu:** are these forms also issued in Telugu? The arrest form says the grounds are explained in the person's own language.
- **Older cases:** for cases registered before 1 July 2024, do officers still use the Cr.P.C. versions of these notices?
- **Arrest of older accused:** section 35(7) of the BNSS needs a senior officer's permission to arrest a person above sixty for a lesser offence. Would a warning for this in u-FIR be useful, and which excise rank gives that permission?

## 5. Questions raised by the formats received on 10 December

The department sent seven Word formats ("u-FIR Formats"): the typed FIR form, Case Diary Part I, remand report, letter of advice, charge sheet, destruction proposal and vehicle confiscation proposal. All seven are built into the prototype.

- **Arrest Card and Special Report:** the remand report lists both as enclosures. No format was sent, so u-FIR prepares both in its own layout, marked as such. Can we have your formats? Is the "Arrest Card" the document heard as "risk card" in the call? Does our special report (date, place, sections, accused, property, value, witnesses, facts, SHO's endorsement) cover what yours carries?
- **Old law in two formats:** the remand report says "Intimation of the Accused U/s 50(A) of Cr.PC" and the charge sheet says "released on self bail 41(A) Cr P C". Our drafts print sections 48(1) and 35(3) of the BNSS with a note of what the format said. Which does the department want?
- **Left-over text:** the charge sheet format has "Machilipatnam" typed in, and the destruction proposal has an example row dated 2019. We treated both as examples and print the case's own details. Is that right?
- **Which FIR form:** the typed form of 10 December replaces the scanned 15-item form of 4 December in our drafts. Is the typed form the one in use in every station?
- **Section for vehicle confiscation:** the format leaves the section blank ("REPORT UNDER SECTION ..."). We print section 13 of the AP Prohibition Act, 1995 (section 46 of the AP Excise Act, 1968 for excise cases) from our checked list, with a note to confirm. Is that the right section?
- **Punishment line on the remand report:** the format has a sentence about recent amendments and the punishment, with blanks. We leave the blanks and show the penalty from our checked list underneath as a note. Would the department rather give fixed wording per section?
- **Sample drawn:** the destruction statement needs the sample drawn per case. The test register has no such column, so the SHO types it per case in u-FIR. Is it recorded anywhere we could load instead?
- **Print layout:** each paper can be downloaded as a Word file on your paper size and font, with ruled tables. They are not exact copies of your files (no seal or emblem). Is that enough, or must the print match your files line for line?
- **AI drafting:** u-FIR can have an AI model write the account paragraph of the charge sheet and case diary, check its figures against the entry and mark it for the officer. It is switched off. Would the department want this, and may it use a cloud model or only one on department machines?

