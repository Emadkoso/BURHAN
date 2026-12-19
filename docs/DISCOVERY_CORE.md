# BURHAN Discovery Core

## Purpose

The first research implementation of BURHAN's law-discovery direction is a
bounded symbolic-regression engine. It searches polynomial candidate terms
(up to degree three), selects a compact model using a training-only BIC score,
and reports performance on a deterministic held-out partition.

The experiment-selection companion ranks caller-supplied candidate measurements
by disagreement among competing fitted models. Together they support a
hypothesis → prediction → discriminating measurement workflow. They do not
establish causal relationships or prove scientific laws.

The implementation is dependency-free and does not alter Agent Brain, NPC
Brain, or their runtime interfaces.

## Minimal discovery example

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

## Discriminating experiment selection

After fitting at least two competing models for the same target and input
variables, provide candidate input rows that represent measurements you could
actually make:

```python
from burhan.experiment import select_discriminating_experiment

recommendation = select_discriminating_experiment(
    models=[linear_model, quadratic_model],
    candidate_rows=[{"distance": 1.0}, {"distance": 5.0}, {"distance": 10.0}],
)
print(recommendation.candidate)
print(recommendation.predictions)
print(recommendation.disagreement_variance)
```

The selected row maximizes the population variance of model predictions.
This is a simple model-disagreement heuristic, not a full Bayesian
optimal-design method. Feasibility, safety, measurement cost, and domain
constraints remain the caller's responsibility. The output is a proposed
measurement location, not an instruction to perform a physical intervention.

## What it does

- Builds polynomial candidate terms from explicitly supplied numeric variables.
- Selects a compact subset using a training-only information criterion.
- Fits coefficients with a standard-library least-squares solver.
- Evaluates the selected relation on rows not used for fitting.
- Returns the expression, coefficients, train/test errors, baseline error,
  held-out R², and a thresholded validation flag.
- Provides prediction methods for new observations.
- Ranks candidate measurements by disagreement across supplied models, with
  deterministic tie-breaking and input validation.

## Scientific limits

This is a bounded research baseline, not a universal law-discovery system.
It only searches polynomial expressions in the supplied variables. It does not
discover arbitrary functions, establish causality from observational data,
prove a law, infer hidden variables, or guarantee extrapolation outside the
observed domain. A high held-out score is evidence of predictive fit on that
partition—not proof of a scientific law.

Model disagreement can identify where hypotheses make different predictions;
it cannot determine which hypothesis is true without reliable new evidence.
The next research gates are noisy-data robustness, adversarial train/test
splits, uncertainty intervals, causal intervention support where appropriate,
and comparisons against established symbolic-regression and optimal-design
baselines.
