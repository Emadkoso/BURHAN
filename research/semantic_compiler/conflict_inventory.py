"""Document-level conflict inventory for supported bounded claims only."""
from .document_audit_v1 import audit


def conflict_inventory(text, scope):
    """Return conflicts found by querying each recorded claim against the document.
    This is not exhaustive for unsupported language or arbitrary logical formulas.
    """
    rows = audit(text, scope)
    findings = []
    for row in rows:
        if row["role"] != "claim":
            continue
        # A resolved pronoun is not directly queryable as a standalone claim.
        if "resolution" in row:
            continue
        probe = row["text"].strip().rstrip(".!").strip()
        if not probe:
            continue
        checked = audit(text + "\n\n" + probe + "؟", scope)
        result = checked[-1]
        if result["status"] == "INCONSISTENT":
            findings.append({"claim_span": [row["start"], row["end"]],
                             "evidence": result.get("evidence", [])})
    return {"findings": findings,
            "unsupported_spans": [[r["start"], r["end"]] for r in rows
                                  if r["role"] == "unclassified"],
            "coverage": "bounded; not a complete semantic audit"}
