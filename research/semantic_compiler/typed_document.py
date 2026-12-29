"""Typed-order document audit. Experimental, explicit line roles and scope."""
from .scope import Scope
from .document_audit import Entry
from .typed_order import TypedOrderStore


def audit_typed_document(text, scope, roles):
    """Audit only designated lines; offsets are Python character offsets.

    A scope is caller supplied. Premises are not independently verified.
    All queries see all designated premises, regardless of line order.
    """
    if not isinstance(text, str) or not isinstance(scope, Scope):
        raise TypeError("text and explicit Scope required")
    lines = text.splitlines(keepends=True)
    if not isinstance(roles, dict) or any(
        type(k) is not int or not 1 <= k <= len(lines)
        or v not in ("premise", "query") for k, v in roles.items()
    ):
        raise ValueError("invalid line roles")
    store = TypedOrderStore()
    # Length-prefix encoding prevents collisions between context and domain.
    key = str(len(scope.context)) + ":" + scope.context + scope.domain
    entries = []
    offset = 0
    for n, line in enumerate(lines, 1):
        surface = line.rstrip("\r\n")
        role = roles.get(n, "unassigned")
        status = "UNASSIGNED"
        if role == "premise":
            status = "ACCEPTED_PREMISE" if store.add(key, surface, "line:" + str(n)) else "UNSUPPORTED_PREMISE"
        elif role == "query":
            status = "PENDING"
        entries.append(Entry(n, offset, offset + len(surface), surface, role, status))
        offset += len(line)
    result = []
    for e in entries:
        if e.role == "query":
            r = store.query(key, e.text)
            e = Entry(e.line, e.start, e.end, e.text, e.role, r["status"], tuple(r.get("evidence", ())))
        result.append(e)
    return tuple(result)
