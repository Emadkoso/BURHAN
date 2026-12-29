"""Bounded discourse resolution, not a general Arabic parser.

Only two sentences: وصل NAME [و NAME]. هو/هي [لا] يحب/تحب NAME.
Candidates are explicit names in the first sentence. Gender is a small
lexicon, not a guess. Unsupported syntax and ambiguous references abstain.
"""
from dataclasses import dataclass
import re
from .semantic import normalize

GENDER = {"أحمد": "m", "خالد": "m", "محمد": "m", "علي": "m",
          "عمر": "m", "سارة": "f"}
NAME = "(?:" + "|".join(GENDER) + ")"

@dataclass(frozen=True)
class Resolution:
    subject: str
    object: str
    negated: bool
    antecedent_candidates: tuple

def resolve_discourse(text):
    if not isinstance(text, str) or any(c in text for c in "?؟!"):
        return None
    s = normalize(text)
    m = re.fullmatch(
        rf"وصل ({NAME})(?: و({NAME}))?[.،] (هو|هي) (لا )?(يحب|تحب) ({NAME})", s)
    if not m:
        return None
    a, b, pronoun, neg, verb, obj = m.groups()
    gender = "m" if pronoun == "هو" else "f"
    if (verb == "يحب") != (gender == "m"):
        return None
    candidates = tuple(dict.fromkeys(n for n in (a, b) if n and GENDER[n] == gender))
    if len(candidates) != 1 or candidates[0] == obj:
        return None
    return Resolution(candidates[0], obj, bool(neg), candidates)
