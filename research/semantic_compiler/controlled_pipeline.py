"""Controlled VSO pipeline. Candidate readings, not verified facts."""
import re
from dataclasses import dataclass
from .morph_candidates import Analysis
from .syntax_lattice import vso_readings

# Explicit forms only. No claim of general Arabic coverage.
LEXICON = {
    "يقرأ": (Analysis("قرأ", "verb", (("tense","present"),("person","3"),("gender","m"))),),
    "تقرأ": (Analysis("قرأ", "verb", (("tense","present"),("person","3"),("gender","f"))),
             Analysis("قرأ", "verb", (("tense","present"),("person","2"),("gender","m")))),
    "أحمد": (Analysis("أحمد","proper",(("number","singular"),("gender","m"))),),
    "خالد": (Analysis("خالد","proper",(("number","singular"),("gender","m"))),),
    "سارة": (Analysis("سارة","proper",(("number","singular"),("gender","f"))),),
    "كتاب": (Analysis("كتاب","noun",(("number","singular"),("gender","m"))),),
    "رسالة": (Analysis("رسالة","noun",(("number","singular"),("gender","f"))),),
}
@dataclass(frozen=True)
class Token:
    surface: str
    start: int
    end: int
    analyses: tuple

@dataclass(frozen=True)
class Result:
    tokens: tuple
    readings: tuple
    status: str

def analyze(text):
    """Exactly three whitespace-separated words in controlled VSO grammar.
    No implicit subject, case inference, punctuation, or coreference.
    Unknown tokens and original offsets are preserved.
    """
    if not isinstance(text, str):
        raise TypeError("text must be str")
    tokens = tuple(Token(m.group(), m.start(), m.end(), LEXICON.get(m.group(), ()))
                   for m in re.finditer(r"\S+", text))
    if len(tokens) != 3 or any(not t.analyses for t in tokens):
        return Result(tokens, (), "UNSUPPORTED")
    readings = vso_readings(*(t.analyses for t in tokens))
    return Result(tokens, readings, "CANDIDATES" if readings else "NO_MATCH")
