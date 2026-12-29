"""Evaluate exception guard only; never assert the defeasible base."""
from .exceptions import extract


def evaluate(text, graph):
    scope = extract(text)
    if scope is None:
        return {"status": "UNKNOWN", "reason": "unsupported syntax"}
    # Reuse the original surface? Claims are queried directly through a
    # deliberately narrow adapter supplied by the caller.
    return evaluate_scope(scope, graph)


def evaluate_scope(scope, graph):
    """graph must implement query_claim with OrderGraph query semantics."""
    result = graph.query_claim(scope.exception)
    status = result["status"]
    if status == "INCONSISTENT":
        return {"status": "INCONSISTENT", "evidence": result.get("evidence", [])}
    if status == "SUPPORTED":
        return {"status": "EXCEPTION_ACTIVE", "evidence": result.get("evidence", [])}
    if status == "REFUTED":
        return {"status": "BASE_APPLICABLE", "evidence": result.get("evidence", [])}
    return {"status": "UNKNOWN", "reason": "exception guard unresolved"}
