"""V40 research: evidence-gated portfolio; not a proof of general intelligence.
Design inspirations: 49:6 (verify reports), 17:36 (avoid unsupported claims),
39:18 (compare alternatives). Interpretive inspiration, not scientific proof.
"""
import math
from dataclasses import replace
from research.v35_counterexample_synthesis import Burhan, verify
from research.v38_adaptive import Adaptive
from research.v39_compositional import Compositional

class Portfolio(Burhan):
    def discover(self):
        self.evaluations = 0
        self.model = None
        self.candidates = []
        self.audit_trail = []
        data = tuple(sorted(self.evidence, key=lambda p: (p.x, p.y)))
        if not data:
            self.status = "INSUFFICIENT_EVIDENCE"
            return None
        # Group identical inputs to avoid train/validation leakage.
        xs = sorted({p.x for p in data})
        held = set(xs[::4]) if len(xs) >= 4 else set()
        train = tuple(p for p in data if p.x not in held)
        val = tuple(p for p in data if p.x in held)
        if not train or not val:
            self.status = "INSUFFICIENT_VALIDATION"
            return None
        budget = self.config.max_evaluations
        pool = set()
        for cls in (Adaptive, Compositional):
            allowance = min(budget-self.evaluations, max(1, budget*2//5))
            if allowance < 1:
                break
            engine = cls(replace(self.config, max_evaluations=allowance))
            for p in train:
                engine.observe(p)
            engine.discover()
            self.evaluations += engine.evaluations
            pool.update(engine.candidates)
            if engine.model is not None:
                pool.add(engine.model)
            self.audit_trail.append((cls.__name__, engine.evaluations, engine.status))
        ranked = []
        for e in sorted(pool, key=lambda e: (e.size, e.render())):
            if self.evaluations >= budget:
                break
            self.evaluations += 1
            a, b = verify(e, train), verify(e, val)
            if math.isfinite(a.score) and math.isfinite(b.score):
                ranked.append(((max(a.score,b.score), a.score+b.score,
                                e.size,e.render()), e))
        ranked.sort(key=lambda item:item[0])
        if not ranked:
            self.status = "NO_VALID_MODEL"
            return None
        self.candidates = [e for _,e in ranked[:self.config.beam_width]]
        self.model = self.candidates[0]
        v = verify(self.model, data)
        self.status = ("EMPIRICALLY_CONSISTENT" if v.worst_error <= self.config.tolerance
                       else "APPROXIMATE")
        self.history.append(dict(selected=self.model.render(), status=self.status,
                                 evaluations=self.evaluations, mae=v.mae))
        return self.model
