"""Audit a locally supplied corpus; counts are coverage, not accuracy."""
import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from .corpus_import import read_segments, group_words

def audit(path, source):
    raw = Path(path).read_bytes()
    digest = sha256(raw).hexdigest()
    rows = list(read_segments(raw.decode("utf-8-sig").splitlines(), source=source))
    words = group_words(rows)
    verses = {(r.sura, r.verse) for r in rows}
    return {"source": source, "sha256": digest, "segments": len(rows),
            "words": len(words), "verses": len(verses),
            "surahs": len({r.sura for r in rows}),
            "tags": dict(sorted(Counter(r.tag for r in rows).items())),
            "scope": "observed coverage only; not linguistic accuracy"}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("path")
    p.add_argument("--source", required=True)
    args = p.parse_args()
    print(json.dumps(audit(args.path, args.source), ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
