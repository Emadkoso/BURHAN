"""Bounded residual-driven symbolic research prototype. No external dependencies.

This is predictive model search, not causal identification. Evaluation data must
be supplied only to evaluate(); callers must isolate it from search.
"""
from dataclasses import dataclass
from math import isfinite
from typing import Tuple
from burhan.discovery import LawTerm, _fit, _mse

@dataclass(frozen=True)
class Feature:
    op: str
    args: Tuple[str, ...]
    def value(self, row):
        a = float(row[self.args[0]])
        if self.op == "identity": return a
        if self.op == "square": return a*a
        if self.op == "abs": return abs(a)
        if self.op == "hinge": return max(0.0, a)
        if self.op == "product": return a*float(row[self.args[1]])
        raise ValueError("unknown operation")

def expand(row, features):
    return {"f"+str(i): f.value(row) for i,f in enumerate(features)}

@dataclass(frozen=True)
class Model:
    features: tuple
    coefficients: tuple
    def predict(self, row):
        return self.coefficients[0] + sum(c*f.value(row) for c,f in zip(self.coefficients[1:],self.features))

def loss(model, rows, target):
    return sum((model.predict(r)-r[target])**2 for r in rows)/len(rows)

def candidates(names):
    # A bounded compositional grammar, not a fixed list of candidate laws.
    for name in names:
        for op in ("identity","square","abs","hinge"):
            yield Feature(op,(name,))
    for i,a in enumerate(names):
        for b in names[i+1:]:
            yield Feature("product",(a,b))

@dataclass
class SearchResult:
    model: Model
    evaluations: int
    history: list
    status: str

def fit_model(rows, target, features):
    transformed=[]
    for row in rows:
        r=expand(row,features)
        r["target"]=row[target]
        transformed.append(r)
    terms=[LawTerm((("f"+str(i),1),)) for i in range(len(features))]
    coef=_fit(transformed,"target",terms)
    return None if coef is None else Model(tuple(features),coef)

def search(train, validation, target, names, budget=48, max_terms=4):
    """Forward residual search; validation is for selection, NOT final testing."""
    if not train or not validation or budget < 1 or max_terms < 1:
        raise ValueError("nonempty splits and positive limits required")
    if not names or target in names or len(set(names))!=len(names):
        raise ValueError("distinct input names required")
    for row in list(train)+list(validation):
        if not all(isfinite(float(row[k])) for k in tuple(names)+(target,)):
            raise ValueError("nonfinite data")
    pool=list(candidates(names))
    model=fit_model(train,target,())
    score=loss(model,validation,target)
    used=0
    history=[]
    while len(model.features)<max_terms and used<budget:
        best=None
        # Rank by absolute correlation with training residuals, not holdout labels.
        residual=[r[target]-model.predict(r) for r in train]
        def rank(f):
            v=[f.value(r) for r in train]
            mean=sum(v)/len(v)
            norm=sum((x-mean)**2 for x in v)**0.5
            return abs(sum((x-mean)*e for x,e in zip(v,residual)))/norm if norm>1e-12 else 0
        ordered=sorted((f for f in pool if f not in model.features),key=lambda f:(-rank(f),f.op,f.args))
        for f in ordered:
            if used>=budget: break
            trial=fit_model(train,target,model.features+(f,))
            used+=1
            if trial is None: continue
            s=loss(trial,validation,target)
            if best is None or s<best[0]: best=(s,trial)
        if best is None or best[0]>=score-1e-10: break
        score,model=best
        history.append({"features":[(f.op,f.args) for f in model.features],"validation_mse":score})
    return SearchResult(model,used,history,"CANDIDATE" if history else "NO_IMPROVEMENT")

def evaluate(result, test, target):
    """Final evaluation only; never use this result to select a model."""
    if not test: raise ValueError("empty test")
    return {"test_mse":loss(result.model,test,target),"evaluations":result.evaluations}

def gate(result, validation, target, max_mse, min_gain=0.05):
    """Validation-only screening; independent final review is still required."""
    if not validation or max_mse < 0 or not 0 <= min_gain <= 1:
        raise ValueError("invalid gate parameters")
    baseline = Model((), (sum(r[target] for r in validation)/len(validation),))
    base = loss(baseline, validation, target)
    error = loss(result.model, validation, target)
    accepted = bool(result.model.features) and error <= max_mse and error < base*(1-min_gain)
    return {"decision": "CANDIDATE" if accepted else "ABSTAIN",
            "validation_mse": error, "baseline_mse": base}
