"""Bad-language check for every piece of text that can end up in an ad.

A plain word list (English, Banglish typed in Latin letters, and Bangla script). It is a safety net, not a
promise that nothing rude slips through: it catches the common words, tolerates simple disguises
(f*ck, fuuuck, sh1t) and matches whole words so that harmless words such as "class" or "Scunthorpe" pass.
Add words to the lists below when you meet one that was missed.
"""

import re
import unicodedata
from dataclasses import dataclass

# Latin-letter words. Matched as whole words, with a trailing s/es/ed/ing allowed.
LATIN_WORDS = frozenset(
    [
        "fuck",
        "fucker",
        "fucking",
        "fucked",
        "motherfucker",
        "shit",
        "shitty",
        "bullshit",
        "bitch",
        "bastard",
        "asshole",
        "arsehole",
        "dickhead",
        "cunt",
        "pussy",
        "slut",
        "whore",
        "wanker",
        "prick",
        "twat",
        "bollocks",
        "crap",
        "piss",
        "pissed",
        "damn",
        "dammit",
        "porn",
        "porno",
        "pornography",
        "nude",
        "nudes",
        "naked",
        "boobs",
        "tits",
        "horny",
        "blowjob",
        "handjob",
        "orgasm",
        "nigger",
        "nigga",
        "faggot",
        "fag",
        "retard",
        "retarded",
        "tranny",
        "idiot",
        "moron",
        "imbecile",
        "wtf",
        "stfu",
        "magi",
        "maagi",
        "magir",
        "khankir",
        "khanki",
        "khankirpola",
        "chod",
        "chodna",
        "chudi",
        "chuda",
        "chudai",
        "chudbo",
        "madarchod",
        "bhosdi",
        "bhosdike",
        "bokachoda",
        "gandu",
        "lund",
        "haramjada",
        "harami",
        "haramzada",
        "shuor",
        "kuttar",
        "bhodai",
    ]
)

# Bangla script. These are matched anywhere inside a word because Bangla adds endings to words.
BANGLA_PARTS = (
    "মাগি",
    "মাগী",
    "খানকি",
    "খানকী",
    "চুদ",
    "চোদ",
    "হারামি",
    "হারামজাদা",
    "গান্ডু",
    "বেশ্যা",
    "বেশ্যা",
    "শুয়োর",
    "কুত্তার বাচ্চা",
    "বোকাচোদা",
    "মাদারচোদ",
)

_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s", "!": "i"})
_TOKEN = re.compile(r"[\w'’*#@$!]+", re.UNICODE)
_REPEAT = re.compile(r"(.)\1{2,}")
_SUFFIX = re.compile(r"(?:s|es|ed|ing|er|y)$")
_MIN_WILDCARD_LETTERS = 2  # "*" alone or "a*" would match far too many words


@dataclass(frozen=True)
class BadWord:
    """One rude word found: the word as written and the list entry it matched."""

    word: str  # as the user typed it


def _forms(token: str) -> set[str]:
    plain = unicodedata.normalize("NFKC", token).lower().rstrip("!#@$'’")  # "shit!" is still "shit"
    forms = set()
    for base in (plain, plain.translate(_LEET).strip("'’")):
        forms |= {base, _REPEAT.sub(r"\1", base), _REPEAT.sub(r"\1\1", base)}
    forms |= {_SUFFIX.sub("", f) for f in list(forms)}
    return {f for f in forms if f}


def _wildcard_match(base: str) -> bool:
    """f*ck, sh*t: a * stands for any one letter."""
    if "*" not in base or len(base.replace("*", "")) < _MIN_WILDCARD_LETTERS:
        return False
    pattern = re.compile("^" + "".join("." if c == "*" else re.escape(c) for c in base) + "$")
    return any(pattern.match(w) for w in LATIN_WORDS)


def find_bad_words(*texts: str | None) -> list[str]:
    """The rude words found in the given texts, as the user typed them, without repeats."""
    found: list[str] = []
    for text in texts:
        if not text:
            continue
        for part in BANGLA_PARTS:
            if part in text and part not in found:
                found.append(part)
        for match in _TOKEN.finditer(text):
            raw = match.group(0)
            forms = _forms(raw)
            if (
                any(form in LATIN_WORDS for form in forms) or any(_wildcard_match(form) for form in forms)
            ) and raw not in found:
                found.append(raw)
    return found


def bad_words_message(words: list[str], where: str = "text") -> str:
    """Return a plain message naming the rude words found and where."""
    shown = ", ".join(f"“{w}”" for w in words[:3])
    return (
        f"Please remove the rude or inappropriate word(s) {shown} from the {where}. "
        "AdBanao ads must be suitable for everyone."
    )
