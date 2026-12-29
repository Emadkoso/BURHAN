"""Line-oriented experimental discourse audit. Roles are supplied by caller."""
from .discourse_bridge import add_discourse
from .typed_relations import RelationStore

def audit_discourse(text, scope, roles):
    """Return per-line evidence results; no implicit cross-document context.

    Only explicitly designated premise and query lines are processed.
    Evidence IDs are line numbers within this document. All premises are
    visible to all queries, including later lines. Unsupported lines abstain.
    """
    if not isinstance(text, str) or not isinstance(scope, str) or not scope:
        raise ValueError("text and nonempty scope required")
    lines = text.splitlines()
    if not isinstance(roles, dict) or any(
        type(k) is not int or not 1 <= k <= len(lines)
        or v not in ("premise", "query") for k, v in roles.items()
    ):
        raise ValueError("invalid roles")
    store = RelationStore()
    results = {}
    for n, line in enumerate(lines, 1):
        if roles.get(n) == "premise":
            ok = add_discourse(store, scope, line, "line:" + str(n))
            results[n] = {"status": "ACCEPTED_PREMISE" if ok else "UNSUPPORTED_PREMISE"}
    for n, line in enumerate(lines, 1):
        if roles.get(n) == "query":
            results[n] = store.query(scope, line)
    return tuple({"line": n, "role": roles.get(n, "unassigned"),
                  **results.get(n, {"status": "UNASSIGNED"})}
                 for n in range(1, len(lines) + 1))
