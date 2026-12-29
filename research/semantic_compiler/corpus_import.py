"""Read local Quranic Arabic Corpus 0.4 morphology TSV without altering source.
Caller must obtain licensed data separately and retain original notices.
"""
from dataclasses import dataclass
import re

@dataclass(frozen=True)
class Segment:
    sura: int
    verse: int
    word: int
    segment: int
    form: str
    tag: str
    features: tuple
    source: str

def read_segments(lines, *, source):
    if not source:
        raise ValueError("source identifier required")
    seen = set()
    for line in lines:
        line = line.rstrip("\r\n")
        if not line or line.startswith("#") or line.startswith("LOCATION"):
            continue
        fields = line.split("\t")
        if len(fields) != 4:
            raise ValueError("expected four tab-separated columns")
        loc, form, tag, features = fields
        m = re.fullmatch(r"\((\d+):(\d+):(\d+):(\d+)\)", loc)
        if not m:
            raise ValueError("invalid location: " + loc)
        key = tuple(map(int, m.groups()))
        if min(key) < 1 or key in seen:
            raise ValueError("invalid or duplicate location: " + loc)
        seen.add(key)
        yield Segment(*key, form, tag, tuple(features.split("|")), source)

def group_words(segments):
    words = {}
    for s in segments:
        words.setdefault((s.sura, s.verse, s.word), []).append(s)
    return {key: tuple(sorted(parts, key=lambda s: s.segment))
            for key, parts in words.items()}
