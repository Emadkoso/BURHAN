# BURHAN Discovery Core

## Purpose

The first research implementation is a bounded symbolic-regression engine.
It searches polynomial candidate terms (up to degree three), selects a compact
model using a training-only BIC score, and evaluates it on a seeded, shuffled
holdout partition. The implementation has no runtime third-party dependency.

## Numerical and validation design

- The holdout is selected by a deterministic seeded shuffle, not by taking
  every Nth row. This reduces dependence on the order in which observations
  happen to be supplied.
- Least-squares coefficients are solved with Householder QR rather than
  forming normal equations. This is generally more numerically stable for
  ill-conditioned design matrices.
- Candidate-term selection and BIC scoring use training rows only.
- The holdout is evaluated only after the candidate model has been selected.
- The split seed is configurable with `split_seed` and defaults to 1729.

## Minimal example

```python
from burhan.discovery import SymbolicLawDiscovery

observations = [
    {"distance": x, "signal": 2.0 * x * x + 3.0 * x + 1.0}
    for x in range(-20, 21)
]

result = SymbolicLawDiscovery(max_degree=2).discover(
    observations, target="signal", variables=["distance"]
)

print(result.expression)
print("held-out R²:", result.test_r2)
print("validated:", result.validated)
```

## Scientific limits

This remains a bounded symbolic-regression baseline, not a universal
scientific-discovery system. It only searches polynomial expressions in the
supplied variables. It does not discover arbitrary functions, establish
causality from observational data, prove a law, infer hidden variables, or
guarantee extrapolation outside the observed domain.

The QR solver improves numerical conditioning but does not make the method
immune to extreme feature scaling, multicollinearity, outliers, or measurement
bias. The current implementation does not provide uncertainty intervals,
robust regression, active experiment design, or causal intervention logic.
A high held-out score is evidence of predictive fit on one partition—not proof
of a scientific law. Independent datasets and comparisons against established
symbolic-regression baselines remain necessary.
