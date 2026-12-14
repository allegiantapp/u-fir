"""Render the simulated world as the messy records a department actually holds.

Every record writes people, places, quantities and sections a little differently, the way
different officers and stations do. The truth behind every rendered value is returned alongside,
for the answer key.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta

from ufir.synth import lexicon as lx
from ufir.synth.world import CATEGORIES, CaseT, PersonT, SeizureT, World

ACT_NAMES = {
    "APEA1968": ["AP Excise Act, 1968", "A.P. Excise Act", "APE Act", "Andhra Pradesh Excise Act, 1968",
                 "AP Excise Act"],
    "NDPS1985": ["NDPS Act, 1985", "NDPS Act", "N.D.P.S. Act"],
    "APPA1995": ["AP Prohibition Act, 1995", "A.P. Prohibition Act", "APP Act"],
    "BNSS2023": ["BNSS"],
}
ITEM_WORDS = {
    "id_liquor": ["ID Liquor", "I.D. Liquor", "ID arrack", "illicitly distilled liquor", "country made arrack",
                  "natu sara", "I.D.Liquor"],
    "fermented_wash": ["FJW", "fermented jaggery wash", "jaggery wash", "Fermented Jaggery Wash",
                       "wash (FJW)"],
    "ndpl": ["Non Duty Paid Liquor", "NDPL", "NDP Liquor", "non-duty paid liquor", "other state liquor"],
    "imfl": ["IMFL", "IMFL bottles of", "Indian Made Foreign Liquor", "liquor"],
    "ganja": ["dry ganja", "ganja", "Ganja", "cannabis (ganja)"],
}
ITEM_TE = {"id_liquor": "నాటు సారా", "fermented_wash": "బెల్లం ఊట", "ndpl": "ఇతర రాష్ట్ర మద్యం",
           "imfl": "మద్యం", "ganja": "గంజాయి"}
L_UNITS = ["Ltrs", "ltrs", "litres", "Liters", "L", "Lts"]
KG_UNITS = ["Kgs", "kgs", "Kg", "kg", "kilograms"]


@dataclass
class RenderedPerson:
    person_id: str
    accused_no: int
    text: str
    name: str
    father: str | None
    age: int | None
    village_id: str
    phone: str | None
    role: str = "accused"


@dataclass
class DocTruth:
    external_id: str
    crime_key: str
    station_id: str
    doc_type: str
    doc_date: str
    language: str
    persons: list[dict] = field(default_factory=list)
    seizures: list[dict] = field(default_factory=list)
    vehicles: list[str] = field(default_factory=list)
    sections: list[list[str]] = field(default_factory=list)
    phones: list[str] = field(default_factory=list)
    village_id: str = ""
    referenced_cases: list[str] = field(default_factory=list)


class Renderer:
    def __init__(self, world: World, rng: random.Random):
        self.w = world
        self.rng = rng
        self.station = {s["station_id"]: s for s in world.stations}
        self.case_by_key = {c.crime_key: c for c in world.cases}
        self.person_cases: dict[str, list[CaseT]] = {}
        for c in world.cases:
            for pid in c.accused:
                self.person_cases.setdefault(pid, []).append(c)
        # Each station has its own habits; they decide most stylistic choices.
        self.station_style = {s["station_id"]: rng.choice(["formal", "terse", "narrative"])
                              for s in world.stations}

    # -- small pieces ------------------------------------------------------------------------------

    def date_str(self, d: date) -> str:
        fmt = self.rng.choice(["%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%d-%m-%y"])
        return d.strftime(fmt)

    def time_str(self) -> str:
        h, m = self.rng.randint(5, 22), self.rng.choice([0, 10, 15, 30, 45])
        return self.rng.choice([f"{h:02d}{m:02d} hrs", f"{h:02d}.{m:02d} hrs",
                                f"{(h - 1) % 12 + 1}.{m:02d} {'AM' if h < 12 else 'PM'}"])

    def village_text(self, vid: str, te: bool = False) -> str:
        v = self.w.villages[vid]
        if te and v.get("name_te"):
            return v["name_te"] + " గ్రామం"
        alts = [a for a in (v.get("alt_names") or []) if a.isascii()]
        if alts and self.rng.random() < 0.25:
            name = self.rng.choice(alts)  # real-world alternate spellings from OSM / Wikidata
        else:
            name = lx.village_variant(v["name_en"], self.rng)
        m = self.w.mandals[v["mandal_id"]]["name_en"]
        return self.rng.choice([f"{name} (V)", f"{name} village", name, f"{name} (V), {m} (M)",
                                f"{name}, {m} Mandal"])

    def sections_text(self, sections: list[tuple[str, str]]) -> str:
        if not sections:
            return "relevant sections of law"
        by_act: dict[str, list[str]] = {}
        for a, s in sections:
            by_act.setdefault(a, []).append(s)
        parts = []
        for act, secs in by_act.items():
            act_name = self.rng.choice(ACT_NAMES.get(act, [act]))
            joiner = self.rng.choice([" r/w ", ", ", " & "])
            prefix = self.rng.choice(["u/s ", "U/s ", "under Section ", "Sec. ", "u/sec. "])
            of = self.rng.choice([" of ", " of the ", " "])
            parts.append(f"{prefix}{joiner.join(secs)}{of}{act_name}")
        return " and ".join(parts)

    def seizure_text(self, s: SeizureT, terse: bool = False) -> str:
        word = self.rng.choice(ITEM_WORDS[s.item])
        if s.unit == "L":
            unit = self.rng.choice(L_UNITS)
            q = int(s.quantity) if float(s.quantity).is_integer() else s.quantity
            core = f"{q} {unit} of {word}" if not terse else f"{q} {unit} {word}"
        elif s.unit == "kg":
            core = f"{s.quantity} {self.rng.choice(KG_UNITS)} of {word}"
        else:  # bottles
            q = int(s.quantity)
            core = self.rng.choice([
                f"{q} bottles of {s.bottle_ml} ml {word}",
                f"{q} btls x {s.bottle_ml} ml {word}",
                f"{word} {q} bottles of {s.bottle_ml} ml",
            ])
            if s.detail:
                core += f" ({s.detail})"
        if s.destroyed:
            core += self.rng.choice([" (destroyed on the spot)", ", destroyed at spot", " which was destroyed"])
        return core

    def seizure_text_te(self, s: SeizureT) -> str:
        word = ITEM_TE[s.item]
        if s.unit == "L":
            return f"{int(s.quantity)} లీటర్ల {word}"
        if s.unit == "kg":
            return f"{s.quantity} కిలోల {word}"
        return f"{int(s.quantity)} {word} సీసాలు ({s.bottle_ml} మి.లీ.)"

    def vehicle_text(self, reg: str) -> str:
        v = self.w.vehicles.get(reg, {})
        st, rto, rest = reg[:2], reg[2:4], reg[4:]
        series = "".join(ch for ch in rest if ch.isalpha())
        num = "".join(ch for ch in rest if ch.isdigit()).lstrip("0") or "0"
        styles = [f"{st} {rto} {series} {num}", f"{st}-{rto}-{series}-{num}", f"{st}{rto}{series}{num}",
                  f"{st} {rto}{series} {num}", f"{st}.{rto}.{series}.{num}"]
        reg_txt = self.rng.choice(styles).replace("  ", " ")
        model = v.get("model", "vehicle")
        return self.rng.choice([f"{model} bearing No. {reg_txt}", f"{v.get('kind', 'vehicle')} No.{reg_txt}",
                                f"{model} ({reg_txt})"])

    def render_person(self, p: PersonT, n: int, on: date, te: bool = False) -> RenderedPerson:
        rng = self.rng
        age = on.year - p.birth_year
        r = rng.random()
        age_w = age if r < 0.7 else age + rng.choice([-1, 1]) if r < 0.9 else age + rng.choice([-3, -2, 2, 3])
        rel = "D/o" if p.gender == "F" else rng.choice(["S/o", "S/o", "s/o", "S/O", "son of", "S/o late"])
        if te:
            name = lx.render_name_te(p.surname[1], p.given[1], p.nickname[1] if p.nickname else None, rng)
            father = p.father[1]
            vil = self.village_text(p.village_id, te=True)
            text = f"{name}, తండ్రి {father}, వయస్సు {age_w} సం., {vil}"
        else:
            name, _ = lx.render_name(p.surname[0], p.given[0], rng,
                                     nickname=p.nickname[0] if p.nickname else None)
            fs = rng.random()
            father = (p.father[0] if fs < 0.6 else
                      f"{p.surname[0]} {p.father[0]}" if fs < 0.85 else f"{p.surname[0][0]}. {p.father[0]}")
            if rng.random() < 0.2:
                father = lx.misspell(father, rng)
            age_txt = rng.choice([f"{age_w} yrs", f"aged {age_w} years", f"age {age_w}", f"({age_w})",
                                  f"aged about {age_w} yrs"])
            ro = rng.choice(["R/o", "r/o", "resident of", "R/o."])
            text = f"{name} {rel} {father}, {age_txt}, {ro} {self.village_text(p.village_id)}"
        phone = None
        if p.phone and rng.random() < 0.35:
            phone = p.phone
            ph = rng.choice([f"{p.phone[:5]} {p.phone[5:]}", p.phone, f"{p.phone[:5]}-{p.phone[5:]}"])
            text += rng.choice([f", Cell: {ph}", f", Ph.No.{ph}", f", Mobile No. {ph}"])
        return RenderedPerson(p.id, n, text, name, father, age_w, p.village_id, phone)

    def accused_block(self, c: CaseT, on: date, te: bool) -> tuple[str, list[RenderedPerson]]:
        persons = [self.render_person(self.w.persons[pid], i, on, te) for i, pid in enumerate(c.accused, 1)]
        style = self.rng.choice(["A{n}) ", "A{n}. ", "{n}) ", "A-{n}: "]) if not te else "ఎ{n}) "
        lines = [style.format(n=r.accused_no) + r.text for r in persons]
        return "\n".join(lines), persons

    # -- register -------------------------------------------------------------------------------------

    def register_row(self, c: CaseT) -> tuple[dict, list[RenderedPerson]]:
        st = self.station[c.station_id]
        _, persons = self.accused_block(c, c.date, te=False)
        sep = self.rng.choice(["; ", " | ", "\n"])
        accused_text = sep.join(f"A{r.accused_no}: {r.text}" for r in persons)
        prop = [self.seizure_text(s, terse=True) for s in c.seizures]
        prop += [self.vehicle_text(v) for v in c.vehicles]
        offence = CATEGORIES[c.category]["label"]
        if c.seizures:
            offence = self.rng.choice([offence, f"{offence} - {self.seizure_text(c.seizures[0], terse=True)}"])
        row = {
            "station_id": c.station_id,
            "station_name": st["name"],
            "crime_no": f"{c.crime_no}/{c.year}",
            "date_of_registration": self.date_str(c.date),
            "place_of_occurrence": self.village_text(c.village_id),
            "offence": offence,
            "sections": self.sections_text(c.sections),
            "accused": accused_text,
            "property_seized": "; ".join(prop),
            "status": {"under_investigation": "UI", "charge_sheeted": "CS filed", "closed": "Closed"}[c.status],
        }
        return row, persons

    # -- documents --------------------------------------------------------------------------------------

    def _prior_case_ref(self, pid: str, before: date) -> CaseT | None:
        prior = [c for c in self.person_cases.get(pid, []) if c.date < before]
        return prior[-1] if prior else None

    def fir(self, c: CaseT, lang: str) -> tuple[str, list[RenderedPerson]]:
        rng = self.rng
        st = self.station[c.station_id]
        te_names = lang in ("mixed", "te")
        block, persons = self.accused_block(c, c.date, te=te_names)
        mandal = self.w.mandals[self.w.villages[c.village_id]["mandal_id"]]["name_en"]
        dist = next(d["name_en"] for d in self.w.districts if d["district_id"] == st["district_id"])
        seized = [self.seizure_text(s) for s in c.seizures]
        veh = [self.vehicle_text(v) for v in c.vehicles]
        secs = self.sections_text(c.sections)
        place = self.village_text(c.village_id, te=te_names)
        crime = rng.choice([f"Cr.No.{c.crime_no}/{c.year}", f"Crime No. {c.crime_no}/{c.year}",
                            f"C.R.No.{c.crime_no} of {c.year}"])
        if lang == "te":
            sz = ", ".join(self.seizure_text_te(s) for s in c.seizures)
            vt = f" మరియు వాహనం నెం. {c.vehicles[0]}" if c.vehicles else ""
            sec_line = secs if rng.random() < 0.5 else "ఏపీ ఎక్సైజ్ చట్టం ప్రకారం"
            text = (
                f"ప్రథమ సమాచార నివేదిక\n{st['name']}\nక్రైమ్ నెం. {c.crime_no}/{c.year}\n"
                f"తేదీ: {self.date_str(c.date)}\nసంఘటన స్థలం: {place}\n"
                f"ఫిర్యాదుదారు: {c.officer}, ఎస్.ఐ. (ప్రొహిబిషన్ & ఎక్సైజ్)\n\nనిందితులు:\n{block}\n\n"
                f"వివరాలు: {self.date_str(c.date)} న అందిన సమాచారం మేరకు సిబ్బందితో కలిసి {place}లో దాడి చేయగా, "
                f"నిందితుల వద్ద {sz}{vt} లభించాయి. మధ్యవర్తుల సమక్షంలో స్వాధీనం చేసుకుని {sec_line} "
                f"కేసు నమోదు చేయడమైనది.\n"
            )
            return text, persons

        style = self.station_style[c.station_id]
        seized_txt = " and ".join(seized) if seized else "nothing"
        veh_txt = (" along with " + " and ".join(veh)) if veh else ""
        if style == "formal":
            text = (
                f"FIRST INFORMATION REPORT\nStation: {st['name']}    District: {dist}\n"
                f"{crime}    Date & Time of Report: {self.date_str(c.date)} {self.time_str()}\n"
                f"Place of Occurrence: {place}, {mandal} Mandal\n"
                f"Complainant: Sri {c.officer}, Sub-Inspector of Prohibition & Excise, {st['name']}\n\n"
                f"Details of Accused:\n{block}\n\n"
                f"Brief facts: On {self.date_str(c.date)} at about {self.time_str()}, on receipt of credible "
                f"information, the complainant along with staff conducted a raid at {place} and found the "
                f"accused in possession of {seized_txt}{veh_txt}. The accused could not produce any licence or "
                f"permit. The property was seized under cover of mediators report in the presence of two "
                f"mediators. Hence a case is registered {secs} and investigation taken up.\n"
            )
        elif style == "terse":
            short = st["name"].split(",")[-1].strip()
            text = (
                f"FIR - {crime} - P&E Stn {short}\nDt: {self.date_str(c.date)}  Time: {self.time_str()}\n"
                f"POO: {place}\nCompl: SI P&E {short}\nAccd:\n{block}\n"
                f"Facts: On rcvd info compl & staff raided {place} and caught accd with {seized_txt}{veh_txt}. "
                f"Seized u/mr in presence of mediators. Case regd {secs}. Inv. taken up.\n"
            )
        else:  # narrative: accused embedded in prose
            who = "; ".join(r.text for r in persons)
            text = (
                f"{st['name']} - {crime}\n\n"
                f"On {self.date_str(c.date)}, the undersigned {c.officer}, Sub-Inspector, along with staff, while on "
                f"patrol near {place}, apprehended the following persons: {who}. On search, {seized_txt} was found"
                f"{veh_txt}. As the accused had no valid permit, the property was seized before mediators and a "
                f"case was registered {secs}.\n"
            )
        return text, persons

    def case_diary(self, c: CaseT, k: int, on: date, lang: str):
        """Returns (text, persons, referenced crime keys, vehicles mentioned, seizures mentioned)."""
        rng = self.rng
        st = self.station[c.station_id]
        refs: list[str] = []
        vehicles: list[str] = []
        seizures: list[SeizureT] = []
        steps = []
        a_idx = rng.randrange(len(c.accused))
        pid = c.accused[a_idx]
        rp = self.render_person(self.w.persons[pid], a_idx + 1, on, te=(lang != "en" and rng.random() < 0.5))
        template = rng.randrange(3)
        if template != 1:
            # Only the name is written, so the truth holds nothing more than the name.
            rp.father, rp.age, rp.phone = None, None, None
        steps.append([
            f"Today I arrested A{a_idx + 1} {rp.name} at {self.village_text(rp.village_id)} and after observing "
            f"formalities produced before the Hon'ble court for judicial remand.",
            f"A{a_idx + 1} namely {rp.text} was arrested on {self.date_str(on)} and remanded to judicial custody.",
            f"Searched for A{a_idx + 1} {rp.name} at his house but he was absconding. Efforts are on to trace him.",
        ][template])
        persons = [rp]
        prior = self._prior_case_ref(pid, c.date)
        if prior and rng.random() < 0.8:
            pst = self.station[prior.station_id]["name"].split(",")[-1].strip()
            steps.append(f"On verification of records, A{a_idx + 1} was found previously involved in "
                         f"Cr.No.{prior.crime_no}/{prior.year} of P&E Station {pst}.")
            refs.append(prior.crime_key)
        steps.append(rng.choice([
            "Recorded the statements of the mediators and the seizure witnesses.",
            "Sent a sample of the seized property to the Chemical Examiner for analysis.",
            "Examined the mediators and recorded their statements.",
        ]))
        if c.vehicles and rng.random() < 0.6:
            steps.append(f"Verified the particulars of {self.vehicle_text(c.vehicles[0])} with the RTA.")
            vehicles.append(c.vehicles[0])
        if rng.random() < 0.3 and c.seizures:
            steps.append(f"Quantity seized as per mediators report: {self.seizure_text(c.seizures[0])}.")
            seizures.append(c.seizures[0])
        text = (
            f"CASE DIARY No. {k}    Cr.No.{c.crime_no}/{c.year}    {st['name']}\n"
            f"Date: {self.date_str(on)}\n\n" + "\n".join(steps) + "\n"
        )
        return text, persons, refs, vehicles, seizures

    def chargesheet(self, c: CaseT, on: date, lang: str) -> tuple[str, list[RenderedPerson]]:
        st = self.station[c.station_id]
        block, persons = self.accused_block(c, on, te=(lang == "mixed"))
        law = "Final Report u/s 193 BNSS" if on >= date(2024, 7, 1) else "Final Report u/s 173 Cr.P.C."
        seized = "; ".join(self.seizure_text(s) for s in c.seizures)
        veh = "; ".join(self.vehicle_text(v) for v in c.vehicles)
        text = (
            f"CHARGE SHEET ({law})\n{st['name']}\nCr.No.{c.crime_no}/{c.year}    "
            f"Date of FIR: {self.date_str(c.date)}    Date of Charge Sheet: {self.date_str(on)}\n\n"
            f"Accused:\n{block}\n\nSections of law: {self.sections_text(c.sections)}\n\n"
            f"Facts: On {self.date_str(c.date)} the complainant {c.officer}, SI of P&E, raided "
            f"{self.village_text(c.village_id)} and seized {seized}{(' and ' + veh) if veh else ''} from the "
            f"possession of the accused. Investigation revealed that the accused were indulging in the offence "
            f"without any licence. Hence the charge.\n\nProperty: {seized}{('; ' + veh) if veh else ''}\n"
            f"List of witnesses: LW1 {c.officer} (complainant), LW2-LW3 mediators.\n"
        )
        return text, persons

    def documents_for(self, c: CaseT) -> list[tuple[str, DocTruth]]:
        rng = self.rng
        lang_case = rng.choices(["en", "mixed", "te"], [82, 12, 6])[0]
        out: list[tuple[str, DocTruth]] = []

        def truth(ext: str, dtype: str, d: date, lang: str, persons: list[RenderedPerson],
                  seizures: list[SeizureT] | None = None, vehicles: list[str] | None = None,
                  with_sections: bool = True, refs: list[str] | None = None) -> DocTruth:
            seizures = c.seizures if seizures is None else seizures
            vehicles = c.vehicles if vehicles is None else vehicles
            return DocTruth(
                external_id=ext, crime_key=c.crime_key, station_id=c.station_id, doc_type=dtype,
                doc_date=d.isoformat(), language=lang,
                persons=[{"person_id": r.person_id, "accused_no": r.accused_no, "name": r.name,
                          "father": r.father, "age": r.age, "village_id": r.village_id, "phone": r.phone}
                         for r in persons],
                seizures=[{"item": s.item, "quantity": s.quantity, "unit": s.unit,
                           "std_quantity": s.std_quantity, "std_unit": s.std_unit} for s in seizures],
                vehicles=list(vehicles),
                sections=[list(s) for s in c.sections] if with_sections else [],
                phones=[r.phone for r in persons if r.phone],
                village_id=c.village_id, referenced_cases=refs or [],
            )

        base = f"{c.station_id}_{c.crime_no}_{c.year}"
        text, persons = self.fir(c, lang_case)
        out.append((text, truth(f"{base}_FIR", "fir", c.date, lang_case, persons)))
        d = c.date
        for k in range(1, rng.randint(1, 3) + 1):
            d = d + timedelta(days=rng.randint(1, 20))
            lang = "mixed" if lang_case != "en" and rng.random() < 0.5 else "en"
            text, persons, refs, vehs, szs = self.case_diary(c, k, d, lang)
            out.append((text, truth(f"{base}_CD{k}", "case_diary", d, lang, persons, seizures=szs,
                                    vehicles=vehs, with_sections=False, refs=refs)))
        if c.status == "charge_sheeted":
            d = d + timedelta(days=rng.randint(20, 80))
            lang = "mixed" if lang_case == "mixed" else "en"
            text, persons = self.chargesheet(c, d, lang)
            out.append((text, truth(f"{base}_CS", "chargesheet", d, lang, persons)))
        return out
