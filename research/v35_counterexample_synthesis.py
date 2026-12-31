"""BURHAN V35 — Counterexample-driven program synthesis.
Research prototype; no claim of universal intelligence.
Quran-inspired: 17:36, 21:22, 27:27, 39:18, 49:6, 67:3.
"""
from __future__ import annotations
import math
import random
import json
from dataclasses import dataclass
from typing import Optional
from itertools import product

@dataclass(frozen=True)
class Evidence:
    x: float
    y: float
    source: str = "observation"
    def __post_init__(self):
        if not all(map(math.isfinite, (self.x, self.y))):
            raise ValueError("Non-finite evidence")

@dataclass(frozen=True)
class Expr:
    op: str
    args: tuple = ()
    @property
    def size(self):
        return 1 + sum(a.size for a in self.args if isinstance(a, Expr))
    def evaluate(self, x):
        if self.op == "x": return x
        if self.op == "const": return self.args[0]
        v = [a.evaluate(x) for a in self.args]
        if self.op == "+": return v[0]+v[1]
        if self.op == "-": return v[0]-v[1]
        if self.op == "*": return v[0]*v[1]
        if self.op == "/":
            if abs(v[1]) < 1e-12: raise ArithmeticError("Division by zero")
            return v[0]/v[1]
        if self.op == "sin": return math.sin(v[0])
        if self.op == "cos": return math.cos(v[0])
        if self.op == "abs": return abs(v[0])
        if self.op == "square": return v[0]**2
        if self.op == "log":
            if v[0] <= 0: raise ArithmeticError("Invalid logarithm")
            return math.log(v[0])
        raise ValueError("Unknown operation")
    def render(self):
        if self.op == "x": return "x"
        if self.op == "const": return str(self.args[0])
        if len(self.args) == 1: return f"{self.op}({self.args[0].render()})"
        a,b = self.args
        return f"({a.render()} {self.op} {b.render()})"

X = Expr("x")
CONSTANTS = tuple(Expr("const",(float(c),)) for c in (-2,-1,0,1,2,3))

def make(op,*args):
    if op in ("+","*"): args = tuple(sorted(args,key=lambda a:a.render()))
    if len(args)==2:
        a,b=args
        if op=="-" and a==b: return CONSTANTS[2]
        if op=="+":
            if a==CONSTANTS[2]: return b
            if b==CONSTANTS[2]: return a
        if op=="*":
            if a==CONSTANTS[2] or b==CONSTANTS[2]: return CONSTANTS[2]
            if a==CONSTANTS[3]: return b
            if b==CONSTANTS[3]: return a
            if a==b: return Expr("square",(a,))
    return Expr(op,tuple(args))

def predict(expr,x):
    try:
        y=expr.evaluate(x)
        if not math.isfinite(y) or abs(y)>1e12: return None
        return y
    except (ArithmeticError,ValueError,OverflowError):
        return None

@dataclass(frozen=True)
class Verdict:
    mae: float
    worst_error: float
    complexity: int
    invalid: int
    score: float

def verify(expr,evidence,penalty=1e-5):
    evidence=tuple(evidence)
    if not evidence: return Verdict(math.inf,math.inf,expr.size,0,math.inf)
    errors=[]; invalid=0
    for p in evidence:
        y=predict(expr,p.x)
        if y is None: invalid+=1
        else: errors.append(abs(y-p.y))
    if invalid: return Verdict(math.inf,math.inf,expr.size,invalid,math.inf)
    mae=sum(errors)/len(errors); worst=max(errors)
    return Verdict(mae,worst,expr.size,invalid,mae+0.1*worst+penalty*expr.size)

def fingerprint(expr,probes):
    return tuple(None if (y:=predict(expr,x)) is None else round(y,8) for x in probes)

@dataclass(frozen=True)
class Config:
    max_evaluations: int=20000
    beam_width: int=64
    max_size: int=9
    tolerance: float=1e-6
    seed: int=35
    def __post_init__(self):
        if min(self.max_evaluations,self.beam_width,self.max_size)<1:
            raise ValueError("Invalid search budget")
        if not math.isfinite(self.tolerance) or self.tolerance<0:
            raise ValueError("Invalid tolerance")

