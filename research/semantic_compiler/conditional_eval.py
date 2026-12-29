"""Evaluate a conditional guard without silently asserting its consequent."""
from .conditional import extract
from .scope import Scope, ScopedGraphs


def evaluate(text, scope, stores):
    if not isinstance(scope, Scope) or not isinstance(stores, ScopedGraphs):
        raise TypeError("explicit Scope and ScopedGraphs required")
    rule = extract(text)
    if rule is None:
        return {"status": "UNKNOWN", "reason": "unsupported syntax"}
    graph = stores.graphs.get(scope)
    if graph is None:
        return {"status": "UNKNOWN", "reason": "no evidence in scope"}
    result = graph.query_claim(rule.antecedent)
    status = result["status"]
    if status == "INCONSISTENT":
        return {"status": "INCONSISTENT", "evidence": result.get("evidence", [])}
    if status == "SUPPORTED":
        return {"status": "CONSEQUENT_APPLICABLE", "consequent": rule.consequent,
                "evidence": result.get("evidence", [])}
    if status == "REFUTED":
        return {"status": "ANTECEDENT_REFUTED", "evidence": result.get("evidence", [])}
    return {"status": "UNKNOWN", "reason": "antecedent unresolved"}
