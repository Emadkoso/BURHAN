"""Conservative, local document audit baseline (not semantic truth verification).

Input pages retain source order; offsets are Unicode code-point offsets within
each page. Candidate extraction is heuristic and is not exhaustive.
"""
from dataclasses import dataclass, asdict
import re
from typing import Sequence

_SENTENCE = re.compile(r"[^.!?؟。\n]+(?:[.!?؟。]+|$)")
_CITATION = re.compile(r"\[[0-9]+(?:\s*[,–-]\s*[0-9]+)*\]|\([A-Z][A-Za-z-]+(?: et al\.)?,?\s+\d{4}\)")
_NEG = re.compile(r"\b(?:not|never|no)\b|\b(?:لا|ليس|ليست|لم|لن)\b", re.I)
_WORD = re.compile(r"[\w]+", re.UNICODE)
_STOP = set("the a an is are was were be been do does did not never no of to in on and or it this that can could will may must لا ليس ليست لم لن هو هي في من على و".split())
_MODAL = re.compile(r"\b(?:may|might|could|perhaps|hypothes\w*|suggest\w*)\b|\b(?:ربما|قد|فرضية|نعتقد)\b", re.I)

@dataclass(frozen=True)
class Claim:
    id: str
    page: int
    start: int
    end: int
    text: str
    kind: str
    citations: tuple

def _signature(text):
    text = _CITATION.sub(" ", text.lower())
    negative = bool(_NEG.search(text))
    words = frozenset(w for w in _WORD.findall(text) if w not in _STOP)
    return words, negative

def audit_pages(pages: Sequence[str], *, max_claims=2000):
    """Return candidate claims and potential exact-token polarity conflicts.

    Citations are markers only, not verified evidence. No external lookup.
    A limit raises instead of silently truncating the document.
    """
    if isinstance(pages, (str, bytes)) or not isinstance(pages, (list, tuple)):
        raise TypeError("pages must be a list or tuple of strings")
    if type(max_claims) is not int or max_claims < 1:
        raise ValueError("max_claims must be positive")
    claims = []
    page_status = []
    skipped_short = 0
    skipped_questions = 0
    for page, text in enumerate(pages, 1):
        if not isinstance(text, str):
            raise TypeError("each page must be text")
        page_status.append({"page": page, "characters": len(text),
                            "status": "text_processed" if text.strip() else "no_text"})
        for m in _SENTENCE.finditer(text):
            raw = m.group()
            left = len(raw) - len(raw.lstrip())
            right = len(raw.rstrip())
            sentence = raw[left:right]
            if sentence.endswith(("?", "؟")):
                skipped_questions += 1
                continue
            if len(_WORD.findall(sentence)) < 4:
                skipped_short += 1
                continue
            if len(claims) >= max_claims:
                raise ValueError("claim limit exceeded; split the document")
            claims.append(Claim("C%d" % (len(claims)+1), page,
                m.start()+left, m.start()+right, sentence,
                "tentative" if _MODAL.search(sentence) else "candidate",
                tuple(_CITATION.findall(sentence))))
    # Exact token sets only: intentionally narrow; never assert contradiction.
    groups = {}
    for claim in claims:
        words, negative = _signature(claim.text)
        if len(words) >= 3:
            groups.setdefault(words, {False: [], True: []})[negative].append(claim.id)
    conflicts = []
    for group in groups.values():
        for positive in group[False]:
            for negative in group[True]:
                if len(conflicts) >= max_claims:
                    raise ValueError("conflict limit exceeded; split the document")
                conflicts.append({"claims": [positive, negative],
                    "status": "potential_conflict", "reason": "same_content_tokens_opposite_negation",
                    "requires_review": True})
    return {"version": "document-audit-baseline-1", "pages": page_status,
            "claims": [asdict(c) for c in claims], "conflicts": conflicts,
            "coverage": {"candidate_count": len(claims),
                         "skipped_short_segments": skipped_short,
                         "skipped_question_segments": skipped_questions,
                         "exhaustive": False},
            "evidence_status": "not_verified",
            "limitations": ["heuristic sentence candidates, not exhaustive",
                            "citation markers are not verified evidence",
                            "negation matching is lexical, not semantic",
                            "no external source verification or truth verdict"]}
