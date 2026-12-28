"""Explicit scope isolation. No implicit inheritance or universal quantification."""
from dataclasses import dataclass
from .order_graph import OrderGraph

@dataclass(frozen=True)
class Scope:
    context: str
    domain: str

    def __post_init__(self):
        if not self.context.strip() or not self.domain.strip():
            raise ValueError("context and domain required")

class ScopedGraphs:
    """Separate evidence stores per exact caller-supplied scope."""
    def __init__(self):
        self.graphs = {}

    def add(self, scope, text, evidence_id):
        if not isinstance(scope, Scope):
            raise TypeError("explicit Scope required")
        graph = self.graphs.setdefault(scope, OrderGraph(scope.context))
        return graph.add(text, evidence_id)

    def query(self, scope, text):
        if not isinstance(scope, Scope):
            raise TypeError("explicit Scope required")
        graph = self.graphs.get(scope)
        if graph is None:
            return {"status": "UNKNOWN"}
        return graph.query(text)
