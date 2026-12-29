"""Small fixed challenge set for bounded discourse. Not a blind benchmark.

Run: python -m research.semantic_compiler.discourse_challenge
"""
from .bounded_discourse import resolve_discourse

# Expected (subject, object, negated), or None for abstention.
CASES = (
    ("وصل أحمد. هو يحب خالد", ("أحمد", "خالد", False)),
    ("وصل خالد. هو لا يحب محمد", ("خالد", "محمد", True)),
    ("وصل أحمد وسارة. هي تحب خالد", ("سارة", "خالد", False)),
    ("وصل سارة وأحمد. هو يحب علي", ("أحمد", "علي", False)),
    ("وصل أحمد وخالد. هو يحب محمد", None),
    ("وصل أحمد. هو يحب أحمد", None),
    ("وصل سارة. هو يحب خالد", None),
    ("قال علي إن وصل أحمد. هو يحب خالد", None),
    ("وصل أحمد. هو يحب خالد؟", None),
    ("وصل أحمد إلى خالد. هو يحب علي", None),
    ("وصل أحمد. هي يحب خالد", None),
    ("هو يحب خالد", None),
)

def run():
    passed = 0
    failures = []
    for text, expected in CASES:
        r = resolve_discourse(text)
        actual = None if r is None else (r.subject, r.object, r.negated)
        if actual == expected:
            passed += 1
        else:
            failures.append((text, expected, actual))
    return passed, len(CASES), failures

if __name__ == "__main__":
    passed, total, failures = run()
    print(f"{passed}/{total} fixed cases; not blind evaluation")
    for failure in failures:
        print(failure)
    raise SystemExit(bool(failures))
