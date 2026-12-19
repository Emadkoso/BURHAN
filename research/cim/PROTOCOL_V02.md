# CIM v0.2: prospective evaluation protocol

Status: exploratory, fixed-design synthetic replication; not blinded, not real-world validation.
Freeze the existing core.py equation and parameters; do not change prior results.
CIM-R is a separate future hypothesis, not a replacement. No CIM-R equation is
selected or evaluated by this protocol.

## Design fixed before running
- Generator: existing synthetic.py, 3 nodes, 150 steps per episode.
- Train seeds 0..19; test seeds 1000..1039 (40 new episodes).
- Horizons 1, 5, 10; labels are any failure strictly in the next h steps.
- Exclude first three rows and incomplete horizon tails; no future observations.
- All models receive the same four observed time steps, reset flags and
  current reset accumulator. CIM additionally receives its fixed recurrent
  state, derived only from past/current observations; report this asymmetry.
- Compare CIM-augmented linear score against lagged threshold AR and MLP.
  Thresholds and standardization are fit on training data only.
- Fixed training: existing Lasso penalty 0.01, 60 iterations; threshold
  hinges at training medians; existing MLP 16 hidden units, 40 epochs,
  seed 42. No hyperparameter search or test-set selection. Equal data and
  no tuning budget, NOT equal parameter count or compute.
- Primary metric pooled average precision (AP); secondary mean squared
  score error (scores are not necessarily probabilities).
- Paired episode bootstrap, 500 draws, seed 20261219, percentile 95% CI
  for CIM minus each baseline. Conditional on fitted models; no correction
  for multiple comparisons. Report all horizons, failures and undefined AP.
- No superiority claim based on a single interval. No changes to the
  equation based on these test results; any later tuning needs a new holdout.
- Independent implementation, alternative generators, training uncertainty,
  equal-compute tuning and real-data validation remain open.
