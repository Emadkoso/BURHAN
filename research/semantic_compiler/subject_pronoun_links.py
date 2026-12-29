"""Link implicit-subject and attached-pronoun candidates conservatively.
No binding rule is assumed: possession need not refer to the subject.
"""
from dataclasses import dataclass
from .implicit_subject import analyze_subjects
from .attached_pronouns import analyze_attached

@dataclass(frozen=True)
class Link:
    verb_position: int
    pronoun_position: int
    subject_candidates: tuple
    pronoun_candidates: tuple
    shared_candidates: tuple
    status: str = "UNRESOLVED"

def analyze_links(text, scope="document"):
    """Report possible overlap, not identity. Pair only within a sentence.
    Sentence boundaries are punctuation heuristics, not a full syntax parse.
    """
    subjects = analyze_subjects(text, scope)
    pronouns = analyze_attached(text, scope)
    out = []
    for p in pronouns:
        if p.host not in ("منزل", "كتاب"):
            continue
        prior = [s for s in subjects if s.position < p.position
                 and not any(c in text[s.position:p.position] for c in ".؟?!؛\n")]
        if not prior:
            continue
        s = prior[-1]
        shared = tuple(x for x in s.candidates if x in p.result.candidates)
        out.append(Link(s.position, p.position, s.candidates,
                        p.result.candidates, shared))
    return tuple(out)
