"""Finite categorical set reasoning, scoped and without existential import."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Relation:
    kind: str  # all: subset; none: disjoint; some: nonempty intersection
    left: str
    right: str
    scope: str = "default"
    evidence: str = ""

    def __post_init__(self):
        if self.kind not in ("all", "none", "some"):
            raise ValueError("unsupported relation")
        if not self.left or not self.right or not self.scope:
            raise ValueError("empty key")

def evaluate(facts, query):
    """Return status and supporting evidence IDs (not necessarily minimal)."""
    facts = [f for f in facts if f.scope == query.scope]
    names = {query.left, query.right}
    for f in facts:
        names.update((f.left, f.right))
    reach = {n: {n} for n in names}
    for f in facts:
        if f.kind == "all":
            reach[f.left].add(f.right)
    for k in names:
        for i in names:
            if k in reach[i]:
                reach[i].update(reach[k])
    disjoint = [(f.left, f.right) for f in facts if f.kind == "none"]
    def apart(a, b):
        return any((x in reach[a] and y in reach[b]) or
                   (y in reach[a] and x in reach[b]) for x, y in disjoint)
    # A class disjoint from itself must be empty, even without a witness.
    empty = {n for n in names if apart(n, n)}
    def is_empty(n):
        return any(e in reach[n] for e in empty)
    def subset(a, b):
        return b in reach[a] or is_empty(a)
    def disj(a, b):
        return is_empty(a) or is_empty(b) or apart(a, b)
    witnesses = []
    for f in facts:
        if f.kind == "some":
            memberships = reach[f.left] | reach[f.right]
            if any(disj(a, b) for a in memberships for b in memberships):
                return "INCONSISTENT", tuple(f.evidence for f in facts if f.evidence)
            witnesses.append(memberships)
    if query.kind == "all":
        proved = subset(query.left, query.right)
        refuted = any(query.left in w and disj_with_members(query.right, w, disj)
                      for w in witnesses)
    elif query.kind == "none":
        proved = disj(query.left, query.right)
        refuted = any(query.left in w and query.right in w for w in witnesses)
    else:
        proved = any(query.left in w and query.right in w for w in witnesses)
        refuted = disj(query.left, query.right)
    status = "ENTAILED" if proved else "REFUTED" if refuted else "UNKNOWN"
    return status, tuple(f.evidence for f in facts if f.evidence) if status != "UNKNOWN" else ()

def disj_with_members(target, memberships, disj):
    return any(disj(target, member) for member in memberships)
