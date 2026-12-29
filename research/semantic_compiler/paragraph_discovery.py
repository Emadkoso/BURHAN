"""Bounded sentence segmentation for automatic discovery.

Only explicit sentence punctuation is supported. This is not a general Arabic
parser. Reject paragraphs with quotation/reporting cues rather than splitting
reported speech into apparently independent assertions.
"""
import re
from .automatic_discovery import discover

# Conservative guard: do not treat quoted or reported clauses as assertions.
_REPORT = re.compile(r'[«»“”"\'؛:]|\b(?:قال|قالت|يقول|تقول|ذكر|ذكرت|زعم|يزعم|ادعى|ادّعى|بحسب|وفق)\b')
_END = re.compile(r'[.!؟?]')


def discover_paragraphs(text, scope):
    if not isinstance(text, str) or not isinstance(scope, str) or not scope:
        raise ValueError("text and nonempty scope required")
    # Paragraphs are separated by blank lines. Preserve original character offsets.
    segments = []
    for para in re.finditer(r'[^\n]+(?:\n(?!\s*\n)[^\n]+)*', text):
        raw = para.group()
        if _REPORT.search(raw):
            segments.append((para.start(), para.end(), True))
            continue
        start = 0
        for match in _END.finditer(raw):
            end = match.end()
            if raw[start:end].strip():
                segments.append((para.start()+start, para.start()+end, False))
            start = end
        if raw[start:].strip():
            segments.append((para.start()+start, para.end(), False))
    # Feed only safe segments to the existing bounded engine. Keep an explicit
    # mapping from its line identifiers to original source spans.
    safe = []
    mapping = {}
    rows = []
    for start, end, blocked in segments:
        surface = text[start:end]
        if blocked:
            rows.append(dict(start=start, end=end, text=surface,
                             role="unclassified", status="UNSUPPORTED"))
        else:
            # Newlines inside a sentence are whitespace, not separate claims.
            normalized = " ".join(surface.split())
            if normalized.endswith((".", "!")):
                normalized = normalized[:-1].rstrip()
            safe.append(normalized)
            mapping[len(safe)] = (start, end)
    for row in discover("\n".join(safe), scope):
        if row["role"] == "empty":
            continue
        start, end = mapping[row["line"]]
        row.update(start=start, end=end, text=text[start:end])
        if "evidence" in row:
            row["evidence"] = ["span:%d:%d" % mapping[int(e.split(":")[1])] for e in row["evidence"]]
        rows.append(row)
    rows.sort(key=lambda row: row["start"])
    return rows
