"""Entity resolution: which mentions across all records refer to the same real person.

Approach (probabilistic record linkage, Fellegi-Sunter style, with explainable evidence):

1. Inside one case, mentions of the same accused slot (register A1, FIR A1, charge sheet A1)
   are tied together first. Each tied group is a "case-person".
2. Candidate pairs across cases come from blocking: shared phone number anywhere, or a shared
   name-part key within the same district.
3. Each candidate pair gets evidence weights (log-odds): name similarity (Telugu-aware), father's
   name, birth year implied by age at each case date, residence, phone, alias. The sum is
   converted into a match probability.
4. Pairs are merged strongest first, but a merge is refused when it would put two people
   together that the evidence says are different (e.g. different fathers, ages ten years apart,
   or two different accused in the same case). This stops "A~B, B~C, so A=C" chaining errors.
5. High-probability pairs merge automatically; uncertain ones go to an officer review queue.
   Officer decisions (merge / keep separate) are honoured on every re-run.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date
from statistics import median

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from ufir import audit
from ufir.db.models import Case, Mandal, Person, PersonMention, ReviewItem, Village
from ufir.nlp.names import display_name, name_similarity, parse_name, token_weights

AUTO_MERGE_P = 0.97
REVIEW_P = 0.60
PRIOR_LOGODDS = -3.0


@dataclass
class CasePerson:
    """All mentions of one accused slot in one case."""

    idx: int
    case_id: int
    district_id: str
    case_date: date | None
    mention_ids: list[int] = field(default_factory=list)
    names: list[str] = field(default_factory=list)
    fathers: list[str] = field(default_factory=list)
    birth_years: list[int] = field(default_factory=list)
    village_ids: list[str] = field(default_factory=list)
    phones: set[str] = field(default_factory=set)
    aliases: set[str] = field(default_factory=set)
    accused_no: int | None = None

    @property
    def birth_year(self) -> int | None:
        return int(median(self.birth_years)) if self.birth_years else None


@dataclass
class Evidence:
    score: float
    parts: dict[str, float]
    name_sim: float = 0.0  # unweighted, used for the hard "cannot be the same person" check

    @property
    def probability(self) -> float:
        return 1 / (1 + math.exp(-self.score))


def _best_sim(a: list[str], b: list[str], weights: dict[str, float] | None = None) -> float | None:
    if not a or not b:
        return None
    return max(name_similarity(x, y, weights) for x in a[:3] for y in b[:3])


class Resolver:
    def __init__(self, session: Session):
        self.s = session
        self.village_mandal = {v.id: v.mandal_id for v in session.scalars(select(Village))}
        self.mandal_district = {m.id: m.district_id for m in session.scalars(select(Mandal))}

    # -- step 1 -------------------------------------------------------------------------------------

    def build_case_persons(self) -> list[CasePerson]:
        cases = {c.id: c for c in self.s.scalars(select(Case))}
        by_case: dict[int, list[PersonMention]] = defaultdict(list)
        # Only the sample data set is resolved. The department's test register masks every name
        # ("Test Accused-12"), so matching those labels would invent identities.
        sample_cases = select(Case.id).where(Case.dataset == "sample")
        for m in self.s.scalars(select(PersonMention).where(PersonMention.role == "accused",
                                                              PersonMention.case_id.in_(sample_cases))):
            by_case[m.case_id].append(m)
        cps: list[CasePerson] = []
        for case_id, ms in by_case.items():
            c = cases[case_id]
            slots: dict[int, CasePerson] = {}
            loose: list[PersonMention] = []
            for m in sorted(ms, key=lambda m: (m.source != "register", m.id)):
                if m.accused_no:
                    cp = slots.get(m.accused_no)
                    if cp is None:
                        cp = CasePerson(len(cps), case_id, c.district_id, c.registered_on, accused_no=m.accused_no)
                        cps.append(cp)
                        slots[m.accused_no] = cp
                    self._add(cp, m)
                else:
                    loose.append(m)
            for m in loose:  # narrative documents: attach to the most similar accused in the same case
                best, best_cp = 0.0, None
                for cp in slots.values():
                    sim = _best_sim([m.name_raw], cp.names) or 0.0
                    if sim > best:
                        best, best_cp = sim, cp
                if best_cp is not None and best >= 0.7:
                    self._add(best_cp, m)
                else:
                    cp = CasePerson(len(cps), case_id, c.district_id, c.registered_on)
                    cps.append(cp)
                    self._add(cp, m)
                    slots[-cp.idx] = cp
        return cps

    def _add(self, cp: CasePerson, m: PersonMention) -> None:
        cp.mention_ids.append(m.id)
        cp.names.append(m.name_raw)
        if m.father_raw:
            cp.fathers.append(m.father_raw)
        if m.age and cp.case_date:
            cp.birth_years.append(cp.case_date.year - m.age)
        if m.village_id:
            cp.village_ids.append(m.village_id)
        if m.phone_norm:
            cp.phones.add(m.phone_norm)
        if m.alias_raw:
            cp.aliases.add(parse_name(m.alias_raw).tokens[0] if parse_name(m.alias_raw).tokens else m.alias_raw.lower())

    # -- step 2 -------------------------------------------------------------------------------------

    def candidate_pairs(self, cps: list[CasePerson]) -> set[tuple[int, int]]:
        blocks: dict[tuple, list[int]] = defaultdict(list)
        for cp in cps:
            for ph in cp.phones:
                blocks[("ph", ph)].append(cp.idx)
            keys = set()
            for n in cp.names:
                pn = parse_name(n)
                for t in pn.strong_tokens:
                    if len(t) >= 3:
                        keys.add(t[:4])
            for k in keys:
                blocks[("nm", cp.district_id, k)].append(cp.idx)
        pairs: set[tuple[int, int]] = set()
        for key, members in blocks.items():
            if len(members) > 600:  # an extremely common key gives no information on its own
                continue
            for i in range(len(members)):
                for j in range(i + 1, len(members)):
                    a, b = members[i], members[j]
                    if cps[a].case_id != cps[b].case_id:
                        pairs.add((a, b) if a < b else (b, a))
        return pairs

    # -- step 3 -------------------------------------------------------------------------------------

    def evidence(self, a: CasePerson, b: CasePerson, weights: dict[str, float]) -> Evidence:
        parts: dict[str, float] = {"prior": PRIOR_LOGODDS}
        ns = _best_sim(a.names, b.names, weights) or 0.0
        parts["name"] = 4.0 if ns >= 0.95 else 2.5 if ns >= 0.88 else 1.0 if ns >= 0.8 else -1.5 if ns >= 0.7 else -5.0
        fs = _best_sim(a.fathers, b.fathers)
        if fs is not None:
            parts["father"] = 3.0 if fs >= 0.9 else 1.5 if fs >= 0.8 else -1.0 if fs >= 0.7 else -3.5
        if a.birth_year and b.birth_year:
            d = abs(a.birth_year - b.birth_year)
            parts["age"] = 2.0 if d <= 1 else 0.5 if d <= 3 else -1.5 if d <= 5 else -4.0
        if a.village_ids and b.village_ids:
            va, vb = Counter(a.village_ids).most_common(1)[0][0], Counter(b.village_ids).most_common(1)[0][0]
            if va == vb:
                parts["residence"] = 2.5
            elif self.village_mandal.get(va) == self.village_mandal.get(vb):
                parts["residence"] = 0.8
            else:
                parts["residence"] = -1.2
        if a.phones and b.phones:
            parts["phone"] = 6.0 if a.phones & b.phones else -0.5
        if a.aliases and b.aliases and a.aliases & b.aliases:
            parts["alias"] = 1.5
        raw = ns if weights is None else (_best_sim(a.names, b.names) or 0.0)
        return Evidence(sum(parts.values()), parts, raw)

    @staticmethod
    def conflicts(a: CasePerson, b: CasePerson, ev: Evidence) -> bool:
        """Evidence strong enough that these two can never be the same person."""
        if a.case_id == b.case_id:
            return True
        return ev.parts.get("father", 0) <= -3.5 or ev.parts.get("age", 0) <= -4.0 or ev.name_sim < 0.6

    @staticmethod
    def _best_display(names: list[str]) -> str | None:
        """Prefer a complete, normally-cased name ('Kurra Ramesh') over initials or capitals."""
        import re

        counts = Counter(display_name(n) for n in names if len(n) > 3)
        if not counts:
            return None

        def quality(n: str) -> tuple:
            core = n.split("@")[0]
            words = core.split()
            full_words = [w for w in words if len(w.strip(".")) > 1]
            return (len(full_words) >= 2 and not re.search(r"\b[A-Z]\.?(\s|$)", core),
                    not core.isupper(), "@" not in n, counts[n])

        return max(counts, key=quality)

    # -- steps 4-5 ----------------------------------------------------------------------------------

    def run(self, actor: str = "system") -> dict:
        cps = self.build_case_persons()
        weights = token_weights([n for cp in cps for n in cp.names[:1]])
        pairs = self.candidate_pairs(cps)

        # Officer decisions from earlier runs, keyed by mention ids (stable across re-runs).
        m2cp = {mid: cp.idx for cp in cps for mid in cp.mention_ids}
        must, cannot = set(), set()
        for r in self.s.scalars(select(ReviewItem).where(ReviewItem.kind == "match",
                                                         ReviewItem.status.in_(["merged", "split"]))):
            a, b = m2cp.get(r.ref_a), m2cp.get(r.ref_b)
            if a is not None and b is not None:
                (must if r.status == "merged" else cannot).add((min(a, b), max(a, b)))

        scored: list[tuple[float, int, int, Evidence]] = []
        for a, b in pairs:
            ev = self.evidence(cps[a], cps[b], weights)
            if ev.probability >= 0.2 or (a, b) in must:
                scored.append((ev.score, a, b, ev))
        scored.sort(key=lambda t: t[0], reverse=True)

        parent = list(range(len(cps)))
        members: dict[int, list[int]] = {i: [i] for i in range(len(cps))}

        def find(x: int) -> int:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def can_merge(ra: int, rb: int) -> bool:
            for x in members[ra]:
                for y in members[rb]:
                    key = (min(x, y), max(x, y))
                    if key in cannot:
                        return False
                    if cps[x].case_id == cps[y].case_id:
                        return False
            # Check a sample of cross pairs for strong contradictions.
            for x in members[ra][:8]:
                for y in members[rb][:8]:
                    if self.conflicts(cps[x], cps[y], self.evidence(cps[x], cps[y], weights)):
                        return False
            return True

        def merge(ra: int, rb: int) -> None:
            if len(members[ra]) < len(members[rb]):
                ra, rb = rb, ra
            parent[rb] = ra
            members[ra].extend(members.pop(rb))

        for a, b in must:
            ra, rb = find(a), find(b)
            if ra != rb:
                merge(ra, rb)

        review: list[tuple[int, int, Evidence]] = []
        auto_links = 0
        for score, a, b, ev in scored:
            ra, rb = find(a), find(b)
            if ra == rb:
                continue
            p = ev.probability
            if p >= AUTO_MERGE_P and (a, b) not in cannot and can_merge(ra, rb):
                merge(ra, rb)
                auto_links += 1
            elif p >= REVIEW_P and (a, b) not in cannot:
                review.append((a, b, ev))

        # Write persons.
        self.s.execute(update(PersonMention).values(person_id=None, match_score=None))
        self.s.execute(delete(Person))
        self.s.execute(delete(ReviewItem).where(ReviewItem.kind == "match", ReviewItem.status == "open"))
        self.s.flush()
        cp_person: dict[int, int] = {}
        mention_rows = {m.id: m for m in self.s.scalars(select(PersonMention))}
        for root, idxs in members.items():
            group = [cps[i] for i in idxs]
            names = [n for cp in group for n in cp.names]
            latin = [n for n in names if n.isascii()] or names
            best_name = self._best_display(latin)
            fathers = [display_name(f) for cp in group for f in cp.fathers]
            villages = [v for cp in group for v in cp.village_ids]
            bys = [y for cp in group for y in cp.birth_years]
            person = Person(
                display_name=best_name or display_name(names[0]),
                father_name=Counter(fathers).most_common(1)[0][0] if fathers else None,
                birth_year=int(median(bys)) if bys else None,
                village_id=Counter(villages).most_common(1)[0][0] if villages else None,
                case_count=len({cp.case_id for cp in group}),
                aliases=sorted({display_name(n) for n in names})[:25],
                phones=sorted({p for cp in group for p in cp.phones}),
            )
            self.s.add(person)
            self.s.flush()
            for cp in group:
                cp_person[cp.idx] = person.id
                for mid in cp.mention_ids:
                    mention_rows[mid].person_id = person.id

        # Review queue: uncertain pairs that ended up in different people.
        seen = set()
        n_review = 0
        for a, b, ev in sorted(review, key=lambda t: -t[2].probability):
            pa, pb = cp_person[a], cp_person[b]
            if pa == pb or (min(pa, pb), max(pa, pb)) in seen:
                continue
            seen.add((min(pa, pb), max(pa, pb)))
            self.s.add(ReviewItem(
                kind="match", district_id=cps[a].district_id, ref_a=cps[a].mention_ids[0],
                ref_b=cps[b].mention_ids[0], score=round(ev.probability, 3),
                reason="Possibly the same person",
                payload={"evidence": {k: round(v, 2) for k, v in ev.parts.items()},
                         "person_a": pa, "person_b": pb},
            ))
            n_review += 1

        stats = {
            "case_persons": len(cps), "candidate_pairs": len(pairs), "auto_links": auto_links,
            "persons": len(members), "review_items": n_review,
            "repeat_offenders": sum(1 for idxs in members.values() if len({cps[i].case_id for i in idxs}) >= 2),
        }
        audit.record(self.s, actor=actor, action="resolve_entities", payload=stats)
        return stats
