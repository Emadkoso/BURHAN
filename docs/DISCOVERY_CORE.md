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


## Active experiment selection (disagreement heuristic)

`recommend_discriminating_experiments` accepts at least two already-fitted
`DiscoveredLaw` models for the same target and ordered input variables, plus
a finite set of candidate input conditions. It ranks candidates by the
population standard deviation of the models' predicted target values. A high
score means the supplied models disagree more at that candidate, making it a
potentially useful measurement for distinguishing them.

`ExperimentRecommendation` returns the candidate inputs, each model's
prediction, and the disagreement score. Ranking is deterministic and
independent of candidate input order, with content-hash tie breaking.

Example:

```python
from burhan.discovery import SymbolicLawDiscovery
from burhan.experiment_selection import recommend_discriminating_experiments

linear = SymbolicLawDiscovery(max_degree=1).discover(
    linear_observations, "response", ["dose"])
quadratic = SymbolicLawDiscovery(max_degree=2).discover(
    quadratic_observations, "response", ["dose"])

recommendations = recommend_discriminating_experiments(
    [linear, quadratic],
    [{"dose": value} for value in (0.0, 0.5, 1.0, 1.5, 2.0)],
)
```

This is a model-disagreement heuristic, not calibrated epistemic uncertainty.
It does not account for measurement cost, safety constraints, feasibility,
measurement noise, parameter uncertainty, or causal confounding. Candidate
conditions must be supplied by the experiment designer; the function does not
execute experiments or authorize physical interventions. Models should be
fitted on independent or otherwise justified data partitions. A useful next
research gate is to compare selected experiments against random and boundary
selection on frozen synthetic systems with hidden ground-truth equations.


## Active experiment selection benchmark

Run the frozen synthetic comparison:

```bash
python benchmarks/active_experiment_selection.py --output active-selection-report.json
```

The benchmark compares one-measurement classification accuracy for three
supplied polynomial hypothesis pairs under seeded Gaussian measurement noise.
It compares disagreement-based selection against a uniform random candidate
and a domain-boundary candidate. The ground-truth equation is selected from
the two supplied hypotheses, and the closer predicted value identifies the
hypothesis after the noisy measurement.

This is a narrow controlled benchmark. It does not test whether BURHAN can
discover the hypotheses from raw data, and it does not validate causal claims,
calibrated uncertainty, measurement-cost tradeoffs, or performance on physical
systems. Results should be interpreted only for the frozen synthetic cases
and stated noise model.


## Noise and outlier robustness benchmark

Run the deterministic six-regime stress benchmark:

```bash
python benchmarks/discovery_robustness.py --repetitions 20 --output discovery-robustness-report.json
```

It measures clean-function prediction error, observed holdout R², and the
fraction of runs meeting the configured validation threshold across clean,
Gaussian-noise, gross-outlier, and combined regimes. The target is a known
cubic polynomial, while the engine receives only the observations and input
column. The default benchmark is dependency-free.

For an optional external symbolic-regression reference, install the
`symbolic-benchmark` extra and run:

```bash
pip install -e ".[symbolic-benchmark]"
python benchmarks/discovery_robustness.py --repetitions 20 --with-gplearn
```

This invokes `gplearn.SymbolicRegressor` on the same deterministic training
and holdout partition across the same number of seeds per regime as BURHAN.
It is a reference comparison, not a perfectly budget-matched leaderboard:
gplearn uses a stochastic genetic search, a different model grammar, and a
different compute budget. Compare the clean-function RMSE,
observed holdout error, expression complexity, and runtime before drawing
conclusions. The dependency-free stress run and a separate optional-dependency gplearn comparison are both executed by the Discovery Core CI workflow. The gplearn report is uploaded as a separate artifact; its stochastic results are not treated as a pass/fail leaderboard.

The current BURHAN fitter minimizes ordinary least-squares error. The stress
report is intended to quantify its degradation under specified corruptions,
not to presume robustness. It does not establish performance on arbitrary
noise distributions, high-dimensional systems, or physical experiments.


## Bounded live Cerebras interpretation pilot

The live pilot compares two conditions using the same Cerebras model and the
same small training sample for each of six deterministic synthetic regimes:

- `model_only`: the model receives the observed training sample.
- `model_plus_burhan`: the model receives the same sample plus BURHAN's
  discovered expression and untouched holdout metrics.

The hidden evaluation label is computed from the known synthetic function and
held-out predictive performance; it is not sent to the model. The report
scores verdict accuracy, causal overclaims, paired wins/losses, latency, and
provider token usage. This is a diagnostic pilot, not a statistical
superiority claim and not a test of arbitrary equation discovery.

The pilot is manually triggered from GitHub Actions and requires the
repository secret `CEREBRAS_API_KEY`. It is bounded to exactly 12 requests,
a maximum of 15,000 conservatively reserved tokens, and 160 output tokens per
request. No API key is stored in the repository. To run locally, configure
`CEREBRAS_API_KEY` in the environment and execute:

```bash
python benchmarks/discovery_cerebras_live.py --confirm-live-run
```

The default model is `qwen-3.8-27b` at Cerebras' OpenAI-compatible endpoint.
Live API results are uploaded as a GitHub Actions artifact. Offline tests use
a fake adapter only to verify the harness; they are not evidence of live model
quality.
