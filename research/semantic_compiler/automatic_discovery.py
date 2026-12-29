"""Conservative line-based discovery; statements are document claims, not truth.

Only supported explicit relations and bounded discourse are recognized.
Question-mark terminated lines are queries; other lines are candidate claims.
All claims in the document are visible to queries. No cross-document memory.
"""
from .typed_relations import RelationStore, parse_relation
from .discourse_bridge import add_discourse
from .bounded_discourse import resolve_discourse


def discover(text, scope):
    if not isinstance(text, str) or not isinstance(scope, str) or not scope:
        raise ValueError("text and nonempty scope required")
    store = RelationStore()
    rows = []
    offset = 0
    for n, line in enumerate(text.splitlines(keepends=True), 1):
        surface = line.rstrip("\r\n")
        s = surface.strip()
        row = dict(line=n, start=offset, end=offset+len(surface), text=surface)
        offset += len(line)
        if not s:
            row.update(role="empty", status="IGNORED")
        elif s.endswith(("?", "؟")):
            q = s[:-1].strip()
            row.update(role="query", status="PENDING", query=q)
        else:
            eid = "line:" + str(n)
            ok = store.add(scope, s, eid) or add_discourse(store, scope, s, eid)
            row.update(role="claim" if ok else "unclassified",
                       status="RECORDED_CLAIM" if ok else "UNSUPPORTED")
        rows.append(row)
    for row in rows:
        if row["role"] == "query":
            result = store.query(scope, row.pop("query"))
            row.update(result)
    return rows
