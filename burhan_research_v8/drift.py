"""Experimental sequential drift monitor and hypothesis ledger for V8.
No production decisions. Call observe only after the true outcome arrives.
"""
from dataclasses import dataclass
from math import isfinite
from statistics import mean
from burhan_research_v8 import search, loss

@dataclass
class DriftMonitor:
    reference_mse: float
    window: int = 20
    factor: float = 4.0
    floor: float = 0.01

    def __post_init__(self):
        if not isfinite(self.reference_mse) or self.reference_mse < 0 or self.window < 2 or self.factor <= 1 or self.floor <= 0:
            raise ValueError("invalid drift parameters")
        self.errors = []
        self.alert = False

    def observe(self, prediction, actual):
        if not isfinite(prediction) or not isfinite(actual):
            raise ValueError("nonfinite observation")
        self.errors.append((prediction - actual)**2)
        self.errors = self.errors[-self.window:]
        self.alert = len(self.errors) == self.window and mean(self.errors) > self.factor * max(self.reference_mse, self.floor)
        return self.alert

class Ledger:
    """In-memory audit trail; no automatic promotion or persistent storage."""
    def __init__(self):
        self.records = []

    def record(self, result, decision, reason):
        self.records.append({"features": [(f.op, f.args) for f in result.model.features],
                             "coefficients": result.model.coefficients,
                             "decision": decision, "reason": reason})

def refit_after_alert(monitor, ledger, old_result, train, validation, target, names, budget=48):
    """Caller supplies only post-alert labeled data; validation is not a final test."""
    if not monitor.alert:
        raise ValueError("no drift alert")
    ledger.record(old_result, "RETIRED", "rolling error threshold exceeded")
    candidate = search(train, validation, target, names, budget=budget)
    ledger.record(candidate, "CANDIDATE" if candidate.history else "ABSTAIN", "post-alert search; independent test required")
    return candidate
