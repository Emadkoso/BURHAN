"""Line-based age-order document audit. Bounded grammar, not general understanding."""
from dataclasses import dataclass
from .semantic import parse
from .scope import Scope, ScopedGraphs

@dataclass(frozen=True)
class Entry:
    line: int
    start: int
    end: int
    text: str
    role: str
    status: str
    evidence: tuple = ()

def audit_document(text, scope, roles):
    """Roles map 1-based line numbers to 'premise' or 'query'.
    Only explicitly designated premises enter the graph. A premise is not
    independently verified. All lines share the caller-declared scope.
    Offsets are Python character offsets, not bytes.
    """
    if not isinstance(text, str) or not isinstance(scope, Scope):
        raise TypeError("text and explicit Scope required")
    lines = text.splitlines(keepends=True)
    if not isinstance(roles, dict) or any(type(k) is not int or k < 1 or k > len(lines)
            or v not in ("premise", "query") for k, v in roles.items()):
        raise ValueError("invalid line roles")
    stores = ScopedGraphs()
    entries = []
    offset = 0
    for n, line in enumerate(lines, 1):
        surface = line.rstrip("\r\n")
        role = roles.get(n, "unassigned")
        claim = parse(surface)
        status = "UNASSIGNED"
        if role == "premise":
            status = "ACCEPTED_PREMISE" if stores.add(scope, surface, "line:" + str(n)) else "UNSUPPORTED_PREMISE"
        elif role == "query":
            status = "PENDING"
        entries.append(Entry(n, offset, offset + len(surface), surface, role, status))
        offset += len(line)
    out = []
    for entry in entries:
        if entry.role != "query":
            out.append(entry)
            continue
        result = stores.query(scope, entry.text)
        out.append(Entry(entry.line, entry.start, entry.end, entry.text, entry.role,
                         result["status"], tuple(result.get("evidence", ()))))
    return tuple(out)
