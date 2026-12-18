# Week 5 Truth Verifier Evaluation Protocol

Status: pre-registered synthetic discrimination experiment.
Frozen generator seed: `20261218`.
No seed changes are permitted after inspecting verifier outcomes.

## Scope and claims

This experiment measures discrimination on synthetic, controlled evidence. It is
not production accuracy, proof of objective truth, hardware validation, or a
comparison against an LLM.

There are two independent cohorts per domain:

- `balanced_50_50`: 100 cases, 50 TRUE and 50 FALSE. Primary discrimination test.
- `prevalence_70_30`: 100 cases, 70 TRUE and 30 FALSE. Supplemental prevalence
  sensitivity cohort; it does not replace the balanced primary cohort.

Total: 600 cases (3 domains × 2 cohorts × 100). Robot cases contain exactly 20
conflict cases in each cohort. Conflicting evidence is expected to produce
UNKNOWN; there is no majority vote.

## Frozen generator pseudocode

```text
rng = Random(20261218)
for domain in [npc, agent, robot]:
  for cohort in [balanced_50_50, prevalence_70_30]:
    labels = shuffle([TRUE*50, FALSE*50] or [TRUE*70, FALSE*30])
    if domain == robot:
      conflict_indices = sample_without_replacement(0..99, 20)
    for index, ground_truth in enumerate(labels):
      confidence = choice([.68, .72, .78, .82, .88, .94])
      construct claim from domain template
      construct evidence that supports claim iff ground_truth == TRUE
      if domain == robot and index in conflict_indices:
        make second sensor contradict first sensor
      append case with ground_truth, claim, and raw observations
shuffle is deterministic under the frozen RNG stream
serialize cases to canonical sorted-key JSONL
hash exact JSONL bytes with SHA-256
only then invoke verifier; never pass ground_truth into verifier
```

The full implementation is `sentience/truth/evaluation/week5.py`. The generator
uses deterministic templates, seeded label shuffling, seeded confidence
selection, and seeded robot-conflict selection. Ground-truth labels are stored
in the case dataset, but the verifier receives only Claim and EvidenceBundle.

## Threshold semantics

The current adapters interpret `declared_confidence` as a minimum evidence
confidence floor. They do not produce a calibrated probability that the claim
is TRUE or FALSE. Therefore the sensitivity sweep is over evidence-confidence
floors `0.65`, `0.75`, and `0.85`, not paired TRUE/FALSE probability cutoffs.
This is an evaluation-only instance override; shared contracts and production
defaults remain unchanged.

## Metrics and denominators

- Coverage = (TP + FP + TN + FN) / all cases.
- Precision on decided = (TP + TN) / (TP + FP + TN + FN). This is accuracy
  conditional on a non-UNKNOWN decision, not positive predictive value.
- TPR = TP / all ground-truth TRUE cases.
- FNR = FN / all ground-truth TRUE cases.
- FPR = FP / all ground-truth FALSE cases. UNKNOWN negatives remain in this
  denominator so abstention cannot silently improve FPR.
- TNR = TN / all ground-truth FALSE cases.
- UNKNOWN positive/negative rates are reported separately.

## Predeclared acceptance gates

Apply gates to each domain in the balanced primary cohort at the 0.75 evidence
confidence floor:

- Coverage >= 60%.
- Precision on decided >= 80%.
- FPR <= 10%.

All three gates must pass in every domain. The 70/30 cohort is reported
separately and is not substituted into the primary acceptance decision.

For Week 6 threshold selection, consider only the three predeclared floors.
Select the floor with the highest mean balanced-cohort coverage among those
meeting all three gates in all three domains. If none qualifies, do not name a
recommended threshold; review the verifier/evidence contract before Week 6.

## Artifacts and independent review

The run writes:

- `week5_cases.jsonl`: all 600 input cases, including ground-truth labels.
- `week5_results.jsonl`: one row per case per threshold, including each verdict.
- `week5_metrics.json`: per-domain, per-cohort, per-threshold metrics and gates.
- `coverage_precision.svg`: aggregate balanced-cohort sensitivity plot.
- `dataset_sha256.txt`: SHA-256 of the exact case JSONL bytes.

An independent reviewer should blindly label a sample of 30 cases before seeing
the verifier outputs. This review has **not** been performed by this protocol
or the automated CI; it must be reported as pending unless an independent
reviewer actually completes it. The synthetic generator's labels are controlled
reference labels, not independent real-world truth.

## Publication wording

Report only: "On 300 synthetic balanced cases (100 per domain), the verifier
achieved X% precision on decided cases at Y% coverage, with FPR Z%, under the
specified synthetic generator and evidence-confidence floor." Report the
supplemental 70/30 results separately. Do not claim production truth accuracy,
robot hardware readiness, or superiority to LLMs.
