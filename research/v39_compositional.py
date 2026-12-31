"""V39 research: evidence-bounded compositional search.
Inspired by Quranic principles of checking reports (49:6), not following
without knowledge (17:36), and comparing alternatives (39:18).
These are design inspirations, not a proof of mathematical performance.
"""
import math
from dataclasses import replace
from research.v35_counterexample_synthesis import Burhan, X, CONSTANTS, make, verify

class Compositional(Burhan):
    """Retain structural diversity by size; wrap intermediate expressions."""
    def discover(self):
        self.evaluations = 0
        if not self.evidence:
            self.status = "INSUFFICIENT_EVIDENCE"
            self.model = None
            return None
        data = tuple(self.evidence)
        ordered = sorted(data, key=lambda p: p.x)
        train = tuple(p for i,p in enumerate(ordered) if i % 4 != 0)
        val = tuple(p for i,p in enumerate(ordered) if i % 4 == 0)
        if not train or not val:
            train = val = data
        budget = self.config.max_evaluations
        seen, ranked = set(), []
        def consider(e):
            if e in seen or e.size > self.config.max_size or self.evaluations >= budget:
                return
            seen.add(e)
            self.evaluations += 1
            v = verify(e, train)
            if math.isfinite(v.score):
                ranked.append((v.score,e))
        atoms = (X,) + CONSTANTS
        for a in atoms: consider(a)
        # Generate small building blocks independently of target fit, so a
        # poor standalone fit does not automatically exclude a useful subtree.
        unary = ("sin","cos","abs","square","log")
        binary = ("+","-","*","/")
        small = list(atoms)
        for a in atoms:
            for op in unary:
                e=make(op,a); consider(e)
                if e in seen and e not in small: small.append(e)
        for a in atoms:
            for b in atoms:
                for op in binary:
                    e=make(op,a,b); consider(e)
                    if e in seen and e not in small: small.append(e)
        # Wrap each small building block before pruning by its standalone
        # error. This permits abs(x + sin(x)) even if x + sin(x) scores poorly.
        for a in small:
            for op in unary: consider(make(op,a))
        # Bounded size-stratified beam; avoid letting one expression size
        # consume all slots. Every candidate is evaluated on training only.
        width = self.config.beam_width
        for _ in range(self.config.max_size):
            if self.evaluations >= budget: break
            buckets = {}
            for score,e in sorted(ranked,key=lambda t:(t[0],t[1].size,t[1].render())):
                bucket=buckets.setdefault(e.size,[])
                if len(bucket)<max(1,width//self.config.max_size): bucket.append(e)
            parents=[e for size in sorted(buckets) for e in buckets[size]]
            before=len(seen)
            for a in parents:
                for op in unary: consider(make(op,a))
            for a in parents:
                for b in atoms + tuple(parents):
                    for op in binary:
                        consider(make(op,a,b))
                        if op in ("-","/"): consider(make(op,b,a))
                    if self.evaluations>=budget: break
                if self.evaluations>=budget: break
            if len(seen)==before: break
        if not ranked:
            self.model=None; self.candidates=[]; self.status="NO_VALID_MODEL"
            return None
        ranked.sort(key=lambda t:(t[0],t[1].size,t[1].render()))
        shortlist=[e for _,e in ranked[:width]]
        def select(e):
            a,b=verify(e,train),verify(e,val)
            return (max(a.score,b.score),a.score+b.score,e.size,e.render())
        shortlist.sort(key=select)
        old=self.model
        self.model=shortlist[0]; self.candidates=shortlist
        v=verify(self.model,data)
        self.status="EMPIRICALLY_CONSISTENT" if v.worst_error<=self.config.tolerance else "APPROXIMATE"
        self.history.append(dict(previous=old.render() if old else None,
            selected=self.model.render(),status=self.status,evaluations=self.evaluations,
            mae=v.mae,validation_mae=verify(self.model,val).mae))
        return self.model
