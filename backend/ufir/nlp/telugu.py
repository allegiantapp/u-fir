"""Rule-based Telugu-script to Latin transliteration (no external dependency).

Good enough for matching: spellings are folded to a phonetic key afterwards, so the exact
romanisation convention (t/th, s/sh) does not matter. AI4Bharat IndicXlit can replace this in
the pilot for display-quality romanisation.
"""

from __future__ import annotations

VOWELS = {
    "అ": "a", "ఆ": "aa", "ఇ": "i", "ఈ": "ee", "ఉ": "u", "ఊ": "oo", "ఋ": "ru", "ౠ": "roo",
    "ఎ": "e", "ఏ": "e", "ఐ": "ai", "ఒ": "o", "ఓ": "o", "ఔ": "au",
}
SIGNS = {
    "ా": "aa", "ి": "i", "ీ": "ee", "ు": "u", "ూ": "oo", "ృ": "ru", "ౄ": "roo",
    "ె": "e", "ే": "e", "ై": "ai", "ొ": "o", "ో": "o", "ౌ": "au",
}
CONSONANTS = {
    "క": "k", "ఖ": "kh", "గ": "g", "ఘ": "gh", "ఙ": "n",
    "చ": "ch", "ఛ": "chh", "జ": "j", "ఝ": "jh", "ఞ": "n",
    "ట": "t", "ఠ": "th", "డ": "d", "ఢ": "dh", "ణ": "n",
    "త": "t", "థ": "th", "ద": "d", "ధ": "dh", "న": "n",
    "ప": "p", "ఫ": "ph", "బ": "b", "భ": "bh", "మ": "m",
    "య": "y", "ర": "r", "ల": "l", "వ": "v", "శ": "s", "ష": "sh", "స": "s", "హ": "h",
    "ళ": "l", "ఱ": "r",
}
VIRAMA = "్"
ANUSVARA = "ం"
VISARGA = "ః"
CANDRABINDU = "ఁ"
DIGITS = {chr(0x0C66 + i): str(i) for i in range(10)}
# Anusvara is romanised "n" before stops it assimilates to, otherwise "m" (Simha, Samskrutam).
NASAL_N_BEFORE = ("k", "g", "c", "j", "t", "d", "n")


def has_telugu(text: str) -> bool:
    return any("ఀ" <= c <= "౿" for c in text)


def transliterate(text: str) -> str:
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in CONSONANTS:
            out.append(CONSONANTS[c])
            nxt = text[i + 1] if i + 1 < n else ""
            if nxt == VIRAMA:
                i += 2
                continue
            if nxt in SIGNS:
                out.append(SIGNS[nxt])
                i += 2
                continue
            out.append("a")
        elif c in VOWELS:
            out.append(VOWELS[c])
        elif c == ANUSVARA:
            nxt_cons = CONSONANTS.get(text[i + 1], "") if i + 1 < n else ""
            out.append("n" if nxt_cons.startswith(NASAL_N_BEFORE) else "m")
        elif c == VISARGA:
            out.append("h")
        elif c == CANDRABINDU:
            pass
        elif c in DIGITS:
            out.append(DIGITS[c])
        else:
            out.append(c)
        i += 1
    return "".join(out)


def romanize_name(text: str) -> str:
    """Transliterate if needed and title-case each word: 'కొల్ల రమణ' -> 'Kolla Ramana'."""
    t = transliterate(text) if has_telugu(text) else text
    return " ".join(w[:1].upper() + w[1:] for w in t.split())
