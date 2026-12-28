"""Strict age ordering within one explicitly shared context; no language model."""
from collections import deque
from .semantic import parse

class OrderGraph:
    def __init__(self, context):
        if not context:
            raise ValueError("explicit shared context required")
        self.context = context
        self.edges = {}

    def add(self, text, evidence_id):
        if not evidence_id:
            raise ValueError("evidence_id required")
        c = parse(text)
        if c is None or c.negated or c.attribution or c.modality != "asserted":
            return False
        self.edges.setdefault(c.left, []).append((c.right, evidence_id))
        return True

    def path(self, start, end):
        if start == end:
            return None
        queue = deque([(start, [])])
        seen = {start}
        while queue:
            node, evidence = queue.popleft()
            for nxt, eid in self.edges.get(node, []):
                trail = evidence + [eid]
                if nxt == end:
                    return trail
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append((nxt, trail))
        return None

    def query(self, text):
        return self.query_claim(parse(text))

    def query_claim(self, c):
        if c is None or c.attribution or c.modality != "asserted":
            return {"status": "UNKNOWN"}
        # A cycle anywhere makes the supplied strict-order premises inconsistent.
        for left, edges in self.edges.items():
            for right, eid in edges:
                back = self.path(right, left)
                if back is not None:
                    return {"status": "INCONSISTENT", "evidence": [eid] + back}
        forward = self.path(c.left, c.right)
        reverse = self.path(c.right, c.left)
        if forward is not None:
            return {"status": "REFUTED" if c.negated else "SUPPORTED", "evidence": forward}
        if reverse is not None and not c.negated:
            return {"status": "REFUTED", "evidence": reverse}
        return {"status": "UNKNOWN"}
