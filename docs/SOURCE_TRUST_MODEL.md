# Source Trust Model — Normative Specification

This document freezes the source-trust equations implemented by `EvidenceTracker`.
It distinguishes the Beta posterior from the confidence-adjusted score exposed to
callers. They are different quantities and must not be reported interchangeably.

## 1. Initial state

For each source, the global Beta state starts at:

- `alpha = 1.0`
- `beta = 2.86`
- `n_obs = 0`
- unknown-source compatibility trust: `0.35`

Each claim domain (hazard, goal, key, door, or the normalized `other` domain)
has an independent state with the same prior. An unseen source or unseen domain
returns the compatibility value `0.35`.

## 2. Per-observation update

The temporal decay is fixed at `lambda = 0.85`. Apply it once for every
verified outcome, before adding the current outcome:

```text
alpha <- 0.85 * alpha + (1 if supported else 0)
beta  <- 0.85 * beta  + (1 if contradicted else 0)
n_obs <- n_obs + 1
```

A supported observation increments alpha; a contradicted observation increments
beta. Global evidence and domain evidence are updated independently from the same
verified outcome.

## 3. Posterior versus effective trust

The Beta posterior mean is:

```text
posterior = alpha / (alpha + beta)
```

Confidence is:

```text
confidence = n_obs / (n_obs + 5)
```

The externally exposed effective trust score is:

```text
effective_trust =
    posterior * confidence
    + 0.35 * (1 - confidence)
```

Therefore, the posterior is the evidence-weighted estimate, while effective
trust shrinks low-sample estimates toward the compatibility default. The
`SourceTrust.trust_score` field and `EvidenceTracker.get_trust` expose the
effective score, not the raw posterior.

### Exact one-contradiction fixture

Starting from the prior, one contradiction must produce:

| Quantity | Expected value |
|---|---:|
| alpha | 0.85 |
| beta | 3.431 |
| n_obs | 1 |
| posterior | 0.19855174024760572 |
| confidence | 1/6 |
| effective trust | 0.32475862337460095 (rounded in tests) |

The posterior being approximately `0.19855` and effective trust being
approximately `0.32476` are not conflicting results; they are different
stages of the specified calculation.

## 4. Domain isolation and drift response

Trust is domain-specific. Evidence in one domain must not alter another
domain's Beta state or effective trust.

For a domain, track the maximum historical posterior observed in that domain
and the current consecutive-contradiction count. A supported outcome resets
the consecutive-contradiction count to zero.

A drift reset occurs only when both conditions hold:

1. At least five consecutive verified contradictions have occurred.
2. The domain's historical posterior peak is strictly greater than `0.60`.

On reset, change only that domain's Beta state to:

- `alpha = 0.1`
- `beta = 5.0`

Retain the cumulative `n_obs`; reset the contradiction streak to zero; reset
the peak tracker to the compatibility baseline `0.35`; and increment the
domain's drift-event count. Other domains and the global Beta state are not
reset.

## 5. Decision threshold

The default threshold used by `BeliefStore.get_trusted_claims` remains
`0.45`. This threshold is applied to effective trust, not the raw Beta
posterior. It is not to be lowered merely to make an adversarial fixture pass.

## 6. Acceptance invariants

Tests must preserve all of the following:

- Exact arithmetic for the one-contradiction fixture above.
- Unknown-source and unseen-domain fallback of `0.35`.
- Independent domain evidence.
- Five consecutive contradictions after a posterior peak above `0.60`
  trigger a domain-local reset.
- A support event breaks the contradiction streak.
- Three consecutive contradictions do not trigger drift.
- Drift reset retains cumulative observation count.
- Four verified supports after reset can restore effective trust above
  `0.45` in the deterministic recovery fixture.

No claim is made here that five arbitrary or non-consecutive negative reports
must trigger a reset. The trigger is explicitly consecutive and domain-local.
