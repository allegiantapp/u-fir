"""Match written place names (any spelling, English or Telugu) to gazetteer villages."""

from __future__ import annotations

import re
from dataclasses import dataclass

from rapidfuzz import fuzz, process

from ufir.nlp.names import fold
from ufir.nlp.telugu import has_telugu, transliterate

_SUFFIXES = re.compile(
    r"\((?:V|M|v|m)\)|\bvillage\b|\bmandal\b|\bR/o\b|\br/o\b|\bresident of\b", re.I,
)
_SUFFIXES_TE = re.compile(r"గ్రామంలో|గ్రామం|మండలం")


def place_key(text: str) -> str:
    # Strip Telugu suffix words before transliterating, so "... గ్రామం" (village) is not kept as a name part.
    t = _SUFFIXES_TE.sub(" ", text)
    t = transliterate(t) if has_telugu(t) else t
    t = _SUFFIXES.sub(" ", t)
    words = re.findall(r"[A-Za-z]+", t)
    return "".join(fold(w) for w in words)


@dataclass
class VillageRef:
    village_id: str
    mandal_id: str
    district_id: str
    name_en: str
    lat: float | None
    lon: float | None


class Gazetteer:
    def __init__(self, villages: list[dict], mandal_names: dict[str, str]):
        self.refs: dict[str, VillageRef] = {}
        self.keys: list[str] = []
        self.key_owner: list[str] = []
        self.mandal_keys = {place_key(n): mid for mid, n in mandal_names.items()}
        for v in villages:
            self.refs[v["village_id"]] = VillageRef(v["village_id"], v["mandal_id"], v["district_id"],
                                                    v["name_en"], v.get("lat"), v.get("lon"))
            names = [v["name_en"], *(v.get("alt_names") or [])]
            if v.get("name_te"):
                names.append(v["name_te"])
            names += v.get("alt_names_te") or []
            for n in names:
                k = place_key(n)
                if k:
                    self.keys.append(k)
                    self.key_owner.append(v["village_id"])

    def match(self, text: str, district_id: str | None = None, min_score: float = 82) -> tuple[str | None, float]:
        """Best village for a written place. The first comma-separated part is the village; a
        following '<X> (M)' / '<X> Mandal' narrows the search."""
        if not text:
            return None, 0.0
        parts = [p for p in re.split(r"[,;]", text) if p.strip()]
        key = place_key(parts[0])
        if not key:
            return None, 0.0
        mandal_id = None
        for p in parts[1:]:
            mk = place_key(p)
            if mk in self.mandal_keys:
                mandal_id = self.mandal_keys[mk]
        cands = [(k, o) for k, o in zip(self.keys, self.key_owner)
                 if (district_id is None or self.refs[o].district_id == district_id)
                 and (mandal_id is None or self.refs[o].mandal_id == mandal_id)]
        if not cands:
            cands = list(zip(self.keys, self.key_owner))
        best = process.extractOne(key, [k for k, _ in cands], scorer=fuzz.ratio)
        if not best or best[1] < min_score:
            return None, float(best[1]) if best else 0.0
        return cands[best[2]][1], float(best[1])
