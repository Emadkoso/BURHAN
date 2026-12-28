"""Structural checks only; no claim of linguistic correctness or authenticity."""
import argparse
import json
from collections import defaultdict
from pathlib import Path
from .corpus_import import read_segments


def gaps(values):
    """Missing positive indices up to the largest observed index."""
    values = set(values)
    return [i for i in range(1, max(values, default=0) + 1) if i not in values]


def check(segments):
    suras = defaultdict(set)
    verses = defaultdict(set)
    words = defaultdict(set)
    parts = defaultdict(set)
    count = 0
    for s in segments:
        count += 1
        suras[0].add(s.sura)
        verses[s.sura].add(s.verse)
        words[(s.sura, s.verse)].add(s.word)
        parts[(s.sura, s.verse, s.word)].add(s.segment)
    issues = []
    for level, groups in (("sura", suras), ("verse", verses),
                          ("word", words), ("segment", parts)):
        for parent, indices in sorted(groups.items()):
            missing = gaps(indices)
            if missing:
                issues.append({"level": level, "parent": parent, "missing": missing})
    if not count:
        issues.append({"level": "corpus", "error": "empty"})
    return {"segments": count, "surahs_observed": len(verses),
            "verses_observed": len(words), "words_observed": len(parts),
            "internal_gaps": issues,
            "scope": "Internal continuity only; cannot detect missing final verses, words, or surahs."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("path")
    parser.add_argument("--source", required=True)
    args = parser.parse_args()
    with Path(args.path).open(encoding="utf-8-sig") as f:
        report = check(read_segments(f, source=args.source))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(bool(report["internal_gaps"]))


if __name__ == "__main__":
    raise SystemExit(main())
