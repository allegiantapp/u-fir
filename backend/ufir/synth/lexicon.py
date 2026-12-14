"""Telugu name lexicon and realistic spelling-variant generation for synthetic records.

Telugu spellings should be reviewed by a native speaker before any public demo.
"""

from __future__ import annotations

import random
import re

# (English romanisation, Telugu script)
SURNAMES = [
    ("Kolla", "కొల్ల"), ("Bandaru", "బండారు"), ("Pilla", "పిల్ల"), ("Kona", "కోన"), ("Boddu", "బొడ్డు"),
    ("Chintala", "చింతల"), ("Kandula", "కందుల"), ("Pothula", "పోతుల"), ("Vemula", "వేముల"),
    ("Thota", "తోట"), ("Gorle", "గొర్లె"), ("Gedela", "గేదెల"), ("Paila", "పైల"), ("Bonthu", "బొంతు"),
    ("Dasari", "దాసరి"), ("Pasupuleti", "పసుపులేటి"), ("Mekala", "మేకల"), ("Tammineni", "తమ్మినేని"),
    ("Gollapalli", "గొల్లపల్లి"), ("Duvvuri", "దువ్వూరి"), ("Jami", "జామి"), ("Karri", "కర్రి"),
    ("Lanka", "లంక"), ("Maddila", "మద్దిల"), ("Nalla", "నల్ల"), ("Uppada", "ఉప్పాడ"), ("Yarra", "యర్ర"),
    ("Allu", "అల్లు"), ("Chukka", "చుక్క"), ("Ganta", "గంట"), ("Kurra", "కుర్ర"), ("Mutyala", "ముత్యాల"),
    ("Neelam", "నీలం"), ("Sunkara", "సుంకర"), ("Bodapati", "బోడపాటి"), ("Golla", "గొల్ల"),
    ("Rongali", "రొంగలి"),
]
MUSLIM_SURNAMES = [("Shaik", "షేక్"), ("Syed", "సయ్యద్")]

MALE_GIVEN = [
    ("Venkata Ramana", "వెంకటరమణ"), ("Srinivasa Rao", "శ్రీనివాసరావు"), ("Appa Rao", "అప్పారావు"),
    ("Satyanarayana", "సత్యనారాయణ"), ("Nagaraju", "నాగరాజు"), ("Rambabu", "రాంబాబు"),
    ("Ramesh", "రమేష్"), ("Suresh", "సురేష్"), ("Naresh", "నరేష్"), ("Ravi Kumar", "రవికుమార్"),
    ("Raju", "రాజు"), ("Prasad", "ప్రసాద్"), ("Mahesh", "మహేష్"), ("Gopi", "గోపి"),
    ("Chinna Rao", "చిన్నారావు"), ("Simhachalam", "సింహాచలం"), ("Tirupati Rao", "తిరుపతిరావు"),
    ("Murali", "మురళి"), ("Hanumantha Rao", "హనుమంతరావు"), ("Lakshmana Rao", "లక్ష్మణరావు"),
    ("Bhaskar", "భాస్కర్"), ("Durga Prasad", "దుర్గాప్రసాద్"), ("Krishna", "కృష్ణ"),
    ("Eswara Rao", "ఈశ్వరరావు"), ("Anjaneyulu", "ఆంజనేయులు"), ("Koteswara Rao", "కోటేశ్వరరావు"),
    ("Kishore", "కిషోర్"), ("Sai Kumar", "సాయికుమార్"), ("Siva", "శివ"), ("Ramu", "రాము"),
    ("Venkatesh", "వెంకటేష్"), ("Narasimha", "నరసింహ"), ("Sankar", "శంకర్"), ("Rajesh", "రాజేష్"),
    ("Govinda", "గోవింద"), ("Appala Raju", "అప్పలరాజు"), ("Ramana", "రమణ"),
]
MUSLIM_MALE_GIVEN = [("Basha", "బాషా"), ("Rafi", "రఫీ"), ("Khaja", "ఖాజా"), ("Mastan", "మస్తాన్"),
                     ("Ismail", "ఇస్మాయిల్")]
