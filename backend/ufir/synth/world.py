"""Seeded simulation of five years of excise enforcement in three districts.

The simulation creates the hidden truth: real people (with stable identities), criminal networks,
vehicles, licensed outlets, and the cases, seizures and decoy checks that happen over time.
Hidden factors (personal propensity, network activity, village hotspots, outlet compliance)
drive what happens, so the risk models later have genuine patterns to learn.

The export written from this world looks like what the department would hand over: records
in which the same person is written differently every time.
"""

from __future__ import annotations

import json
import math
import random
import zlib
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from ufir.synth import lexicon as lx

START = date(2021, 7, 1)
MONTHS = 60  # Jul 2021 .. Jun 2026; year index 4 (Jul 2025 - Jun 2026) is the held-out test year


def month_start(m: int) -> date:
    y, mo = divmod(START.month - 1 + m, 12)
    return date(START.year + y, mo + 1, 1)


def year_index(d: date) -> int:
    return min(4, max(0, ((d.year - START.year) * 12 + d.month - START.month) // 12))


CATEGORIES = {
    "illicit_distillation": {"label": "Illicit distillation of liquor", "kw": ["distill"]},
    "id_liquor_transport": {"label": "Possession / transport of ID liquor",
                            "kw": ["possession or transport of id", "id liquor", "transport of id"]},
    "fermented_wash": {"label": "Possession of fermented jaggery wash", "kw": ["wash"]},
    "ndpl_transport": {"label": "Transport of non-duty-paid liquor (NDPL)", "kw": ["ndpl", "non-duty", "non duty"]},
    "belt_shop": {"label": "Unlicensed sale (belt shop)", "kw": ["belt", "unlicensed sale"]},
    "ganja": {"label": "Ganja possession / transport", "kw": ["ganja", "cannabis"]},
}
CATEGORY_WEIGHTS = {"illicit_distillation": 22, "id_liquor_transport": 26, "fermented_wash": 9,
                    "ndpl_transport": 17, "belt_shop": 16, "ganja": 10}

SEASON = {1: 1.30, 2: 1.05, 3: 1.10, 4: 1.10, 5: 1.10, 6: 0.95, 7: 0.85, 8: 0.85, 9: 0.95,
          10: 1.20, 11: 1.0, 12: 1.15}
ELECTION_SURGE = {date(2024, 4, 1): 1.6, date(2024, 5, 1): 1.7}  # AP general election, May 2024

RTO = {"SKL": ["AP30", "AP39", "AP40"], "NTR": ["AP16", "AP39", "AP40"], "CTR": ["AP03", "AP39", "AP40"]}
BORDER_RTO = {"Odisha": ["OD07", "OD05"], "Telangana": ["TS07", "TG08"], "Karnataka": ["KA05", "KA07"],
              "Tamil Nadu": ["TN23", "TN24"]}
NDPL_SOURCE = {"SKL": "Odisha", "NTR": "Telangana", "CTR": "Karnataka"}
VEHICLE_KINDS = [("two-wheeler", ["TVS XL", "Hero Splendor", "Honda Shine", "Bajaj Platina"], 50),
                 ("auto-rickshaw", ["Bajaj Auto", "Piaggio Ape"], 22),
                 ("car", ["Maruti Swift", "Tata Indica", "Mahindra Bolero", "Toyota Innova"], 20),
                 ("goods vehicle", ["Tata Ace", "DCM van", "Ashok Leyland Dost"], 8)]
VIOLATIONS = [("Sale above MRP", 45), ("Sale outside permitted hours", 25), ("Sale to minor", 10),
              ("Sale of non-duty-paid liquor", 10), ("Supply to belt shops", 10)]


# --- Truth objects ------------------------------------------------------------------------------


@dataclass
class PersonT:
    id: str
    gender: str
    surname: tuple[str, str]
    given: tuple[str, str]
    nickname: tuple[str, str] | None
    father: tuple[str, str]
    birth_year: int
    village_id: str
    phone: str | None
    propensity: float
    kind: str  # occasional | repeat | habitual | network | associate | witness
    network_id: str | None = None
    vehicle: str | None = None


@dataclass
class NetworkT:
    id: str
    category: str
    district_id: str
    mandal_ids: list[str]
    members: list[str]
    vehicles: list[str]
    contact_phone: str
    rate: float


@dataclass
class SeizureT:
    item: str
    quantity: float
    unit: str
    std_quantity: float | None
    std_unit: str | None
    bottle_ml: int | None = None
    destroyed: bool = False
    detail: str = ""


@dataclass
class CaseT:
    crime_key: str
    station_id: str
    crime_no: int
    year: int
    date: date
    category: str
    village_id: str
    accused: list[str]
    seizures: list[SeizureT]
    vehicles: list[str]
    sections: list[tuple[str, str]]
    status: str
    officer: str
    witnesses: list[str]
    network_id: str | None = None
    source_state: str | None = None


@dataclass
class OutletT:
    id: str
    name: str
    kind: str
    station_id: str
    village_id: str
    lat: float
    lon: float
    compliance: float  # hidden probability of violating on a check


@dataclass
class DecoyT:
    ref: str
    outlet_id: str
    date: date
    result: str
    violation_type: str | None


@dataclass
class World:
    districts: list[dict]
    mandals: dict[str, dict]
    villages: dict[str, dict]
    stations: list[dict]
    mandal_station: dict[str, str]
    persons: dict[str, PersonT] = field(default_factory=dict)
    networks: list[NetworkT] = field(default_factory=list)
    vehicles: dict[str, dict] = field(default_factory=dict)
    cases: list[CaseT] = field(default_factory=list)
    outlets: list[OutletT] = field(default_factory=list)
    decoys: list[DecoyT] = field(default_factory=list)
    section_map: dict[str, list[tuple[str, str]]] = field(default_factory=dict)
    ganja_tiers: tuple[float, float] = (1.0, 20.0)


# --- Reference data --------------------------------------------------------------------------------


def load_gazetteer(ref_dir: Path) -> dict:
    p = ref_dir / "gazetteer.json"
    if not p.exists():
        raise FileNotFoundError(f"{p} missing - build the gazetteer first")
    return json.loads(p.read_text(encoding="utf-8"))


# Simulated category -> category id in sections.json (verified mapping).
REF_CATEGORY = {
    "illicit_distillation": "illicit_distillation",
    "id_liquor_transport": "id_liquor_possession_transport",
    "fermented_wash": "fermented_wash_possession",
    "ndpl_transport": "ndpl_transport_other_states",
    "belt_shop": "belt_shops",
    "ganja": "ganja_cultivation_possession_transport",
}

# What an officer typically writes in the FIR, drawn only from sections verified for that category.
# Stations differ in habit (Prohibition Act vs Excise Act for arrack): the inconsistency the
# department wants to reduce.
CHARGING = {
    "illicit_distillation": {"APPA": [[("APPA1995", "8-A")], [("APPA1995", "7-A"), ("APPA1995", "8-A")]],
                             "APEA": [[("APEA1968", "34(a)"), ("APEA1968", "34(e)")], [("APEA1968", "34(e)")]]},
    "id_liquor_transport": {"APPA": [[("APPA1995", "8(e)")], [("APPA1995", "8-B")]],
                            "APEA": [[("APEA1968", "34(a)")]]},
    "fermented_wash": {"*": [[("APEA1968", "34(e)")]]},
    "ndpl_transport": {"*": [[("APEA1968", "34(a)")], [("APEA1968", "9"), ("APEA1968", "34(a)")]]},
    "belt_shop": {"*": [[("APEA1968", "34(a)")], [("APEA1968", "15"), ("APEA1968", "34(a)")]]},
    "ganja": {"*": [[("NDPS1985", "8(c)"), ("NDPS1985", "20(b)(ii)")]]},
}
CONSPIRACY = {"ganja": ("NDPS1985", "29"), "ndpl_transport": ("APEA1968", "50-B"),
              "illicit_distillation": ("APEA1968", "50-B")}


def load_section_map(ref_dir: Path) -> tuple[dict[str, list[tuple[str, str]]], tuple[float, float]]:
    """Verified sections per simulated category, from sections.json."""
    p = ref_dir / "sections.json"
    if not p.exists():
        print(f"warning: {p} missing - cases will carry no sections")
        return {}, (1.0, 20.0)
    data = json.loads(p.read_text(encoding="utf-8"))
    by_id = {oc["category_id"]: oc for oc in data.get("offence_categories", [])}
    out = {cat: [(s["act_id"], str(s["section"])) for s in by_id[ref]["sections"]]
           for cat, ref in REF_CATEGORY.items() if ref in by_id}
    th = data.get("ganja_quantity_thresholds") or {}
    tiers = (float(th.get("small_kg") or 1.0), float(th.get("commercial_kg") or 20.0))
    return out, tiers


# --- Generation ---------------------------------------------------------------------------------------


class Generator:
    def __init__(self, ref_dir: Path, seed: int):
        self.rng = random.Random(seed)
        gz = load_gazetteer(ref_dir)
        self.section_map, self.ganja_tiers = load_section_map(ref_dir)
        self.districts = gz["districts"]
        self.mandals: dict[str, dict] = {}
        self.villages: dict[str, dict] = {}
        for d in self.districts:
            for m in d["mandals"]:
                m["district_id"] = d["district_id"]
                self.mandals[m["mandal_id"]] = m
                for v in m.get("villages", []):
                    v["mandal_id"] = m["mandal_id"]
                    v["district_id"] = d["district_id"]
                    self.villages[v["village_id"]] = v
        self.used_phones: set[str] = set()
        self.used_regs: set[str] = set()
        self.pid = 0

    # -- geography

    def _dist(self, a: dict, b: dict) -> float:
        return math.hypot(a["lat"] - b["lat"], (a["lon"] - b["lon"]) * math.cos(math.radians(a["lat"])))

    def build_stations(self) -> tuple[list[dict], dict[str, str]]:
        stations, mandal_station = [], {}
        for d in self.districts:
            ms = [m for m in d["mandals"] if m.get("lat") is not None]
            # Station mandals: the border ones first, then spread out by greedy farthest-point choice.
            chosen = [m for m in ms if m.get("border_state")][:2] or [ms[0]]
            while len(chosen) < min(5, len(ms)):
                nxt = max((m for m in ms if m not in chosen),
                          key=lambda m: min(self._dist(m, c) for c in chosen))
                chosen.append(nxt)
            for i, m in enumerate(chosen, start=1):
                stations.append({
                    "station_id": f"{d['district_id']}-PS{i:02d}",
                    "name": f"Prohibition & Excise Station, {m['name_en']}",
                    "district_id": d["district_id"], "mandal_id": m["mandal_id"],
                    "lat": m["lat"], "lon": m["lon"],
                })
            for m in ms:
                near = min((s for s in stations if s["district_id"] == d["district_id"]),
                           key=lambda s: self._dist(m, s))
                mandal_station[m["mandal_id"]] = near["station_id"]
        return stations, mandal_station

    # -- identities

    def phone(self) -> str:
        while True:
            p = str(self.rng.choice([6, 7, 8, 9])) + "".join(str(self.rng.randint(0, 9)) for _ in range(9))
            if p not in self.used_phones:
                self.used_phones.add(p)
                return p

    def vehicle(self, district_id: str, foreign_state: str | None = None) -> str:
        kind, models, _ = self.rng.choices(VEHICLE_KINDS, [k[2] for k in VEHICLE_KINDS])[0]
        while True:
            rto = self.rng.choice(BORDER_RTO[foreign_state] if foreign_state else RTO[district_id])
            series = "".join(self.rng.choice("ABCDEGHJKLMNPRSTUVWXYZ") for _ in range(self.rng.choice([1, 2, 2])))
            reg = f"{rto}{series}{self.rng.randint(1, 9999):04d}"
            if reg not in self.used_regs:
                self.used_regs.add(reg)
                self.world.vehicles[reg] = {"kind": kind, "model": self.rng.choice(models)}
                return reg

    def new_person(self, village_id: str, kind: str, propensity: float, gender: str | None = None,
                   surname: tuple[str, str] | None = None) -> PersonT:
        self.pid += 1
        gender = gender or ("F" if self.rng.random() < 0.08 else "M")
        muslim = self.rng.random() < 0.07
        if muslim:
            sn = self.rng.choice(lx.MUSLIM_SURNAMES)
            given = self.rng.choice(lx.MUSLIM_MALE_GIVEN) if gender == "M" else self.rng.choice(lx.FEMALE_GIVEN)
            father = self.rng.choice(lx.MUSLIM_MALE_GIVEN)
        else:
            sn = surname or self.rng.choice(lx.SURNAMES)
            given = self.rng.choice(lx.MALE_GIVEN if gender == "M" else lx.FEMALE_GIVEN)
            father = self.rng.choice(lx.MALE_GIVEN)
        nick = self.rng.choice(lx.NICKNAMES) if (gender == "M" and self.rng.random() < 0.3) else None
        p = PersonT(
            id=f"P{self.pid:05d}", gender=gender, surname=sn, given=given, nickname=nick, father=father,
            birth_year=self.rng.randint(1960, 2000), village_id=village_id,
            phone=self.phone() if self.rng.random() < 0.55 else None,
            propensity=propensity, kind=kind,
        )
        self.world.persons[p.id] = p
        return p

    # -- the simulation

    def generate(self, n_people: int = 2300, n_networks: int = 24) -> World:
        stations, mandal_station = self.build_stations()
        self.world = World(self.districts, self.mandals, self.villages, stations, mandal_station,
                           section_map=self.section_map, ganja_tiers=self.ganja_tiers)
        rng = self.rng
        village_ids = list(self.villages)
        # Hidden village activity: a few hotspots carry much of the crime; some emerge mid-way.
        self.v_weight = {v: rng.lognormvariate(0, 0.9) for v in village_ids}
        self.v_emerging = set(rng.sample(village_ids, max(3, len(village_ids) // 25)))
        self.v_fading = set(rng.sample(village_ids, max(3, len(village_ids) // 25))) - self.v_emerging

        # Networks
        for i in range(n_networks):
            d = rng.choice(self.districts)
            cat = rng.choices(["illicit_distillation", "ndpl_transport", "ganja", "id_liquor_transport"],
                              [35, 30, 20, 15])[0]
            home = rng.choice(d["mandals"])
            near = sorted(d["mandals"], key=lambda m: self._dist(m, home))[:3]
            surname = rng.choice(lx.SURNAMES)  # family-run rings share a surname
            members = []
            for j in range(rng.randint(4, 11)):
                m = rng.choice(near)
                vil = rng.choice(m["villages"])["village_id"]
                p = self.new_person(vil, "network", rng.uniform(0.04, 0.09),
                                    surname=surname if rng.random() < 0.5 else None)
                p.network_id = f"N{i + 1:02d}"
                members.append(p.id)
            foreign = NDPL_SOURCE[d["district_id"]] if cat == "ndpl_transport" else None
            vehicles = [self.vehicle(d["district_id"], foreign if rng.random() < 0.4 else None)
                        for _ in range(rng.randint(2, 4))]
            self.world.networks.append(NetworkT(
                id=f"N{i + 1:02d}", category=cat, district_id=d["district_id"],
                mandal_ids=[m["mandal_id"] for m in near], members=members, vehicles=vehicles,
                contact_phone=self.phone(), rate=rng.uniform(0.18, 0.45),
            ))

        # Individual offenders with heavy-tailed propensity
        for _ in range(n_people):
            vil = rng.choices(village_ids, [self.v_weight[v] for v in village_ids])[0]
            r = rng.random()
            kind, prop = (("occasional", rng.uniform(0.008, 0.025)) if r < 0.74 else
                          ("repeat", rng.uniform(0.03, 0.07)) if r < 0.95 else
                          ("habitual", rng.uniform(0.09, 0.16)))
            p = self.new_person(vil, kind, prop)
            if rng.random() < 0.18:
                p.vehicle = self.vehicle(self.villages[vil]["district_id"])

        self._simulate_cases()
        self._simulate_outlets()
        return self.world

    def _village_month_factor(self, vid: str, m: int) -> float:
        f = self.v_weight[vid] ** 0.5
        if vid in self.v_emerging:
            f *= 0.4 if m < 30 else 2.2
        if vid in self.v_fading:
            f *= 1.8 if m < 30 else 0.5
        return f

    def _simulate_cases(self) -> None:
        rng, w = self.rng, self.world
        events: list[tuple[int, list[str], str | None]] = []  # (month, accused ids, network)
        last_event: dict[str, int] = {}

        for m in range(MONTHS):
            ms = month_start(m)
            season = SEASON[ms.month] * ELECTION_SURGE.get(ms, 1.0)
            for net in w.networks:
                if rng.random() < net.rate * season:
                    k = min(len(net.members), rng.choice([2, 2, 3, 3, 4]))
                    events.append((m, rng.sample(net.members, k), net.id))
            for p in w.persons.values():
                if p.kind in ("network", "associate", "witness"):
                    if p.kind == "network" and rng.random() < p.propensity * 0.25 * season:
                        events.append((m, [p.id], None))  # occasional solo activity
                    continue
                excite = 0.0
                if p.id in last_event:
                    excite = 1.3 * math.exp(-(m - last_event[p.id]) / 6)
                vf = self._village_month_factor(p.village_id, m) ** 0.5
                if rng.random() < p.propensity * season * (1 + excite) * vf:
                    events.append((m, [p.id], None))
                    last_event[p.id] = m

        crime_counters: dict[tuple[str, int], int] = {}
        for m, accused, net_id in sorted(events, key=lambda e: e[0]):
            first = w.persons[accused[0]]
            net = next((n for n in w.networks if n.id == net_id), None)
            category = net.category if net else rng.choices(list(CATEGORY_WEIGHTS), CATEGORY_WEIGHTS.values())[0]
            # Location: home village mostly, otherwise somewhere in the same or a nearby mandal.
            home = self.villages[first.village_id]
            if rng.random() < 0.6:
                vid = home["village_id"]
            else:
                mandal = self.mandals[home["mandal_id"]]
                if net:
                    mandal = self.mandals[rng.choice(net.mandal_ids)]
                vs = mandal["villages"]
                vid = rng.choices([v["village_id"] for v in vs],
                                  [self._village_month_factor(v["village_id"], m) for v in vs])[0]
            v = self.villages[vid]
            station_id = w.mandal_station[v["mandal_id"]]
            d = month_start(m) + timedelta(days=rng.randint(0, 27))
            # A solo offender is sometimes booked with an associate (a relative or helper).
            if not net and rng.random() < 0.22:
                assoc = self.new_person(vid, "associate", 0.0,
                                        surname=first.surname if rng.random() < 0.6 else None)
                accused = accused + [assoc.id]
            seizures, vehicles, source_state = self._seizures(category, v["district_id"], accused, net)
            key = (station_id, d.year)
            crime_counters[key] = crime_counters.get(key, 0) + 1
            age_days = (month_start(MONTHS) - d).days
            status = ("under_investigation" if age_days < 75 or rng.random() < 0.08 else
                      "charge_sheeted" if rng.random() < 0.9 else "closed")
            w.cases.append(CaseT(
                crime_key=f"{station_id}/{crime_counters[key]}/{d.year}", station_id=station_id,
                crime_no=crime_counters[key], year=d.year, date=d, category=category, village_id=vid,
                accused=accused, seizures=seizures, vehicles=vehicles,
                sections=self._sections(category, seizures, station_id, net is not None), status=status,
                officer=self._officer_name(station_id), witnesses=self._witnesses(vid),
                network_id=net_id, source_state=source_state,
            ))
        # Crime numbers restart every year per station, in date order.
        w.cases.sort(key=lambda c: c.date)
        counters: dict[tuple[str, int], int] = {}
        for c in w.cases:
            k = (c.station_id, c.year)
            counters[k] = counters.get(k, 0) + 1
            c.crime_no = counters[k]
            c.crime_key = f"{c.station_id}/{c.crime_no}/{c.year}"

    def _officer_name(self, station_id: str) -> str:
        # Stable per station (zlib, not the per-process randomised hash()); 3 officers per station.
        r = random.Random(zlib.crc32(station_id.encode()) + self.rng.randint(0, 2))
        sn, gv = r.choice(lx.SURNAMES), r.choice(lx.MALE_GIVEN)
        return f"{sn[0]} {gv[0]}"

    def _witnesses(self, vid: str) -> list[str]:
        out = []
        for _ in range(2):
            p = self.new_person(vid, "witness", 0.0, gender="M")
            out.append(p.id)
        return out

    def _seizures(self, category: str, district_id: str, accused: list[str], net: NetworkT | None):
        rng = self.rng
        sz: list[SeizureT] = []
        vehicles: list[str] = []
        source_state = None

        def veh(prob: float):
            if rng.random() < prob:
                if net:
                    vehicles.append(rng.choice(net.vehicles))
                else:
                    owner = self.world.persons[accused[0]]
                    vehicles.append(owner.vehicle or self.vehicle(district_id))

        if category == "illicit_distillation":
            q = round(rng.lognormvariate(math.log(15), 0.6))
            sz.append(SeizureT("id_liquor", q, "L", q, "L"))
            wash = round(rng.lognormvariate(math.log(400), 0.7), -1)
            sz.append(SeizureT("fermented_wash", wash, "L", wash, "L", destroyed=True))
            veh(0.15)
        elif category == "id_liquor_transport":
            q = round(rng.lognormvariate(math.log(12), 0.6))
            sz.append(SeizureT("id_liquor", q, "L", q, "L"))
            veh(0.55)
        elif category == "fermented_wash":
            wash = round(rng.lognormvariate(math.log(800), 0.7), -1)
            sz.append(SeizureT("fermented_wash", wash, "L", wash, "L", destroyed=True))
        elif category == "ndpl_transport":
            source_state = NDPL_SOURCE[district_id]
            ml = rng.choice([180, 180, 180, 375, 750])
            n = rng.choice([48, 96, 96, 144, 192, 288, 480]) if ml == 180 else rng.choice([12, 24, 48, 96])
            sz.append(SeizureT("ndpl", n, "bottles", round(n * ml / 1000, 2), "L", bottle_ml=ml,
                               detail=f"{source_state} make"))
            veh(0.85)
        elif category == "belt_shop":
            ml = 180
            n = rng.choice([12, 24, 36, 48, 60, 96])
            sz.append(SeizureT("imfl", n, "bottles", round(n * ml / 1000, 2), "L", bottle_ml=ml))
        elif category == "ganja":
            kg = round(rng.lognormvariate(math.log(4), 1.1), 1)
            kg = max(0.2, kg)
            sz.append(SeizureT("ganja", kg, "kg", kg, "kg"))
            veh(0.6)
        return sz, vehicles, source_state

    def _sections(self, category: str, seizures: list[SeizureT], station_id: str,
                  network: bool) -> list[tuple[str, str]]:
        if not self.section_map:
            return []
        if not hasattr(self, "station_habit"):
            self.station_habit = {}
        habit = self.station_habit.setdefault(station_id, "APPA" if self.rng.random() < 0.6 else "APEA")
        options = CHARGING[category].get(habit) or CHARGING[category]["*"]
        secs = list(self.rng.choice(options))
        if category == "ganja" and seizures:
            # NDPS cannabis punishment is tiered by quantity: (A) small, (B) intermediate, (C) commercial.
            kg = seizures[0].quantity
            small, commercial = self.ganja_tiers
            tier = "A" if kg < small else ("C" if kg > commercial else "B")
            secs = [(a, f"20(b)(ii)({tier})" if s == "20(b)(ii)" else s) for a, s in secs]
        if network and category in CONSPIRACY and self.rng.random() < 0.35:
            secs.append(CONSPIRACY[category])
        allowed = {(a, s) for a, s in self.section_map.get(category, [])}
        allowed_base = {(a, s.split("(")[0]) for a, s in allowed}
        for a, s in secs:  # every charged section must come from the verified mapping
            assert (a, s) in allowed or (a, s.split("(")[0]) in allowed_base, (category, a, s)
        return secs

    def _simulate_outlets(self) -> None:
        rng, w = self.rng, self.world
        oid = 0
        for st in w.stations:
            mandals = [m for m, s in w.mandal_station.items() if s == st["station_id"]]
            vils = [v for m in mandals for v in self.mandals[m]["villages"]]
            for _ in range(rng.randint(14, 24)):
                oid += 1
                v = rng.choice(vils)
                kind = "bar" if rng.random() < 0.25 else "retail_shop"
                name = rng.choice(lx.OUTLET_NAME_PARTS) + (" Bar & Restaurant" if kind == "bar" else " Wines")
                # Assumption: most outlets are largely compliant, while a minority persistently
                # violate. Compliance is also worse near hotspots and in bars.
                rogue = rng.random() < 0.22
                base = (rng.betavariate(3, 4) if rogue else rng.betavariate(1, 14)) * (1.3 if kind == "bar" else 1.0)
                base *= 0.8 + 0.4 * min(2.0, self.v_weight[v["village_id"]]) / 2
                w.outlets.append(OutletT(
                    id=f"{st['district_id']}-L{oid:04d}", name=name, kind=kind, station_id=st["station_id"],
                    village_id=v["village_id"], lat=v["lat"] + rng.uniform(-0.004, 0.004),
                    lon=v["lon"] + rng.uniform(-0.004, 0.004), compliance=min(0.85, base),
                ))
        ref = 0
        for o in w.outlets:
            m = rng.randint(0, 5)
            violated_last = False
            while m < MONTHS:
                d = month_start(m) + timedelta(days=rng.randint(0, 27))
                p = o.compliance + (0.15 if violated_last else 0.0) + (0.05 if d.month in (12, 1) else 0.0)
                violated = rng.random() < min(0.9, p)
                ref += 1
                w.decoys.append(DecoyT(
                    ref=f"DC{ref:05d}", outlet_id=o.id, date=d,
                    result="violation" if violated else "clean",
                    violation_type=rng.choices([v[0] for v in VIOLATIONS], [v[1] for v in VIOLATIONS])[0]
                    if violated else None,
                ))
                violated_last = violated
                m += rng.randint(5, 12)
