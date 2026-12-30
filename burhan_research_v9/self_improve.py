"""Bounded self-improvement: select search complexity using validation only."""
from dataclasses import dataclass
from burhan_research_v9 import Discovery, Grammar, candidates

@dataclass
class Trial:
    cuts: int
    penalty: float
    validation_error: float
    objective: float

class SelfImprover:
    """Select a search policy; never receives final test data."""
    def __init__(self):
        self.trials = []
        self.best = None

    def fit(self, train, validation):
        if not train or not validation:
            raise ValueError("nonempty splits required")
        self.trials = []
        best_key = None
        for cuts in range(4):
            for penalty in (0.0, 0.01, 0.05):
                model = Discovery(cuts, penalty).fit(train, validation)
                error = model.evaluate(validation)
                objective = error + 0.01 * len(model.model.concept.cuts)
                self.trials.append(Trial(cuts, penalty, error, objective))
                key = (objective, len(model.model.concept.cuts), cuts, penalty)
                if best_key is None or key < best_key:
                    best_key, self.best = key, model
        return self

    def predict(self, before, action):
        if self.best is None:
            raise ValueError("not fitted")
        return self.best.predict(before, action)

    def evaluate(self, test):
        if self.best is None:
            raise ValueError("not fitted")
        return self.best.evaluate(test)
