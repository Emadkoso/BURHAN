"""Conservative reference resolution over explicitly annotated mentions.

No automatic gender inference from names, no recency tie-break, no LLM.
Callers must supply a complete candidate set for the declared scope.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class Mention:
    id: str
    scope: str
    position: int
    gender: str = "unknown"
    number: str = "unknown"

    def __post_init__(self):
        if not self.id or not self.scope or self.position < 0:
            raise ValueError("invalid mention")
        if self.gender not in ("m", "f", "unknown"):
            raise ValueError("invalid gender")
        if self.number not in ("sg", "du", "pl", "unknown"):
            raise ValueError("invalid number")

@dataclass(frozen=True)
class Resolution:
    status: str
    candidates: tuple
    excluded: tuple

def resolve(mentions, scope, position, gender="unknown", number="unknown",
            complete=False):
    """Only earlier same-scope mentions; unknown features never exclude.
    complete=True is an explicit caller assertion, not inferred from text.
    """
    if not scope or position < 0 or gender not in ("m", "f", "unknown") or number not in ("sg", "du", "pl", "unknown"):
        raise ValueError("invalid query")
    seen = set()
    candidates, excluded = [], []
    for m in mentions:
        if m.id in seen:
            raise ValueError("duplicate mention id")
        seen.add(m.id)
        if m.scope != scope or m.position >= position:
            continue
        mismatch = ((gender != "unknown" and m.gender != "unknown" and gender != m.gender)
                    or (number != "unknown" and m.number != "unknown" and number != m.number))
        (excluded if mismatch else candidates).append(m.id)
    if not candidates:
        status = "NO_MATCH" if complete else "UNKNOWN"
    elif len(candidates) == 1 and complete:
        status = "RESOLVED"
    elif len(candidates) > 1:
        status = "AMBIGUOUS"
    else:
        status = "POSSIBLE"
    return Resolution(status, tuple(candidates), tuple(excluded))
