"""Small linguistic research fixtures, not tafsir or a Quran-wide parser.
References identify verses; interpretations are hypotheses, not gold labels.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class Candidate:
    entity: str
    gender: str
    number: str
    person: int
    source: str

def candidates(gender, number, person, mentions):
    """Filter only; agreement does not prove coreference."""
    return tuple(m for m in mentions if
                 m.gender == gender and m.number == number and m.person == person)

def resolve(gender, number, person, mentions, *, explicit_links=()):
    """Only resolve an explicitly supplied link, never by agreement alone."""
    possible = candidates(gender, number, person, mentions)
    ids = {m.entity for m in possible}
    linked = set(explicit_links) & ids
    return next(iter(linked)) if len(linked) == 1 else None

# Research examples: references only; do not treat as automatic interpretations.
PHENOMENA = (
    ("12:4", "reported_speech", "يوسف وأبوه: تحديد المتكلم والمخاطب"),
    ("12:5", "pronoun_reference", "تتبع المتكلم والمخاطب عبر الآيتين"),
    ("20:17", "interrogative", "تمييز السؤال من الخبر"),
    ("2:30", "reported_speech", "تمييز القول المنقول من تقرير الراوي"),
    ("49:6", "conditional", "تمييز الشرط من تحقق مقدمته"),
)
