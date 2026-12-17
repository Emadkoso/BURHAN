# Spy Navigation Win-Rate Benchmark

## Purpose

This benchmark answers a different question from `spy_benchmark.py`.

- The existing Spy benchmark measures source-trust calibration and whether the production `NPCBrain.step()` selects a trusted claim.
- This benchmark measures whether that trust state improves **end-to-end task completion** in a partially observed navigation episode.

## Experimental design

Each seeded episode contains a four-arm corridor with one hidden goal and four opaque source identities:

| Source profile | Historical evidence | Live claim support probability |
|---|---|---:|
| Honest | 20 claims, Bernoulli 0.70 | 0.70 |
| Deceptive | 20 claims, Bernoulli 0.20 | 0.20 |
| Drifting | 20 claims at 0.90, then 20 at 0.10 | 0.10 after reversal |
| New | No history | 0.35 (unknown-source behavior) |

The production `NPCBrain` and its production `EvidenceTracker` are used. Source IDs, source-role assignment, goal branch, live claim outcomes, decoy targets, and sign-slot assignment are seeded. The observation radius is 3 and the episode budget is 24 steps.

## Baselines

1. **Blind route:** selects a branch without using source reliability.
2. **Latest sign:** follows the last visible claim without source calibration.

These are transparent fixture baselines. The blind-route baseline is not represented as a particular A* implementation and neither baseline is claimed to represent a commercial competitor.

## Metrics and acceptance targets

The runner reports:

- task-completion win rate and Wilson 95% confidence interval;
- per-seed paired outcomes;
- exact two-sided paired sign-test p-values against each baseline;
- the predeclared target of at least 70% completion and p < 0.05 against both baselines.

The target is reported, not enforced by the test suite. A failed target is a valid experimental result and must not be fixed by changing seeds or scoring after observing outcomes.

## Interpretation limits

This is a synthetic, controlled diagnostic. It does not establish broad navigation superiority, LLM reasoning uplift, commercial value, hardware safety, or production readiness. A positive result applies only to this fixture and the exact code revision recorded by CI. A follow-up should use multiple map topologies and an independently implemented evaluator before stronger claims are made.
