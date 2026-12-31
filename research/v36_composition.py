"""BURHAN V36: bounded compositional synthesis research.
Uses V35 primitives; no changes to production engine.
"""
import math
from research.v35_counterexample_synthesis import (
    Burhan, Config, Evidence, Expr, X, CONSTANTS, make, predict, verify, audit
)

class Composition(Burhan):
    def discover(self):
        self.evaluations = 0
        self.rng.seed(self.config.seed)
        if not self.evidence:
            self.status = "INSUFFICIENT_EVIDENCE"
            return None
        data = tuple(self.evidence)
        seen, behavior, ranked = set(), set(), []
        # Probe outside training inputs to avoid collapsing distinct functions.
        probes = tuple(sorted({p.x for p in data} | {-1.731, -0.317, 0.413, 1.829}))
        def add(e):
            if self.evaluations >= self.config.max_evaluations or e.size > self.config.max_size or e in seen:
                return
            seen.add(e)
            self.evaluations += 1
            v = verify(e, data)
            if not math.isfinite(v.score):
                return
            sig = tuple(None if (y := predict(e, x)) is None else round(y, 8) for x in probes)
            if sig in behavior:
                return
            behavior.add(sig)
            ranked.append((v.score, e))
        atoms = (X,) + CONSTANTS
        for a in atoms:
            add(a)
        # Seed useful composite denominators before broad beam expansion.
        for a in atoms:
            for b in atoms:
                for op in ("+", "-", "*", "/"):
                    add(make(op, a, b))
        for a in (X, make("square", X)):
            for b in (CONSTANTS[3], CONSTANTS[4], CONSTANTS[5]):
                den = make("+", a, b)
                add(den)
                add(make("/", CONSTANTS[3], den))
        for _ in range(self.config.max_size):
            if self.evaluations >= self.config.max_evaluations:
                break
            ranked.sort(key=lambda t: (t[0], t[1].size, t[1].render()))
            top = [e for _, e in ranked[:self.config.beam_width]]
            before = len(seen)
            for a in top:
                for op in ("square", "abs", "sin", "cos", "log"):
                    add(make(op, a))
            # Compose both sides from the beam, not only from atoms.
            for a in top:
                for b in top + list(atoms):
                    for op in ("+", "-", "*", "/"):
                        add(make(op, a, b))
                        if op in ("-", "/"):
                            add(make(op, b, a))
                    if self.evaluations >= self.config.max_evaluations:
                        break
                if self.evaluations >= self.config.max_evaluations:
                    break
            if len(seen) == before:
                break
        if not ranked:
            self.model = None
            self.status = "NO_VALID_MODEL"
            return None
        ranked.sort(key=lambda t: (t[0], t[1].size, t[1].render()))
        old = self.model
        self.model = ranked[0][1]
        self.candidates = [e for _, e in ranked[:self.config.beam_width]]
        v = verify(self.model, data)
        self.status = "EMPIRICALLY_CONSISTENT" if v.worst_error <= self.config.tolerance else "APPROXIMATE"
        self.history.append(dict(previous=old.render() if old else None, selected=self.model.render(), status=self.status, evaluations=self.evaluations, mae=v.mae))
        return self.model

def compare():
    import json
    tasks = {"linear": lambda x:x+2, "quadratic":lambda x:x*x-1,
             "cubic":lambda x:x*x*x, "absolute":abs, "periodic":math.sin,
             "rational":lambda x:1/(x*x+1)}
    results = []
    for name, f in tasks.items():
        for cls in (Burhan, Composition):
            engine = cls(Config(max_evaluations=20000, seed=35))
            for i in range(-8,9):
                engine.observe(Evidence(i/2, f(i/2)))
            engine.discover()
            test = [Evidence(i/3, f(i/3)) for i in (-17,-13,11,14,19)]
            results.append(dict(task=name, version=cls.__name__, evaluations=engine.evaluations, **audit(engine,test)))
    print(json.dumps(results, indent=2, allow_nan=False))
    print("Reused benchmark; not independent blind evidence.")
    return results

if __name__ == "__main__":
    compare()
