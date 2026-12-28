"""Experimental closed-lexicon morphology. No stemming guesses or implicit diacritic removal."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Analysis:
    lemma: str
    pos: str
    features: tuple = ()

# Hand-authored examples; not imported Quran annotations.
LEXICON = {
    "علم": (Analysis("عَلِمَ", "verb", (("tense","past"),)),
            Analysis("عَلَم", "noun"), Analysis("عِلْم", "noun")),
    "كتب": (Analysis("كَتَبَ", "verb", (("tense","past"),)),
            Analysis("كِتَاب", "noun", (("number","plural"),))),
    "يقرأ": (Analysis("قرأ", "verb", (("tense","present"),("person","3"),("gender","m"))),),
    "تقرأ": (Analysis("قرأ", "verb", (("tense","present"),("person","3"),("gender","f"))),
             Analysis("قرأ", "verb", (("tense","present"),("person","2"),("gender","m")))),
}

def analyze_word(token):
    """Return all known analyses; empty means unknown, not invalid Arabic."""
    return LEXICON.get(token, ())

def constrain(analyses, *, pos=None, features=()):
    """Filter only by explicitly supplied grammatical constraints."""
    return tuple(a for a in analyses if (pos is None or a.pos == pos)
                 and all(dict(a.features).get(k) == v for k,v in features))

def analyze_tokens(tokens):
    return tuple(analyze_word(t) for t in tokens)
