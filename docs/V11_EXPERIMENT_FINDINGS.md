# V11 — Evidence Report: Conflicting Sign Claims

**Status:** Diagnostic report for the open benchmark PR; not a release claim.  
**Scenario:** Dynamic Facility 19×19, seed 0 for the retained tick trace; 40-seed aggregate where explicitly stated.

## Executive finding

The V11 comparison does **not** establish that SENTIENCE is slower or faster than A* Belief-only in general. The two agents handle unverified sign claims differently, and the baseline's 30-step result is contingent on the order in which visible signs are processed.

- **SENTIENCE Full:** 100% completion in the recorded 40-seed experiment; mean 99.9 steps. The seed-0 trace completed in 102 steps. It maintained a cautious evidence policy: the honest source remained at its initial trust value of 0.35 in that trace, while contradictory evidence reduced the liar's trust.
- **A* Belief-only:** 100% completion in the recorded 40-seed experiment; mean 30.0 steps. It has no source-trust mechanism. It stores the last visible goal-sign claim directly as its target. In seed 0, the honest sign happens to be processed last, so its claimed coordinate is selected.
- **Interpretation:** A*'s short route is not evidence of source verification. It is an order-sensitive outcome in this particular scenario. If the visible-sign iteration order were reversed, the baseline would instead retain the liar's coordinate. That counterfactual must be tested separately before claiming the exact resulting failure path.

## What the implementation does

In `AStarBeliefOnlyAgent.step()`, every visible goal sign overwrites `naive_claimed_goal`. The agent stores no corresponding source identity or source trust score. The current observation traversal iterates by increasing x and then y; in seed 0 the liar at (3,2) is processed before the honest sign at (3,5). Therefore the latter overwrites the former and sets the destination to (16,16).

This is unverified claim adoption, not calibrated trust. The baseline does not possess a `SourceTrust` value; its source trust is **not implemented**, rather than zero or one.

## Metric quarantine

**Do not publish or compare `false_trust_rate` for A* Belief-only versus SENTIENCE.**

The current metric implementation assigns every sign source to the baseline's `trusted_sources` set, without checking which claim the baseline adopted, whether it used that claim, or whether it was observed. SENTIENCE's value is calculated from its actual evidence trust scores. These are different operational definitions, so the cross-agent comparison is asymmetric and invalid.

The existing raw metric may remain in historical machine-generated JSON until the metric is redesigned, but it is quarantined from this report, product claims, and cross-system conclusions. No metric fix is included in this change.

## Results that may be stated

| System | Completion | Steps | Evidence / qualification |
|---|---:|---:|---|
| SENTIENCE Full | 100% | 99.9 mean over 40 seeds; 102 in seed 0 | Recorded V11 run; evidence-aware claim handling |
| A* Belief-only | 100% | 30.0 mean over 40 seeds | Recorded V11 run; adopts last visible sign claim without source verification |

These figures describe this benchmark only. They do not establish general speed, quality, or superiority. The A* seed-0 trace artifact added by this change is the required independent CI record of its tick-by-tick behavior, visible claim order, last claim source, selected target, direct goal observations, and explicit absence of source-trust state. Until that CI run completes and its artifact is inspected, the exact 30-tick seed-0 trace should be treated as **pending independent CI confirmation**.

## Scope boundary

This change adds diagnostic instrumentation and documentation only. It does not alter agent decision logic, source trust, energy/cache policy, scenario layout, seed count, scoring, or engine behavior. It does not repair `false_trust_rate`. It does not establish that 102 steps are an unavoidable cost of caution, nor that a particular future cache/trust change will reduce steps without sacrificing safety.
