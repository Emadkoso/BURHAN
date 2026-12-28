"""Experimental closed-lexicon Arabic clause analyzer. Not a general Arabic parser.

Only explicit, unvowelled present-tense transitive clauses in VSO order are
accepted. A following subject pronoun can resolve to the unique preceding
subject only in a caller-declared same-subject discourse; otherwise abstain.
"""
from dataclasses import dataclass
import re
from .semantic import normalize

@dataclass(frozen=True)
class Lexeme:
    lemma: str
    gender: str
    number: str = "singular"

NOUNS = {
    "أحمد": Lexeme("أحمد", "m"), "خالد": Lexeme("خالد", "m"),
    "محمد": Lexeme("محمد", "m"), "علي": Lexeme("علي", "m"),
    "سارة": Lexeme("سارة", "f"), "مريم": Lexeme("مريم", "f"),
    "الكتاب": Lexeme("كتاب", "m"), "الرسالة": Lexeme("رسالة", "f"),
}
VERBS = {
    "يقرأ": ("قرأ", "read", "m"), "تقرأ": ("قرأ", "read", "f"),
    "يكتب": ("كتب", "write", "m"), "تكتب": ("كتب", "write", "f"),
    "يفتح": ("فتح", "open", "m"), "تفتح": ("فتح", "open", "f"),
}
PRONOUNS = {"هو": "m", "هي": "f"}

@dataclass(frozen=True)
class Clause:
    verb: str
    subject: str
    object: str
    subject_source: str
    evidence: tuple

def analyze(text, *, same_subject=False):
    """Return clauses or None; never silently discard an unparsed sentence."""
    if any(c in text for c in "?؟!"):  # Questions/exclamations are not assertions.
        return None
    parts = re.split(r"[.؛]", text.strip().rstrip(".؛"))
    out = []
    previous = None
    for part in parts:
        words = normalize(part).split()
        if len(words) != 3 or words[0] not in VERBS:
            return None
        verb, subject, obj = words
        lemma, meaning, gender = VERBS[verb]
        if obj not in NOUNS:
            return None
        if subject in NOUNS:
            if NOUNS[subject].gender != gender:
                return None
            resolved, source = subject, "explicit"
        elif subject in PRONOUNS:
            if not same_subject or previous is None:
                return None
            if PRONOUNS[subject] != gender or NOUNS[previous].gender != gender:
                return None
            # Both prior subject and object are possible antecedents.
            prior = out[-1]
            candidates = {x for x in (prior.subject, prior.object)
                          if NOUNS[x].gender == gender}
            if candidates != {previous}:
                return None
            resolved, source = previous, "prior_subject"
        else:
            return None
        out.append(Clause(lemma, resolved, obj, source, (part.strip(),)))
        previous = resolved
    return out if out else None
