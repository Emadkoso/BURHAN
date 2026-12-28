"""Conservative line-oriented document intake; no general Arabic understanding."""
from .semantic import parse
from .scope import Scope
from .document_audit import audit_document

def audit_text(text, scope):
    """One claim per line. Explicit question mark denotes a query.
    Only bare, supported, asserted positive age comparisons become premises.
    All other lines remain unassigned; no claim of document completeness.
    Caller must supply a single shared age context.
    """
    if not isinstance(text, str) or not isinstance(scope, Scope):
        raise TypeError("text and explicit Scope required")
    roles = {}
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s:
            continue
        if s.endswith(("؟", "?")):
            # Only accept a bare comparison as a question; do not guess syntax.
            roles[n] = "query"
        else:
            c = parse(s)
            if c is not None and not c.negated and not c.attribution and c.modality == "asserted":
                roles[n] = "premise"
    # Strip question punctuation for parsing without changing source offsets.
    # Audit uses original lines, so evaluate query via a separate normalized copy.
    from .scope import ScopedGraphs
    from .document_audit import Entry
    stores = ScopedGraphs()
    rows = []
    offset = 0
    for n, line in enumerate(text.splitlines(keepends=True), 1):
        s = line.rstrip("\r\n")
        role = roles.get(n, "unassigned")
        status = "UNASSIGNED"
        if role == "premise":
            status = "ACCEPTED_PREMISE" if stores.add(scope, s.strip(), "line:" + str(n)) else "UNSUPPORTED_PREMISE"
        rows.append(Entry(n, offset, offset + len(s), s, role, status))
        offset += len(line)
    result = []
    for row in rows:
        if row.role != "query":
            result.append(row)
            continue
        q = row.text.strip().rstrip("؟?").strip()
        if q.startswith("هل "):
            q = q[3:].strip()
        answer = stores.query(scope, q)
        result.append(Entry(row.line, row.start, row.end, row.text, row.role,
                            answer["status"], tuple(answer.get("evidence", ()))))
    return tuple(result)