FEMALE_GIVEN = [
    ("Lakshmi", "లక్ష్మి"), ("Padma", "పద్మ"), ("Durga", "దుర్గ"), ("Ramanamma", "రమణమ్మ"),
    ("Appalamma", "అప్పలమ్మ"), ("Sarada", "శారద"), ("Kumari", "కుమారి"),
    ("Venkatalakshmi", "వెంకటలక్ష్మి"), ("Mangamma", "మంగమ్మ"), ("Parvathi", "పార్వతి"),
    ("Sita", "సీత"), ("Rani", "రాణి"), ("Nookalamma", "నూకాలమ్మ"),
]
NICKNAMES = [("Chinna", "చిన్న"), ("Pedda", "పెద్ద"), ("Babji", "బాబ్జీ"), ("Bujji", "బుజ్జి"),
             ("Nani", "నాని"), ("Pandu", "పండు"), ("Srinu", "శ్రీను"), ("Kittu", "కిట్టు")]

OUTLET_NAME_PARTS = ["Sri Lakshmi", "Sri Venkateswara", "Sai Ram", "Durga", "Sri Sai", "Kanaka Durga",
                     "Balaji", "Sri Rama", "Vijaya", "Sri Krishna", "Annapurna", "Satya", "Ganesh"]


# --- Spelling variation -------------------------------------------------------------------------

_SWAPS = [
    (r"aa", "a"), (r"(?<=[^aeiou])a(?=[^aeiou])", "aa"), (r"ee", "i"), (r"(?<=[^aeiou])i(?=[^aeiou])", "ee"),
    (r"oo", "u"), (r"(?<=[^aeiou])u(?=[^aeiou])", "oo"), (r"th", "t"), (r"(?<=[^aeioush])t", "th"),
    (r"dh", "d"), (r"sh", "s"), (r"ksh", "x"), (r"x", "ksh"), (r"v", "w"), (r"Sri", "Sree"),
    (r"Sree", "Sri"), (r"Rao\b", "Rau"), (r"([lpdtn])\1", r"\1"), (r"(?<=[aeiou])([lpnt])(?=[aeiou])", r"\1\1"),
    (r"a\b", ""),
]


def misspell(word: str, rng: random.Random, n: int = 1) -> str:
    """Apply n plausible romanisation changes (vowel length, aspirates, doubled letters, ...)."""
    w = word
    for _ in range(n):
        candidates = [(p, r) for p, r in _SWAPS if re.search(p, w)]
        if not candidates:
            break
        p, r = rng.choice(candidates)
        matches = list(re.finditer(p, w))
        m = rng.choice(matches)
        w = w[: m.start()] + m.expand(r) + w[m.end():]
    return w if len(w) >= 2 else word


def initial(word: str) -> str:
    return word[0].upper() + "."


def render_name(surname: str, given: str, rng: random.Random, style: str | None = None,
                nickname: str | None = None, noise: float = 0.25) -> tuple[str, str]:
    """Render a person's English name the way a record-writer might. Returns (text, style)."""
    styles = ["surname_first", "initial_first", "given_first", "given_initial", "given_only",
              "joined", "caps"]
    weights = [30, 25, 12, 10, 6, 10, 7]
    style = style or rng.choices(styles, weights)[0]
    g_parts = given.split()
    if rng.random() < noise:
        g_parts = [misspell(p, rng) for p in g_parts]
    s = misspell(surname, rng) if rng.random() < noise * 0.6 else surname
    if style == "surname_first":
        text = f"{s} {' '.join(g_parts)}"
    elif style == "initial_first":
        if len(g_parts) > 1 and rng.random() < 0.5:
            text = f"{initial(s)}{initial(g_parts[0])} {' '.join(g_parts[1:])}"
        else:
            text = f"{initial(s)} {' '.join(g_parts)}"
    elif style == "given_first":
        text = f"{' '.join(g_parts)} {s}"
    elif style == "given_initial":
        text = f"{' '.join(g_parts)} {s[0]}"
    elif style == "given_only":
        text = " ".join(g_parts)
    elif style == "joined":
        text = f"{s} {''.join(p.lower() if i else p for i, p in enumerate(g_parts))}"
    else:  # caps
        text = f"{s} {' '.join(g_parts)}".upper()
    if nickname and rng.random() < 0.45:
        text += f" @ {nickname}"
    return text, style


def render_name_te(surname_te: str, given_te: str, nickname_te: str | None, rng: random.Random) -> str:
    text = f"{surname_te} {given_te}"
    if nickname_te and rng.random() < 0.4:
        text += f" @ {nickname_te}"
    return text


def village_variant(name: str, rng: random.Random) -> str:
    """Village names also drift: Kotturu / Kottur / Kothuru."""
    r = rng.random()
    if r < 0.6:
        return name
    if r < 0.8:
        return misspell(name, rng)
    if r < 0.9 and name.endswith("u"):
        return name[:-1]
    return name.upper()
