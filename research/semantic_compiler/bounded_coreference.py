"""Experimental bounded coreference: explicit two-clause patterns only.

No general pronoun resolution. Ambiguous antecedents must remain unknown.
"""
import re
from .semantic import normalize

NAMES = ("أحمد", "خالد", "محمد", "علي", "سارة", "عمر")

def resolve(text):
    """Return a resolved second clause only for a unique explicit antecedent.

    Pattern: وصل NAME. هو يحب NAME. No other clauses are accepted.
    """
    if not isinstance(text, str) or any(c in text for c in "?؟"):
        return None
    s = normalize(text)
    names = "|".join(NAMES)
    m = re.fullmatch(rf"وصل ({names})[.،] (هو|هي) يحب ({names})", s)
    if not m:
        return None
    subject, pronoun, obj = m.groups()
    # This limited grammar uses masculine agreement only.
    if pronoun != "هو" or subject == "سارة" or subject == obj:
        return None
    return f"{subject} يحب {obj}"
