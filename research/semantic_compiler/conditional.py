"""Closed-template conditional extraction; not general Arabic semantics."""
from dataclasses import dataclass
from .semantic import normalize, parse, Claim

@dataclass(frozen=True)
class Conditional:
    antecedent: Claim
    consequent: Claim
    surface: str

def extract(text):
    """Accept only إذا <age comparison>، فإن <age comparison>.
    No implication is asserted as fact; unsupported scopes abstain.
    """
    import re
    if any(c in text for c in "?؟!؛."):
        return None
    s = normalize(text)
    m = re.fullmatch(r"إذا (.+?)،\s*فإن (.+)", s)
    if not m:
        return None
    a, b = map(parse, m.groups())
    if not a or not b:
        return None
    if any(c.attribution or c.modality != "asserted" for c in (a,b)):
        return None
    return Conditional(a, b, text)
