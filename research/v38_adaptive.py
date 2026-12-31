"""V38 research: bounded adaptive portfolio and counterexample-aware selection.
No production changes. Validation is for selection, not a blind test.
"""
from dataclasses import replace
import math
from research.v35_counterexample_synthesis import (
    Burhan, Config, X, CONSTANTS, make, predict, verify
)
from research.v36_composition import Composition

class Adaptive(Burhan):
    def discover(self):
        self.evaluations = 0
        if not self.evidence:
            self.status = "INSUFFICIENT_EVIDENCE"
            return None
        data = tuple(self.evidence)
        # Deterministic interleaving; all points remain internal to training.
        ordered = sorted(data, key=lambda p: p.x)
        val = tuple(p for i,p in enumerate(ordered) if i % 4 == 0)
        train = tuple(p for i,p in enumerate(ordered) if i % 4 != 0)
        if not train or not val:
            train = val = data
        budget = self.config.max_evaluations
        pool = set()
        for cls in (Burhan, Composition):
            allowance = max(1, budget * 3 // 10)
            allowance = min(allowance, budget-self.evaluations)
            if allowance < 1:
                break
            engine = cls(replace(self.config, max_evaluations=allowance))
            for p in train:
                engine.observe(p)
            engine.discover()
            self.evaluations += engine.evaluations
            pool.update(engine.candidates)
        ranked = []
        seen = set()
        def add(e):
            if e in seen or e.size > self.config.max_size or self.evaluations >= budget:
                return
            seen.add(e)
            self.evaluations += 1
            v = verify(e, train)
            if math.isfinite(v.score):
                ranked.append((v.score, e))
        for e in sorted(pool, key=lambda e:(e.size,e.render())):
            add(e)
        for e in (X,)+CONSTANTS:
            add(e)
        # Expand promising subexpressions, with a rotating unary/binary schedule.
        # Preserve diverse candidates from both search strategies.
        for _ in range(self.config.max_size):
            if not ranked or self.evaluations >= budget:
                break
            ranked.sort(key=lambda t:(t[0],t[1].size,t[1].render()))
            top = [e for _,e in ranked[:self.config.beam_width]]
            before = len(seen)
            for a in top:
                for op in ("abs","square","sin","cos","log"):
                    add(make(op,a))
            for a in top:
                for b in top + list((X,)+CONSTANTS):
                    for op in ("+","-","*","/"):
                        add(make(op,a,b))
                        if op in ("-","/"):
                            add(make(op,b,a))
                    if self.evaluations >= budget:
                        break
                if self.evaluations >= budget:
                    break
            if len(seen)==before:
                break
        if not ranked:
            self.model=None
            self.status="NO_VALID_MODEL"
            return None
        # Select using internal validation only; final audit is separate.
        ranked.sort(key=lambda t:(t[0],t[1].size,t[1].render()))
        shortlist=[e for _,e in ranked[:self.config.beam_width]]
        def selection(e):
            a,b=verify(e,train),verify(e,val)
            return (max(a.score,b.score), a.score+b.score, e.size,e.render())
        shortlist.sort(key=selection)
        old=self.model
        self.model=shortlist[0]
        self.candidates=shortlist
        v=verify(self.model,data)
        self.status="EMPIRICALLY_CONSISTENT" if v.worst_error<=self.config.tolerance else "APPROXIMATE"
        self.history.append(dict(previous=old.render() if old else None,
            selected=self.model.render(),status=self.status,evaluations=self.evaluations,
            mae=v.mae,validation_mae=verify(self.model,val).mae))
        return self.model
