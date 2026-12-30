"""V9: bounded autonomous concept discovery in a synthetic environment.

No natural-language corpus. The simulator is a source of observations, not
knowledge of the hidden rule. This is not general language understanding.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import product
from math import isfinite
import random


class World:
    """Toy sensor world. Only reset/step are exposed to the learner."""
    def __init__(self, seed=0):
        self._rng = random.Random(seed)
        self._state = 0

    def reset(self):
        self._state = self._rng.randrange(8)
        return self._state

    def step(self, action):
        if action not in (0, 1):
            raise ValueError("invalid action")
        x = self._state
        self._state = ((x + 1) % 8 if action == 0 else (2*x + 1) % 8)
        return self._state


@dataclass(frozen=True)
class Event:
    before: int
    action: int
    after: int


def explore(world, count, seed=0):
    """Choose interventions without access to the transition rule."""
    if count < 1:
        raise ValueError("positive count required")
    rng = random.Random(seed)
    events = []
    for _ in range(count):
        before = world.reset()
        action = rng.randrange(2)
        events.append(Event(before, action, world.step(action)))
    return events


@dataclass(frozen=True)
class Concept:
    """A learned partition of the observed sensor values."""
    cuts: tuple

    def symbol(self, value):
        return sum(value >= cut for cut in self.cuts)


class Grammar:
    """Internal expression: (current-symbol, action-symbol) -> next-symbol."""
    def __init__(self, concept):
        self.concept = concept
        self.rules = {}
        self.fallback = None

    def fit(self, events):
        if not events:
            raise ValueError("empty training set")
        groups = defaultdict(Counter)
        totals = Counter()
        for e in events:
            key = (self.concept.symbol(e.before), e.action)
            target = self.concept.symbol(e.after)
            groups[key][target] += 1
            totals[target] += 1
        # Deterministic tie breaking.
        pick = lambda c: min(c, key=lambda k: (-c[k], k))
        self.rules = {k: pick(v) for k, v in groups.items()}
        self.fallback = pick(totals)
        return self

    def predict(self, before, action):
        if self.fallback is None:
            raise ValueError("not fitted")
        return self.rules.get((self.concept.symbol(before), action), self.fallback)

    def error(self, events):
        if not events:
            raise ValueError("empty evaluation set")
        return sum(self.predict(e.before, e.action) != self.concept.symbol(e.after)
                   for e in events) / len(events)


def candidates(values, max_cuts=3):
    """Generate partitions from observed values; no named concepts supplied."""
    from itertools import combinations
    vals = sorted(set(values))
    boundaries = [(a+b)/2 for a,b in zip(vals, vals[1:])]
    yield Concept(())
    for n in range(1, min(max_cuts, len(boundaries))+1):
        for cuts in combinations(boundaries, n):
            yield Concept(cuts)


class Discovery:
    """Search partitions with a fixed exact-value evaluation objective."""
    def __init__(self, max_cuts=3, penalty=0.01):
        if max_cuts < 0 or penalty < 0:
            raise ValueError("invalid search limits")
        self.max_cuts = max_cuts
        self.penalty = penalty
        self.model = None
        self.history = []

    def fit(self, train, validation):
        if not train or not validation:
            raise ValueError("separate train and validation required")
        values = sorted({e.before for e in train} | {e.after for e in train})
        best = None
        for concept in candidates(values, self.max_cuts):
            model = Grammar(concept).fit(train)
            # Decode symbols using training observations only.
            buckets = defaultdict(Counter)
            for e in train:
                buckets[concept.symbol(e.after)][e.after] += 1
            decode = {k: min(v, key=lambda x: (-v[x], x)) for k,v in buckets.items()}
            default = min(values)
            def predict(e):
                return decode.get(model.predict(e.before, e.action), default)
            err = sum(predict(e) != e.after for e in validation)/len(validation)
            objective = err + self.penalty*len(concept.cuts)
            key = (objective, len(concept.cuts), concept.cuts)
            if best is None or key < best[0]:
                best = (key, model, decode, default, err)
        _, self.model, self.decode, self.default, err = best
        self.history.append({"cuts": self.model.concept.cuts, "validation_error": err})
        return self

    def predict(self, before, action):
        if self.model is None:
            raise ValueError("not fitted")
        return self.decode.get(self.model.predict(before, action), self.default)

    def evaluate(self, test):
        if not test:
            raise ValueError("empty test")
        return sum(self.predict(e.before,e.action) != e.after for e in test)/len(test)
