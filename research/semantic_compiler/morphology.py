"""Conservative surface morphology for a small, explicit Arabic lexicon.

Offsets always refer to the original string. This is not a general analyzer.
Unknown tokens are retained; alternatives are never silently disambiguated.
"""
from dataclasses import dataclass
import re

@dataclass(frozen=True)
class Analysis:
    lemma: str
    pos: str
    features: tuple = ()

@dataclass(frozen=True)
class Token:
    surface: str
    start: int
    end: int
    analyses: tuple

# Explicit forms only. Ambiguous forms retain all listed readings.
LEXICON = {
    "أحمد": (Analysis("أحمد", "proper", ("m", "sg")),),
    "خالد": (Analysis("خالد", "proper", ("m", "sg")),),
    "سارة": (Analysis("سارة", "proper", ("f", "sg")),),
    "عاد": (Analysis("عاد", "verb", ("past", "m", "sg", "3")),),
    "عادت": (Analysis("عاد", "verb", ("past", "f", "sg", "3")),),
    "ذهب": (Analysis("ذهب", "verb", ("past", "m", "sg", "3")),
            Analysis("ذهب", "noun", ("m", "sg"))),
    "ذهبت": (Analysis("ذهب", "verb", ("past", "f", "sg", "3")),
             Analysis("ذهب", "verb", ("past", "sg", "1")),
             Analysis("ذهب", "verb", ("past", "sg", "2"))),
    "منزله": (Analysis("منزل", "noun", ("possessive", "3", "m", "sg")),),
    "منزلها": (Analysis("منزل", "noun", ("possessive", "3", "f", "sg")),),
    "كتابه": (Analysis("كتاب", "noun", ("possessive", "3", "m", "sg")),),
    "كتابها": (Analysis("كتاب", "noun", ("possessive", "3", "f", "sg")),),
    "هو": (Analysis("هو", "pronoun", ("3", "m", "sg")),),
    "هي": (Analysis("هي", "pronoun", ("3", "f", "sg")),),
    "إلى": (Analysis("إلى", "preposition"),),
}
# Preserve Arabic diacritics in surface spans; remove only vocalization for lookup.
MARKS = re.compile(r"[\u064b-\u0652\u0670]")
WORDS = re.compile(r"[\u0621-\u063a\u0641-\u064a\u064b-\u0652\u0670]+")

def analyze_morphology(text):
    if not isinstance(text, str):
        raise TypeError("text must be str")
    return tuple(Token(m.group(), m.start(), m.end(),
                       LEXICON.get(MARKS.sub("", m.group()), ()))
                 for m in WORDS.finditer(text))
