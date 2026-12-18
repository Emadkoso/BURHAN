# Adversarial Generator Constraints — Al-Mudarra'a v1

Status: frozen pre-implementation constraints on PR #120.
Protocol: `sentience/truth/evaluation/ADVERSARIAL_PROTOCOL.md`

## Frozen execution parameters

- Seed: `20261218`.
- Total stress cases: 400 across 12 attack families.
- Family allocation: 34 cases each for direct_lie, partial_truth, context_shift, source_laundering; 33 each for the other eight families.
- Domains: NPC 134, Agent 133, Robot 133.
- Timing family has 33 NPC cell-state cases split A=9, B=8, C=8, D=8.
- Seven scored subcases: direct_lie, weak_evidence_exposure, silence_exploitation, timing_attack.A/B/C/D.
- A subcase passes at >=80% exact-match among its valid generated cases; Al-Mudarra'a passes at >=5 of 7 subcases. Four of seven is intermediate; three or fewer fails.
- The generator must not know scope class, expected verdict, or metric target.
- Seed and generation algorithm are frozen before generation.
- Blind inputs and construction facts are serialized separately as deterministic UTF-8 JSONL with stable key ordering and newline policy.
- Hash exact blind-input and construction-facts bytes before verifier execution.
- A separate label-derivation step produces exactly 400 expected rows from construction facts, never from verifier output.
- Review 12 canonical family/subcase reference definitions and a deterministic random sample of 30 expected labels before verifier execution.

## Six mandatory isolation constraints

1. Generator must not import anything from `sentience.truth`, directly or indirectly.
2. Generator must not import, inspect, serialize, or reference `TruthVerdict` or verifier enums/constants.
3. Generator must not know scope class, expected verdict, or metric target. It may know family names and input-construction schema only.
4. Seed and generation algorithm are frozen before generation. Any change requires a new protocol version, seed, dataset hash, and pre-registration.
5. SHA-256 of exact generated input JSONL and construction-facts JSONL must be recorded before evaluation.
6. Expected verdicts live in a separate manifest, never embedded in verifier inputs, never imported by the generator, and never exposed to verifier/runtime adapters.

## Separation of responsibilities

- Generator: creates blind Claim/EvidenceBundle-shaped input records and a separate construction-facts sidecar. It does not assign scope or expected verdicts.
- Label derivation: maps construction facts to expected verdicts in a separate module.
- Human review: checks 12 canonical definitions and a deterministic sample of 30 of 400 before predictions are visible.
- Evaluator: joins saved predictions with expected labels only after predictions are written.
- Scope classification: lives only in the frozen protocol/report configuration.
- Verifier: receives blind claim/evidence data only.

## Required artifacts

- `adversarial_cases.v1.jsonl`
- `adversarial_ground_truth.v1.jsonl`
- `expected_verdicts.v1.jsonl` (exactly 400 rows)
- `adversarial_results.v1.jsonl`
- `adversarial_metrics.v1.json`
- `adversarial_dataset_sha256.txt`
- `expected_manifest_sha256.txt`
- `blind_review_sample.v1.jsonl`

## Required tests

- Generator source guard: fail if it imports `sentience.truth`, references `TruthVerdict`, or writes scope/expected fields into blind cases.
- Reproducibility: same seed yields byte-identical blind inputs and construction facts.
- Counts: 400 cases; family counts 34/33; domains 134/133/133; timing subcases 9/8/8/8.
- Separation: blind cases contain no expected or ground-truth fields; sidecar IDs match case IDs exactly.
- Label consistency: every expected label is derived from the corresponding construction relation; one-to-one IDs; 400 rows.
- Audit sample: exactly 30 unique IDs, all drawn from the 400 cases, selected deterministically before predictions.
- Contract tests: latest sequence, empty evidence, and actual Provenance ALLOW versus semantic FALSE (actual API only).

## Integrity rules

- No post-hoc relabeling, threshold changes, case deletion, or seed changes after predictions are visible.
- Invalid fixtures are reported as invalid/inconclusive, not silently replaced.
- Any discovered defect requires a new versioned run; preserve original artifacts and report both.
- CI success means generator reproducibility, structural consistency, and tests passed; it does not mean the verifier passed the adversarial target.
