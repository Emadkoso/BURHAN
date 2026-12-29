"""Bounded deterministic Arabic age comparison prototype. Not a general parser."""
import re
from dataclasses import dataclass

@dataclass(frozen=True)
class Claim:
    relation: str
    left: str
    right: str
    negated: bool = False
    attribution: str = ""
    modality: str = "asserted"

def normalize(s):
    s = re.sub(r"[\u064b-\u065f\u0670ـ]", "", s)
    return " ".join(s.strip().strip(".؟!؛").split())

def parse(s):
    if any(c in s for c in "?؟"):
        return None
    s = normalize(s)
    attribution = ""
    m = re.fullmatch(r"قال (\S+) إن (.+)", s)
    if m:
        attribution, s = m.groups()
    modality = "asserted"
    if s.startswith("ربما "):
        modality, s = "possible", s[5:]
    name = r"(?:أحمد|خالد|محمد|علي|سارة|عمر)"
    m = re.fullmatch(rf"({name}) (ليس )?(أكبر|أصغر) (?:عمرا )?من ({name})", s)
    if m:
        a, neg, op, b = m.groups()
        if op == "أصغر":
            a, b = b, a
        if a == b:
            return None  # Self-comparison is outside this prototype.
        return Claim("age_gt", a, b, bool(neg), attribution, modality)
    m = re.fullmatch(rf"عمر ({name}) (?:يتجاوز|أكبر من) عمر ({name})", s)
    if m:
        if m.group(1) == m.group(2):
            return None
        return Claim("age_gt", *m.groups(), False, attribution, modality)
    return None

def compare(a, b):
    if a is None or b is None:
        return "UNKNOWN"
    if a.attribution or b.attribution or a.modality != "asserted" or b.modality != "asserted":
        return "UNKNOWN"
    if a.relation != b.relation:
        return "UNKNOWN"
    if (a.left, a.right) == (b.left, b.right):
        return "CONTRADICTION" if a.negated != b.negated else "EQUIVALENT"
    if (a.left, a.right) == (b.right, b.left):
        if not a.negated and not b.negated:
            return "CONTRADICTION"
    return "UNKNOWN"
