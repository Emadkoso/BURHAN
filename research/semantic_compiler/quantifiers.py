"""Bounded categorical quantification. No existential import for universals."""
from dataclasses import dataclass
import re
from .semantic import normalize

# Possible extensions of the subject relative to the predicate:
# 0 empty, 1 positive only, 2 negative only, 3 mixed.
WORLDS = frozenset(range(4))
ALLOWED = {
    "all": frozenset((0, 1)),
    "some": frozenset((1, 3)),
    "none": frozenset((0, 2)),
    "some_not": frozenset((2, 3)),
}

@dataclass(frozen=True)
class Quantified:
    subject: str
    predicate: str
    quantifier: str
    scope: str = "default"
    evidence: str = ""

    def __post_init__(self):
        if self.quantifier not in ALLOWED:
            raise ValueError("unsupported quantifier")
        if not self.subject or not self.predicate or not self.scope:
            raise ValueError("empty key")

# Deliberately small controlled language; no implicit morphology or coreference.
SUBJECTS = ("الطلاب", "الموظفون", "الطيور")
PREDICATES = ("حاضر", "ناجح", "قادر على الطيران")

def parse_quantified(sentence, scope="default", evidence=""):
    if any(c in sentence for c in "?؟"):
        return None
    s = normalize(sentence)
    # Use explicit controlled forms, not a general Arabic grammar.
    forms = (
        ("كل", "all"), ("جميع", "all"), ("بعض", "some"),
        ("لا أحد من", "none"), ("ليس كل", None),
    )
    for prefix, quant in forms:
        if quant is None:
            continue
        for subject in SUBJECTS:
            for predicate in PREDICATES:
                if s == f"{prefix} {subject} {predicate}":
                    return Quantified(subject, predicate, quant, scope, evidence)
    for subject in SUBJECTS:
        for predicate in PREDICATES:
            if s == f"ليس كل {subject} {predicate}":
                return Quantified(subject, predicate, "some_not", scope, evidence)
    return None

def evaluate(facts, query):
    """Return ENTAILED, REFUTED, UNKNOWN or INCONSISTENT for the same key.
    Evidence from other scopes or predicates is never imported.
    """
    key = (query.subject, query.predicate, query.scope)
    worlds = WORLDS
    for fact in facts:
        if (fact.subject, fact.predicate, fact.scope) == key:
            worlds = worlds & ALLOWED[fact.quantifier]
    if not worlds:
        return "INCONSISTENT"
    target = ALLOWED[query.quantifier]
    if worlds <= target:
        return "ENTAILED"
    if not worlds & target:
        return "REFUTED"
    return "UNKNOWN"
