"""Name normalisation and comparison tuned for Telugu naming conventions.

Telugu names usually put the family name (intiperu) first and often shorten it to an initial:
"Kolla Venkata Ramana", "K. V. Ramana", "Venkataramana K" and "Ramana @ Chinna" can all be one
person. Comparison therefore ignores word order, lets an initial match a full word, folds common
romanisation variants, and gives very common suffixes little weight.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache

from rapidfuzz.distance import Indel, JaroWinkler

from ufir.nlp.telugu import has_telugu, transliterate

# Very common name parts that carry little identifying information.
WEAK_TOKENS = {"rao", "babu", "kumar", "devi", "amma", "naidu", "reddy", "sri", "venkata", "md", "mohammad",
               "mohammed", "shaik", "sk", "syed"}

# Honorifics, relation markers and noise words that are not part of the name itself.
STOP_TOKENS = {"mr", "mrs", "smt", "sri", "shri", "late", "accused", "a1", "a2", "a3", "a4", "a5",
               "s/o", "d/o", "w/o", "so", "do", "wo", "son", "of", "alias"}

# Spelling variants that should fold to one key (applied to whole tokens).
TOKEN_VARIANTS = {
    "srinu": "srinivas", "seenu": "srinivas", "sreenu": "srinivas", "srinivasa": "srinivas",
    "venkat": "venkata", "venkta": "venkata", "venkatesh": "venkatesh",
    "laxmi": "lakshmi", "luxmi": "lakshmi", "lakshmamma": "lakshmamma",
    "ramu": "rama", "satyam": "satyanarayana", "satti": "satyanarayana",
    "appalaraju": "appalaraju", "nagesh": "nagesh", "chinnodu": "chinna",
    "mohd": "mohammad", "md": "mohammad", "mahammad": "mohammad", "sk": "shaik", "shaikh": "shaik",
    "sheik": "shaik", "raavu": "rao", "ravu": "rao", "rau": "rao",
}

# Common Telugu name parts, used to split compounds: "Venkataramana" -> "venkata" + "ramana",
# "Srinivasarao" -> "srinivasa" + "rao".
NAME_PARTS = {
    "venkata", "ramana", "rama", "krishna", "lakshmi", "narayana", "satya", "durga", "prasad", "appala",
    "appa", "naga", "raju", "rao", "babu", "kumar", "srinivasa", "srinivas", "siva", "sai", "chinna",
    "peda", "surya", "rambabu", "hanumantha", "lakshmana", "simhachalam", "tirupati", "gopala",
    "mohana", "rajeswari", "kumari", "devi", "amma", "ratna", "subba", "seetha", "sita", "rami",
    "ranga", "anjaneya", "veera", "bhaskara", "durgaprasad", "eswara", "mallikarjuna", "raavu",
}

_RE_SPLIT = re.compile(r"[^a-z]+")


@lru_cache(maxsize=200_000)
def fold(token: str) -> str:
    """Phonetic folding of one romanised token."""
    t = token.lower()
    t = TOKEN_VARIANTS.get(t, t)
    for a, b in (
        ("ksh", "ks"), ("x", "ks"), ("sh", "s"), ("th", "t"), ("dh", "d"), ("bh", "b"), ("kh", "k"),
        ("gh", "g"), ("ph", "p"), ("chh", "ch"), ("w", "v"), ("z", "j"), ("q", "k"), ("ck", "k"),
        ("ee", "i"), ("ii", "i"), ("oo", "u"), ("ou", "u"), ("aa", "a"), ("ai", "e"), ("ey", "e"),
        ("y", "i"),
    ):
        t = t.replace(a, b)
    t = re.sub(r"(.)\1+", r"\1", t)  # collapse doubled letters
    if t.startswith("sre") or t.startswith("sri"):
        t = "sri" + t[3:]
    if len(t) > 3 and t.endswith("a"):
        t = t[:-1]  # Venkata ~ Venkat, Ramana ~ Raman
    return t


@dataclass
class ParsedName:
    raw: str
    tokens: list[str] = field(default_factory=list)  # folded full-word tokens
    initials: list[str] = field(default_factory=list)  # single letters
    alias: str | None = None

    @property
    def strong_tokens(self) -> list[str]:
        return [t for t in self.tokens if t not in {fold(w) for w in WEAK_TOKENS}]

    @property
    def key(self) -> str:
        """Blocking key: the longest strong token's first 4 letters."""
        toks = self.strong_tokens or self.tokens
        if not toks:
            return ""
        return max(toks, key=len)[:4]


def _light(word: str) -> str:
    """Light normalisation that keeps word boundaries intact (used only for compound splitting)."""
    w = word.lower()
    for a, b in (("ksh", "ks"), ("x", "ks"), ("th", "t"), ("dh", "d"), ("sh", "s"), ("bh", "b"),
                 ("aa", "a"), ("ee", "i"), ("oo", "u"), ("w", "v"), ("sree", "sri")):
        w = w.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", w)


@lru_cache(maxsize=1)
def _light_parts() -> list[str]:
    return sorted({_light(p) for p in NAME_PARTS}, key=len, reverse=True)


@lru_cache(maxsize=50_000)
def split_compound(word: str) -> list[str]:
    """Split a romanised compound name into known parts, else return it whole.

    "Venkataramana" -> venkata + ramana, "Sathyanarayana" -> satya + narayana.
    """
    w = _light(word)
    if len(w) < 7:
        return [word.lower()]

    def go(s: str) -> list[str] | None:
        if not s:
            return []
        if s in ("vu", "u"):  # Telugu "raavu" / "rao" endings
            return []
        for p in _light_parts():
            if s.startswith(p):
                rest = go(s[len(p):])
                if rest is not None:
                    return [p, *rest]
        return None

    parts = go(w)
    return parts if parts and len(parts) > 1 else [word.lower()]


