# CEI Phase 3 — Prediction & Hypothesis Testing

## Scope
This additive phase introduces deterministic evaluation for predictions registered
before outcomes are observed. It does not modify the BURHAN kernel, memory, causal
links, hypothesis status, or execution runtime.

## Contracts
- PredictionRegistration binds a prediction ID to a hypothesis, proposition,
  predicted event, probability, scope, preregistration timestamp, deadline,
  criteria, and optional evidence references.
- PredictionObservation records the binary outcome, timestamp, scope, and
  mandatory evidence references.
- PredictionEvaluation records CONFIRMED / NOT_OBSERVED and the Brier score.
- CalibrationReport aggregates distinct evaluated predictions.

Timestamps must be normalized UTC strings ending in Z. Lexicographic ordering is
used only for this normalized representation. The caller is responsible for
trustworthy timestamp capture and immutable persistence; this module does not
provide a database or cryptographic timestamp service.

## Scoring
For binary outcome y and forecast probability p, Brier score = (p - y)^2.
The aggregate report includes mean Brier score, observed frequency, mean forecast
probability, and absolute aggregate calibration gap. Empty samples return null
metrics, not zero. A configurable minimum sample size is surfaced as a notice;
meeting it does not establish statistical significance or transportability.

## Epistemic boundaries
- Predictions must be registered before observation and before the deadline.
- Mismatched IDs/scopes, missing evidence, out-of-window observations, and
  duplicate prediction evaluations are rejected.
- Negative outcomes remain first-class records.
- Calibration is descriptive and scope-dependent.
- Scores do not prove a hypothesis or causal claim.
- No automatic promotion, rejection, or mutation of Hypothesis,
  KnowledgeStateUnit, or CausalLink occurs.
- No experiments are launched and no external APIs are called.
- Explicit approval and independent verification remain required for future
  learning updates or execution actions.

## Acceptance
Run: python -m unittest discover -s tests/cei -v
