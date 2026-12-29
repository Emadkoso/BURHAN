"""Bounded explicit Arabic relations. Experimental, not a general parser.

Facts are scoped and evidence-backed. Causal claims are recorded as claims,
not inferred from sequence or correlation. No transitive causal inference.
"""
from dataclasses import dataclass
import re
from .semantic import normalize

@dataclass(frozen=True)
class Relation:
    kind: str
    subject: str
    object: str
    negated: bool = False

# Explicit names only: avoid treating pronouns or arbitrary words as entities.
NAMES = r"(?:أحمد|خالد|محمد|علي|سارة|عمر)"
EVENTS = r"(?:المطر|الفيضان|الجفاف|الرياح|الحرارة|الاحتراق)"

def parse_relation(text):
    if not isinstance(text, str) or any(c in text for c in "?؟"):
        return None
    s = normalize(text)
    m = re.fullmatch(rf"({NAMES}) (لا )?يحب ({NAMES})", s)
    if m:
        a, neg, b = m.groups()
        if a == "سارة":
            return None  # require feminine agreement
        return Relation("likes", a, b, bool(neg))
    m = re.fullmatch(rf"(سارة) (لا )?تحب ({NAMES})", s)
    if m:
        a, neg, b = m.groups()
        return Relation("likes", a, b, bool(neg))
    m = re.fullmatch(rf"({EVENTS}) (لا )?يسبب ({EVENTS})", s)
    if m:
        a, neg, b = m.groups()
        return Relation("causes", a, b, bool(neg))
    return None

class RelationStore:
    def __init__(self):
        self.facts = {}

    def add(self, scope, text, evidence_id):
        if not scope or not evidence_id:
            raise ValueError("scope and evidence_id required")
        r = parse_relation(text)
        if r is None:
            return False
        key = (scope, r.kind, r.subject, r.object)
        self.facts.setdefault(key, {False: [], True: []})[r.negated].append(evidence_id)
        return True

    def query(self, scope, text):
        if not scope:
            raise ValueError("scope required")
        r = parse_relation(text)
        if r is None:
            return {"status": "UNKNOWN"}
        f = self.facts.get((scope, r.kind, r.subject, r.object))
        if not f:
            return {"status": "UNKNOWN"}
        if f[False] and f[True]:
            return {"status": "INCONSISTENT", "evidence": f[False] + f[True]}
        if f[r.negated]:
            return {"status": "SUPPORTED", "evidence": f[r.negated][:]}
        return {"status": "REFUTED", "evidence": f[not r.negated][:]}
