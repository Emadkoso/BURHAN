"""Scoped exception evaluation; no automatic assertion of rule conclusions."""
from .scope import Scope, ScopedGraphs
from .exception_eval import evaluate


def evaluate_in_scope(text, scope, stores):
    if not isinstance(scope, Scope) or not isinstance(stores, ScopedGraphs):
        raise TypeError("explicit Scope and ScopedGraphs required")
    graph = stores.graphs.get(scope)
    if graph is None:
        return {"status": "UNKNOWN", "reason": "no evidence in scope"}
    return evaluate(text, graph)
