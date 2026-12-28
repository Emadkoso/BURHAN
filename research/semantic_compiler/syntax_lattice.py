"""Bounded experimental syntax over explicit token analyses; no general parser."""
from dataclasses import dataclass
from .morph_candidates import Analysis

@dataclass(frozen=True)
class Reading:
    verb: Analysis
    subject: Analysis
    obj: Analysis

def vso_readings(verb, subject, obj):
    """Enumerate VSO readings for singular present active verbs.
    Input subject/object are candidate analyses; no guess from word order alone
    outside this explicitly declared grammar. Gender agreement is required.
    """
    out = []
    for v in verb:
        vf = dict(v.features)
        if v.pos != "verb" or vf.get("tense") != "present" or vf.get("person") != "3":
            continue
        for s in subject:
            sf = dict(s.features)
            if s.pos not in ("noun", "proper") or sf.get("number") != "singular":
                continue
            if not vf.get("gender") or vf.get("gender") != sf.get("gender"):
                continue
            for o in obj:
                if o.pos in ("noun", "proper"):
                    out.append(Reading(v, s, o))
    return tuple(out)
