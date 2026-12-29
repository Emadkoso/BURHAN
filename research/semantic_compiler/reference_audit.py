"""Unified deterministic reference audit. Findings are candidates, not facts."""
from dataclasses import dataclass
from .reference_text import analyze
from .attached_pronouns import analyze_attached
from .implicit_subject import analyze_subjects
from .subject_pronoun_links import analyze_links
from .reference_resolution import Resolution

@dataclass(frozen=True)
class Audit:
    mentions: tuple
    standalone: tuple
    attached: tuple
    subjects: tuple
    links: tuple
    warnings: tuple

def audit(text, scope="document"):
    """Run the controlled lexical passes without promoting candidates to facts.

    Offsets are Python character offsets into the original input. Coverage is
    deliberately incomplete; this is not a general Arabic grammar or entailment
    checker. All passes use the same scope and original text.
    """
    if not isinstance(text, str):
        raise TypeError("text must be str")
    mentions, standalone = analyze(text, scope)
    attached = analyze_attached(text, scope)
    subjects = analyze_subjects(text, scope)
    links = analyze_links(text, scope)
    return Audit(mentions, standalone, attached, subjects, links, (
        "CONTROLLED_LEXICON_ONLY",
        "CANDIDATES_NOT_ASSERTIONS",
        "NO_GENERAL_SYNTAX_OR_COREFERENCE_PROOF",
        "UNRECOGNIZED_TEXT_NOT_CERTIFIED",
    ))
