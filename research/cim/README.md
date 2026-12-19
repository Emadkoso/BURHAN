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

## Additional exploratory baselines
- `python research/cim/var_reset.py`: recursive VAR with reset-memory input; future memory uses predicted resets and observations, not future truth. Its soft-reset recursion differs from observed hard resets.
- `python research/cim/nonlinear_baselines.py`: direct horizon thresholded lag-free autoregression and a small MLP, using observed current inputs and reset memory. MLP requires NumPy. These are fixed, untuned exploratory baselines, not an exhaustive model search.
- `python research/cim/paired_bootstrap.py`: paired episode bootstrap percentile intervals for CIM+Reset minus each nonlinear baseline's AP, conditional on fitted models. Resamples whole test episodes, not individual overlapping windows. Does not include training uncertainty or VAR comparisons. Ten test episodes are a small sample; intervals are exploratory, not independent replication. Requires NumPy.

## Observed CI results (exploratory, not a final verdict)
[Run 50444646609](https://github.com/Emadkoso/BURHAN/actions/runs/50444646609), Python 3.9 and 3.12 successful.
AP at horizons 1/5/10: CIM+Reset 0.2284/0.6385/0.8735; threshold baseline 0.2284/0.6414/0.8680; MLP 0.2365/0.6470/0.8784.
Paired episode bootstrap (500 resamples, fixed fitted models): CIM+Reset minus MLP AP: -0.00814 [-0.01824,-0.00014], -0.00848 [-0.01515,0.00247], -0.00491 [-0.01230,0.00218].
CIM+Reset minus threshold baseline: 0 [0,0], -0.00287 [-0.00866,0.00662], 0.00550 [-0.00070,0.01019].
The threshold baseline is a direct horizon model with current observation and reset-memory features, not a true lagged autoregression. MLP is likewise direct, not recursive. These are not a fully matched model search. Ten test episodes, fixed hyperparameters, no training uncertainty, no multiplicity correction, no real data. Do not infer general superiority. The one-step MLP difference is nominal and exploratory.
Next: predeclare a true lagged threshold AR, matched memory and tuning budgets; expand independent test episodes and bootstrap all comparisons, including VAR; reserve real data for external validation.

## Prospective 40-episode results
[CI run 50446019645](https://github.com/Emadkoso/BURHAN/actions/runs/50446019645), Python 3.9 log.
Protocol: PROTOCOL_V02.md. New seeds 1000..1039, same synthetic generator.
AP (CIM / threshold / MLP):
- h=1: 0.209697 / 0.209731 / 0.214050
- h=5: 0.661558 / 0.662164 / 0.665026
- h=10: 0.902211 / 0.901251 / 0.901575

CIM minus threshold, 95% paired episode bootstrap CI:
h=1 -0.000034 [-0.000443, 0.000346];
h=5 -0.000606 [-0.006799, 0.005314];
h=10 +0.000961 [-0.002612, 0.004317].
CIM minus MLP:
h=1 -0.004353 [-0.010460, 0.001076];
h=5 -0.003468 [-0.012119, 0.003754];
h=10 +0.000637 [-0.004650, 0.006303].
All 500 resamples valid. All intervals include zero; no demonstrated
superiority or equivalence. CIM has lower MSE than threshold at all horizons,
but MLP has slightly lower MSE at h=10. These are score errors, not necessarily
probability calibration. CIM includes additional recurrent state; fixed
training, one generator, no training uncertainty or multiplicity adjustment.
No causal discovery or real-world validation claim. Do not tune v0.2 on this
holdout; future CIM-R needs a new holdout and predeclared success criteria.


## Rare-event delayed-cascade stress test

Run `python research/cim/rare_long.py` from the repository root.
This is a separate generator: an observable noisy precursor occurs at a
predeclared low rate, the corresponding latent load impulse is applied one
step later, and load can propagate to a downstream node with one-step delay.
The frozen CIM equation and parameters are not changed.

The workflow reports the observed positive-label prevalence separately at
horizons 15, 20, 30, and 50. Regression tests require prevalence to remain
between 1% and 30% on a fixed 100-episode audit sample, preventing a nominal
"rare-event" test from silently becoming an all-positive classification
problem. These bounds are generator sanity checks, not performance targets.
A passing run validates execution and non-degenerate labels only; it does not
establish CIM superiority, calibration, or real-world early-warning ability.
