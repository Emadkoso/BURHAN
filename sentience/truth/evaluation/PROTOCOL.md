# Week 5 Truth Verifier Evaluation Protocol

Status: pre-registered synthetic discrimination experiment.
Frozen generator seed: `20261218`. Do not change after inspecting outcomes.

## Scope and sample sizes

Primary cohort per domain: 400 balanced cases (200 TRUE, 200 FALSE).
Supplemental prevalence cohort per domain: 100 cases (70 TRUE, 30 FALSE).
Three domains (NPC, Agent, Robot): 1,500 cases total.

The balanced cohort is a synthetic discrimination test, not a production
prevalence estimate. The 70/30 cohort is an illustrative prevalence-sensitivity
cohort, not a claim that all production environments have that distribution.

Robot conflict cases: exactly 20% in each cohort (80/400 primary; 20/100
supplemental). Adapter-contract errors are deliberately injected in 5% of
cases per domain/cohort to measure fail-closed handling. These are controlled
synthetic challenges, not naturally sampled error rates.

## Frozen generator pseudocode

```text
rng = Random(20261218)
for domain in [npc, agent, robot]:
  for cohort in [balanced_50_50, prevalence_70_30]:
    n = 400 if balanced else 100
    labels = shuffle([TRUE*200, FALSE*200] or [TRUE*70, FALSE*30])
    adapter_error_indices = sample_without_replacement(range(n), 5% of n)
    if domain == robot:
      conflict_indices = sample_without_replacement(range(n), 20% of n)
    for index, ground_truth in enumerate(labels):
      confidence = seeded_choice([0.65, 0.68, 0.75, 0.78, 0.80, 0.82, 0.84, 0.85, 0.86, 0.88, 0.90, 0.91, 0.92, 0.93, 0.94, 0.95, 0.96, 0.97, 0.98, 0.99])
      construct claim from fixed domain template
      construct supporting/contradicting evidence from ground_truth
      if adapter_error: deliberately use incompatible observation contract
      if robot conflict: make second normalized cell reading disagree
      append case with ground_truth, claim, evidence, and diagnostic flags
serialize sorted-key JSONL, compute SHA-256, then invoke verifier
never pass ground_truth or diagnostic flags to verifier
```

Full implementation: `sentience/truth/evaluation/week5.py`.
The frozen seed and generator code determine every case. Ground truth is
derived from deterministic construction rules and is never passed to verifier.

## Threshold semantics and tradeoff

The adapters interpret `declared_confidence` as a minimum evidence-confidence
floor, not a calibrated probability that the claim is TRUE or FALSE. Sensitivity
floors are 0.65, 0.75, and 0.85. The frozen confidence pool is 0.65, 0.68, 0.75, 0.78, 0.80, 0.82, 0.84, 0.85, 0.86, 0.88, 0.90, 0.91, 0.92, 0.93, 0.94, 0.95, 0.96, 0.97, 0.98, and 0.99. Confidence values include the exact floors so
boundary behavior is observable. No paired probability thresholds are implied.

Week 6 selection rule: among floors that pass all three per-domain point-estimate
gates, select the floor with the highest mean balanced-cohort Coverage. This
explicitly prioritizes usability/coverage subject to precision and false-accept
constraints; it does not select the most conservative floor by default.
A more conservative floor may reduce false accepts but can reduce Coverage.
If no floor qualifies, no threshold is recommended.

## Metrics and uncertainty

Report Coverage, Precision on decided (correct TRUE/FALSE decisions divided by
all decided cases), TPR, FNR, FPR, TNR, UNKNOWN rates, and two-sided 95% Wilson
score intervals for every reported binomial proportion.

FPR denominator includes all ground-truth FALSE cases, including UNKNOWN
outcomes, so abstention cannot silently improve FPR. TPR/FNR denominators
include all ground-truth TRUE cases. Coverage denominator is all cases.
Precision-on-decided denominator is the number of non-UNKNOWN decisions.

Predeclared point-estimate gates on the balanced cohort at floor 0.75, for
each domain independently:
- Coverage >= 60%.
- Precision on decided >= 80%.
- FPR <= 10%.

Point-estimate gate passage is descriptive only. A separate confidence-bound
assessment requires Wilson lower bounds for Coverage and Precision to clear
their minimums, and the Wilson upper bound for FPR to be at or below 10%.
The sample may pass point-estimate gates while failing this stronger criterion.
Both outcomes must be reported; do not conflate them. The experiment does not
claim 95% confidence unless the relevant interval bound clears the target.

## Failure taxonomy

Per-case results include diagnostic tags:
- `weak_evidence`: UNKNOWN with evidence below the tested confidence floor.
- `missed_contradiction`: Robot conflict case receiving a determinate verdict.
- `adapter_error`: deliberately injected domain-incompatible observation.
- `threshold_boundary`: at least one observation confidence equals the tested floor.
- `unknown_correct`: abstention on conflict, weak-evidence, or adapter-error case.
  This is an appropriate abstention category, not TRUE/FALSE accuracy.

Taxonomy tags can coexist. Counts are reported by domain, cohort, and threshold.
These tags explain synthetic outcomes; they do not prove root cause in real use.

## Artifacts and independent review

- `week5_cases.jsonl`: all 1,500 input cases and controlled labels.
- `week5_results.jsonl`: every case at every threshold, verdict and taxonomy.
- `week5_metrics.json`: metrics, Wilson intervals, gates, taxonomy counts.
- `coverage_precision.svg`: aggregate balanced-cohort sensitivity plot.
- `dataset_sha256.txt`: SHA-256 of exact case JSONL bytes.

An independent reviewer should blindly label 30 cases before seeing verifier
outputs. This review has not been performed; report it as pending until done.
Synthetic labels are controlled reference labels, not independent real-world
truth.

## Publication wording

Report: "On 1,200 synthetic balanced cases (400 per domain), Truth Verifier
achieved X% Precision on decided at Y% Coverage, with FPR Z% (95% Wilson
intervals reported), under the specified synthetic generator and evidence
confidence floor." Report the 300-case 70/30 cohort separately. Do not claim
production truth accuracy, hardware readiness, or superiority to LLMs.
