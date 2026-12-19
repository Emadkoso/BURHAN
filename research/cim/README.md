# CIM — Cascading Imbalance Model (experimental reconstruction)

This is a new, minimal reference reconstruction, not a recovery of the original pilot code or a validated scientific law. No empirical superiority is claimed.

## Dynamics
p[t+1] = soft_threshold((alpha I + beta W) p[t] + gamma b[t] + q[t], threshold).
W[i][j] is the signed influence from j to i. Updates are synchronous. p represents signed local deviations; normalization and physical interpretation must be specified per dataset. b and q are supplied inputs, not inferred causes.

The infinity norm of alpha I + beta W below one is a sufficient contraction condition for fixed inputs and threshold, not a necessary condition or a proof for time-varying feedback. The spectral radius alone is not a general nonlinear stability guarantee.

ResetMemory is an optional scalar accumulator with an externally observed reset. It is not a learned damage state. Reset availability and timing must be declared; no future failure labels may be used as inputs.

## Reproduce unit tests
From repository root: python -m unittest discover -s research/cim -p 'test_*.py'

## Open research gates
1. Recover the original pilot generator and Oracle calculation; otherwise mark the original results unverified.
2. Use a generator structurally different from the fitted model; hide latent damage and future failures.
3. Compare multi-node CIM with and without reset memory against lagged regularized VAR using identical observations, splits and horizons.
4. Predeclare seeds, metrics (RMSE and failure average precision), tuning budget and uncertainty intervals. Split by independent episodes; avoid leakage.
5. Evaluate identifiability, signed normalization, delays, hidden confounders and real-data transfer. Prediction is not causal identification.

Conceptual inspiration is not empirical proof; no religious text is claimed to specify this equation.

## Exploratory benchmark
Run `python research/cim/benchmark.py` from the repository root.
The script compares fixed CIM features, CIM plus observed reset memory,
and a four-lag L1-regularized linear classifier score using squared loss.
It reports average precision and mean squared score error on disjoint
synthetic episodes at horizons 1, 5, 10. Scores are not probabilities.
This is not yet a fitted VAR-Lasso comparison, nor a blind preregistered
study: the generator is visible, hyperparameters are fixed, and reset
events are assumed observable at the current time. No uncertainty
intervals or real-data validation are included. Results must not be
interpreted as evidence of causal discovery or general superiority.