def _split_alias(raw: str) -> tuple[str, str | None]:
    m = re.split(r"\s*(?:@|\balias\b|\balias:)\s*", raw, maxsplit=1, flags=re.I)
    if len(m) == 2:
        return m[0], m[1]
    return raw, None


@lru_cache(maxsize=100_000)
def parse_name(raw: str) -> ParsedName:
    text = transliterate(raw) if has_telugu(raw) else raw
    main, alias = _split_alias(text)
    # Expand joined initials like "K.V.Ramana" -> "K V Ramana".
    main = re.sub(r"\b([A-Za-z])\.(?=[A-Za-z])", r"\1 ", main)
    tokens: list[str] = []
    initials: list[str] = []
    for w in _RE_SPLIT.split(main.lower()):
        if not w or w in STOP_TOKENS:
            continue
        if len(w) == 1:
            initials.append(w)
        else:
            tokens.extend(fold(p) for p in split_compound(w))
    return ParsedName(raw=raw, tokens=tokens, initials=initials,
                      alias=fold(_RE_SPLIT.sub("", alias.lower())) if alias else None)


def _token_sim(a: str, b: str) -> float:
    """Jaro-Winkler forgives typos but over-rewards shared prefixes (ram/ramesh), so it is
    capped by the stricter edit-based similarity when the two words differ substantially."""
    if a == b:
        return 1.0
    jw = JaroWinkler.similarity(a, b)
    indel = Indel.normalized_similarity(a, b)
    return jw if indel >= 0.8 else min(jw, indel)


def name_similarity(a: str, b: str, weights: dict[str, float] | None = None) -> float:
    """0..1 similarity between two raw name strings, order-insensitive, initial-aware.

    `weights` optionally down-weights common tokens (e.g. surnames shared by a whole village),
    as computed by `token_weights` over the corpus.
    """
    pa, pb = parse_name(a), parse_name(b)
    if not pa.tokens and not pb.tokens:
        return 0.0
    if pa.alias and (pa.alias in pb.tokens or pa.alias == pb.alias):
        return 0.95
    if pb.alias and pb.alias in pa.tokens:
        return 0.95

    ta, tb = _join_compounds(pa.tokens, pb.tokens), _join_compounds(pb.tokens, pa.tokens)
    # Align each full token of the shorter name with its best partner in the longer one.
    if len(ta) <= len(tb):
        short_t, long_t, short_i, long_i = ta, tb, pa.initials, pb.initials
    else:
        short_t, long_t, short_i, long_i = tb, ta, pb.initials, pa.initials
    weak = _weak_folded()
    total_w, score = 0.0, 0.0
    used: set[int] = set()
    for t in short_t:
        best, best_j = 0.0, -1
        for j, u in enumerate(long_t):
            if j in used:
                continue
            s = _token_sim(t, u)
            if s > best:
                best, best_j = s, j
        w = 0.35 if t in weak else (weights.get(t, 1.0) if weights else 1.0)
        total_w += w
        score += w * best
        if best_j >= 0 and best > 0.85:
            used.add(best_j)
    if total_w == 0:
        return 0.0
    base = score / total_w  # how well the full words agree, 0..1

    # Initials adjust that agreement. One that matches a remaining word or initial on the other
    # side ("K." ~ "Kolla", "T." ~ "T") is mild support. One that contradicts the other side's
    # remaining words is evidence against. One with nothing to compare against is neutral.
    leftovers = [u for j, u in enumerate(long_t) if j not in used and u not in weak]
    other_inits = list(long_i)
    adjust = 0.0
    for ini in short_i:
        hit = next((u for u in leftovers if u.startswith(ini)), None)
        if hit is not None:
            leftovers.remove(hit)
            adjust += 0.03
        elif ini in other_inits:
            other_inits.remove(ini)
            adjust += 0.03
        elif leftovers or other_inits:
            adjust -= 0.25
    # The longer name's initials can likewise explain the shorter name's unmatched words.
    unexplained = max(0, len(leftovers) - len(other_inits))
    return max(0.0, min(1.0, base + adjust - 0.08 * unexplained))


@lru_cache(maxsize=1)
def _weak_folded() -> frozenset[str]:
    return frozenset(fold(w) for w in WEAK_TOKENS)


def _join_compounds(tokens: list[str], other: list[str]) -> list[str]:
    """Merge adjacent tokens when together they spell a word of the other name
    ("ravi" + "kumar" ~ "ravikumar")."""
    if len(tokens) < 2 or not other:
        return tokens
    out: list[str] = []
    i = 0
    while i < len(tokens):
        if i + 1 < len(tokens):
            joined = fold(tokens[i] + tokens[i + 1])
            if any(_token_sim(joined, o) >= 0.92 for o in other if len(o) >= 6):
                out.append(joined)
                i += 2
                continue
        out.append(tokens[i])
        i += 1
    return out


def token_weights(names: list[str], floor: float = 0.4) -> dict[str, float]:
    """Inverse-frequency weights: tokens shared by many records (common surnames) count less."""
    import math
    from collections import Counter

    df: Counter[str] = Counter()
    for n in names:
        df.update(set(parse_name(n).tokens))
    if not df:
        return {}
    total = len(names)
    top = math.log(total + 1)
    return {t: max(floor, math.log((total + 1) / (c + 1)) / top * 1.6) for t, c in df.items()}


def display_name(raw: str) -> str:
    """Readable romanised form of a raw name (keeps Telugu readable for matching UIs)."""
    text = transliterate(raw) if has_telugu(raw) else raw
    text = re.sub(r"\s+", " ", text).strip(" ,.;")
    return " ".join(w[:1].upper() + w[1:] if w.islower() else w for w in text.split())
