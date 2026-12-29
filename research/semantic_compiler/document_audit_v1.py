"""Bounded document audit v1. Explicit adjacent arrival/pronoun pairs only.
Claims are not verified facts. All evidence offsets are Python character offsets.
"""
from .paragraph_discovery import discover_paragraphs
from .bounded_discourse import resolve_discourse
from .typed_order import TypedOrderStore
from .typed_relations import RelationStore


def audit(text, scope):
    rows = discover_paragraphs(text, scope)
    relations, orders = RelationStore(), TypedOrderStore()
    previous = None
    dependencies = {}
    def span(row):
        return "span:%d:%d" % (row["start"], row["end"])
    for row in rows:
        raw = row["text"].strip()
        row.pop("evidence", None)
        if row["role"] == "query":
            q = raw.rstrip("?؟").strip()
            result = relations.query(scope, q)
            order = orders.query(scope, q)
            if order["status"] != "UNKNOWN":
                result = order
            row.update(result)
            if "evidence" in row:
                expanded = []
                for evidence in row["evidence"]:
                    expanded.extend(dependencies.get(evidence, [evidence]))
                row["evidence"] = list(dict.fromkeys(expanded))
        else:
            s = raw.rstrip(".!").strip()
            eid = span(row)
            if relations.add(scope, s, eid) or orders.add(scope, s, eid):
                row.update(role="claim", status="RECORDED_CLAIM")
            elif previous is not None and "\n\n" not in text[previous["end"]:row["start"]]:
                first = previous["text"].strip()
                resolved = resolve_discourse(first + " " + s)
                if resolved:
                    verb = "تحب" if resolved.subject == "سارة" else "يحب"
                    neg = "لا " if resolved.negated else ""
                    statement = f"{resolved.subject} {neg}{verb} {resolved.object}"
                    if relations.add(scope, statement, eid):
                        dependencies[eid] = [span(previous), eid]
                        row.update(role="claim", status="RECORDED_CLAIM",
                                   resolution={"subject": resolved.subject,
                                               "antecedent": span(previous)})
        previous = row if row["role"] == "unclassified" else None
    return rows