class Burhan:
    def __init__(self,config=None):
        self.config=config or Config()
        self.rng=random.Random(self.config.seed)
        self.evidence=[]; self.counterexamples=[]; self.history=[]
        self.model: Optional[Expr]=None
        self.candidates=[]; self.status="UNTRAINED"; self.evaluations=0
    def observe(self,point):
        self.evidence.append(point)
        if self.model is None: return
        y=predict(self.model,point.x)
        if y is None or abs(y-point.y)>self.config.tolerance:
            self.counterexamples.append(point)
            self.status="REVISION_REQUIRED"
    def discover(self):
        if not self.evidence:
            self.status="INSUFFICIENT_EVIDENCE"; return None
        data=tuple(self.evidence); probes=tuple(sorted({p.x for p in data}))
        self.evaluations=0; seen=set(); behavior=set(); ranked=[]; frontier=[]
        def consider(expr):
            if self.evaluations>=self.config.max_evaluations: return False
            if expr.size>self.config.max_size or expr in seen: return False
            seen.add(expr); self.evaluations+=1
            signature=fingerprint(expr,probes)
            if signature in behavior: return False
            behavior.add(signature)
            verdict=verify(expr,data)
            if not math.isfinite(verdict.score): return False
            ranked.append((verdict.score,expr)); frontier.append(expr)
            return True
        for atom in (X,)+CONSTANTS: consider(atom)
        unary=("square","abs","sin","cos","log"); binary=("+","-","*","/")
        for generation in range(self.config.max_size):
            if self.evaluations>=self.config.max_evaluations or not frontier: break
            parents=[e for _,e in sorted(ranked,key=lambda item:(item[0],item[1].size))[:self.config.beam_width]]
            previous=list(frontier); frontier.clear()
            for a in previous:
                for op in unary: consider(make(op,a))
            pairs=list(product(parents,(X,)+CONSTANTS)); self.rng.shuffle(pairs)
            for a,b in pairs:
                for op in binary:
                    consider(make(op,a,b))
                    if op in ("-","/"): consider(make(op,b,a))
                    if self.evaluations>=self.config.max_evaluations: break
                if self.evaluations>=self.config.max_evaluations: break
            if not frontier: break
        if not ranked:
            self.model=None; self.status="NO_VALID_MODEL"; return None
        ranked.sort(key=lambda item:(item[0],item[1].size,item[1].render()))
        self.candidates=[e for _,e in ranked[:self.config.beam_width]]
        old=self.model; self.model=ranked[0][1]; v=verify(self.model,data)
        self.status="EMPIRICALLY_CONSISTENT" if v.worst_error<=self.config.tolerance else "APPROXIMATE"
        self.history.append(dict(previous=old.render() if old else None,selected=self.model.render(),status=self.status,evaluations=self.evaluations,mae=v.mae,worst_error=v.worst_error))
        return self.model

def choose_experiment(engine,possible_inputs):
    observed={p.x for p in engine.evidence}; best_x=None; best=-1.0
    for x in possible_inputs:
        if x in observed: continue
        values=[predict(m,x) for m in engine.candidates]
        values=[v for v in values if v is not None]
        if len(values)<2: continue
        d=max(values)-min(values)
        if d>best: best_x,best=x,d
    return {"input":best_x,"disagreement":best if best_x is not None else None}

def revise(engine,new_evidence):
    old=engine.model
    for p in new_evidence: engine.observe(p)
    new=engine.discover()
    return {"previous":old.render() if old else None,"revised":new.render() if new else None,"status":engine.status,"counterexamples":len(engine.counterexamples)}

def audit(engine,hidden_test):
    test=tuple(hidden_test)
    if engine.model is None: return {"status":"NO_MODEL"}
    if not test: return {"status":"NO_TEST_DATA"}
    if any(p.x in {q.x for q in engine.evidence} for p in test): return {"status":"DATA_OVERLAP"}
    v=verify(engine.model,test)
    return dict(status="PASSED" if v.worst_error<=engine.config.tolerance else "FAILED",model=engine.model.render(),mae=v.mae,worst_error=v.worst_error,complexity=v.complexity,samples=len(test),generalization_proven=False)

def answer(engine,x,disagreement_limit=0.1):
    if engine.model is None: return {"status":"UNKNOWN"}
    if engine.status=="REVISION_REQUIRED": return {"status":"REVISION_REQUIRED"}
    values=[predict(m,x) for m in engine.candidates[:8]]
    values=[v for v in values if v is not None]
    if len(values)<2: return {"status":"INSUFFICIENT_SUPPORT"}
    spread=max(values)-min(values)
    if spread>disagreement_limit: return {"status":"UNCERTAIN","disagreement":spread}
    value=predict(engine.model,x)
    if value is None: return {"status":"OUT_OF_DOMAIN"}
    return {"status":"PREDICTION","value":value,"disagreement":spread,"certainty_guaranteed":False}

def benchmark():
    tasks={"linear":lambda x:x+2,"quadratic":lambda x:x*x-1,"cubic":lambda x:x*x*x,"absolute":abs,"periodic":math.sin,"rational":lambda x:1/(x*x+1)}
    results=[]
    for name,target in tasks.items():
        engine=Burhan()
        for x in range(-8,9): engine.observe(Evidence(x/2,target(x/2)))
        engine.discover()
        testing=[Evidence(x/3,target(x/3)) for x in (-17,-13,11,14,19)]
        results.append(dict(task=name,evaluations=engine.evaluations,**audit(engine,testing)))
    return results

def adversarial_tests():
    tests={}; engine=Burhan()
    tests["empty_evidence"]=engine.discover() is None
    for x in range(-4,5): engine.observe(Evidence(x,x*x-1))
    engine.discover()
    tests["model_discovered"]=engine.model is not None
    tests["budget_respected"]=engine.evaluations<=engine.config.max_evaluations
    tests["overlap_rejected"]=audit(engine,[Evidence(0,-1)])["status"]=="DATA_OVERLAP"
    engine.observe(Evidence(10,999))
    tests["counterexample_detected"]=engine.status=="REVISION_REQUIRED"
    tests["unsafe_prediction_blocked"]=answer(engine,3)["status"]=="REVISION_REQUIRED"
    tests["counterexample_preserved"]=len(engine.counterexamples)>0
    tests["invalid_domain"]=predict(Expr("log",(X,)),-1) is None
    tests["simplification"]=make("*",X,X)==Expr("square",(X,))
    return tests

if __name__=="__main__":
    print("BURHAN V35")
    tests=adversarial_tests()
    print(json.dumps(tests,indent=2))
    print(f"Tests: {sum(tests.values())}/{len(tests)}")
    print(json.dumps(benchmark(),indent=2,ensure_ascii=False,allow_nan=False))
    print("Independent blind evaluation required.")
    print("Superintelligence: NOT ESTABLISHED.")
