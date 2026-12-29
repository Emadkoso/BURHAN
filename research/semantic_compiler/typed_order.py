"""Typed strict-order kernel for explicitly scoped, bounded Arabic claims.

Experimental: not a general Arabic parser. No inference across dimensions or
scopes. Evidence IDs refer to caller-supplied premises, not verified facts.
"""
from dataclasses import dataclass
import re
from .semantic import Claim, normalize
from .order_graph import OrderGraph


@dataclass(frozen=True)
class Dimension:
    key: str
    noun: str


DIMENSIONS = (
    Dimension("age", "عمر"),
    Dimension("height", "طول"),
    Dimension("weight", "وزن"),
)


def parse_order(text):
    """Parse only 'نص' of the form 'طول أ أكبر من طول ب'.

    Identifiers are single tokens. Unsupported syntax stays unknown.
    """
    if not isinstance(text, str) or any(c in text for c in "?؟"):
        return None
    s = normalize(text)
    attribution = ""
    m = re.fullmatch(r"قال (\S+) إن (.+)", s)
    if m:
        attribution, s = m.groups()
    modality = "asserted"
    if s.startswith("ربما "):
        modality, s = "possible", s[5:]
    for d in DIMENSIONS:
        m = re.fullmatch(
            rf"{d.noun} (\S+) (ليس )?(أكبر|أصغر) من {d.noun} (\S+)", s)
        if not m:
            continue
        left, neg, op, right = m.groups()
        if left == right:
            return None
        if op == "أصغر":
            left, right = right, left
        return Claim(d.key, left, right, bool(neg), attribution, modality)
    return None


class TypedOrderStore:
    """Separate graphs per dimension and caller-provided context."""
    def __init__(self):
        self.graphs = {}

    def add(self, scope, text, evidence_id):
        if not isinstance(scope, str) or not scope or not evidence_id:
            raise ValueError("scope and evidence_id required")
        c = parse_order(text)
        if c is None or c.attribution or c.modality != "asserted":
            return False
        g = self.graphs.setdefault((scope, c.relation), OrderGraph(scope))
        # Reuse the existing graph's inference rules, not its age-only parser.
        if c.negated:
            g.negative.setdefault((c.left, c.right), []).append(evidence_id)
        else:
            g.edges.setdefault(c.left, []).append((c.right, evidence_id))
        return True

    def query(self, scope, text):
        if not isinstance(scope, str) or not scope:
            raise ValueError("scope required")
        c = parse_order(text)
        if c is None or c.attribution or c.modality != "asserted":
            return {"status": "UNKNOWN"}
        g = self.graphs.get((scope, c.relation))
        if g is None:
            return {"status": "UNKNOWN"}
        return g.query_claim(c)
