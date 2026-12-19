# CIM Negative-Control Protocol (frozen)

## Question
Does the CIM pipeline report predictive signal when the next-step event is
constructed to be statistically independent of every available observation?

## Data-generating process
- Three-node observed state follows a bounded linear stochastic process.
- Next-step event indicators are independent Bernoulli draws at rate 0.04.
- Observation/state generation and event generation use separate deterministic
  PRNG streams. Event labels are never inputs to observations, resets, or state.
- The target aligned with features at time t is the independent event at t+1.
- No future observations or event labels enter feature construction.

## Evaluation
- Frozen CIM feature construction; no equation or parameter changes.
- Comparators: threshold autoregression and MLP, plus constant-prevalence score.
- Training episodes: seeds 0–119. Held-out episodes: seeds 10000–10119.
- 180 time steps per episode; next-step horizon only.
- Average Precision (AP) is primary. Report held-out prevalence and all model AP.
- Paired episode bootstrap (500 resamples) compares each model's AP with the
  constant-prevalence baseline, preserving temporal dependence within episodes.

## Acceptance interpretation
This is a negative control, not a leaderboard. AP should be near held-out
prevalence and paired intervals should not support positive predictive lift.
A material lift triggers an investigation of leakage, generator coupling,
feature alignment, and implementation before any scientific interpretation.
Do not tune CIM to outperform this control. The CIM equation remains frozen.

## Limits
Synthetic independence is a software/evaluation control, not proof that all
real-world confounding or leakage has been eliminated. Results do not establish
causality, universal predictive performance, or real-world validity.
