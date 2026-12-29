"""Controlled implicit-subject candidates, not a general syntactic parser."""
import re
from dataclasses import dataclass
from .reference_text import analyze
from .reference_resolution import resolve

# Explicit third-person past-tense forms only; overt subject may follow.
VERBS = {"ذهب": ("m","sg"), "عاد": ("m","sg"), "وصل": ("m","sg"),
         "ذهبت": ("f","sg"), "عادت": ("f","sg"), "وصلت": ("f","sg")}

@dataclass(frozen=True)
class SubjectCandidate:
    verb: str
    position: int
    status: str
    candidates: tuple

def analyze_subjects(text, scope="document"):
    """Identify possible implicit subjects in a small controlled vocabulary.
    A following word may be an overt subject; do not resolve automatically.
    No candidate set is certified complete. Unrecognized forms are skipped.
    """
    mentions, _ = analyze(text, scope)
    tokens = list(re.finditer(r"[\u0621-\u064a]+", text))
    out = []
    for i, m in enumerate(tokens):
        features = VERBS.get(m.group())
        if features is None:
            continue
        following = tokens[i+1].group() if i+1 < len(tokens) else ""
        # Even a known following name can be an overt subject; leave role open.
        if following:
            gap = text[m.end():tokens[i+1].start()]
            if gap.strip() == "" and following in ("أحمد","خالد","محمد","علي","عمر","سارة"):
                out.append(SubjectCandidate(m.group(), m.start(), "POSSIBLE_OVERT", ()))
                continue
        r = resolve(mentions, scope, m.start(), *features, complete=False)
        out.append(SubjectCandidate(m.group(), m.start(), r.status, r.candidates))
    return tuple(out)
