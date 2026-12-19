# BURHAN Discovery Core

## Purpose

The first research implementation of BURHAN's law-discovery direction is a
bounded symbolic-regression engine. It searches polynomial candidate terms
(up to degree three), selects a compact model using a training-only BIC score,
and reports performance on a deterministic held-out partition.

It is intentionally dependency-free and does not alter Agent Brain, NPC Brain,
or their runtime interfaces.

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

## What it does

- Builds polynomial candidate terms from explicitly supplied numeric variables.
- Selects a compact subset using a training-only information criterion.
- Fits coefficients with a standard-library, column-scaled QR least-squares solver using re-orthogonalization; this avoids the condition-number squaring of normal equations.
- Builds an order-independent deterministic holdout partition from canonical row hashes, so simply reordering a dataset does not change train/test membership.
- Evaluates the selected relation on rows not used for fitting.
- Returns the expression, coefficients, train/test errors, baseline error,
  held-out R², and a thresholded validation flag.
- Provides prediction methods for new observations.

## Scientific limits

This is a first bounded baseline, not a universal law-discovery system.
It only searches polynomial expressions in the supplied variables. It does not
discover arbitrary functions, establish causality from observational data,
prove a law, infer hidden variables, or guarantee extrapolation outside the
observed domain. A high held-out score is evidence of predictive fit on that
partition—not proof of a scientific law.

The QR solver and content-hash holdout improve numerical and partition stability; they do not solve noisy-data robustness or adversarial distribution shift. The next research gates are robust loss/outlier analysis, uncertainty intervals, active experiment selection, causal intervention support, and comparisons against established symbolic-regression baselines.
