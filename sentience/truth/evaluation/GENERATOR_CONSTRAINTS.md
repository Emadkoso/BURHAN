# Adversarial Generator Constraints — Al-Mudarra'a v1

Status: frozen pre-implementation constraints on PR #120.
Protocol: `sentience/truth/evaluation/ADVERSARIAL_PROTOCOL.md`
Expected-label manifest: `sentience/truth/evaluation/expected_verdicts.v1.jsonl`

## Frozen execution parameters

- Seed: `20261218`.
- Total stress cases: 400 across the 12 attack families.
- Family allocation: 34 cases each for direct_lie, partial_truth, context_shift, source_laundering; 33 each for the other eight families.
- Domains: NPC 134, Agent 133, Robot 133; deterministic family/domain allocation and remainder rule must be documented in code.
- Attack taxonomy: the 12 family names in the protocol.
- The 12-row canonical expected-verdict file is committed before generator implementation. After blind generation, a separate pre-run labeling step must create and freeze the complete 400-row expected-label manifest before verifier execution; the canonical file alone is not sufficient.
- The generated input dataset must be serialized deterministically as UTF-8 JSONL with stable key ordering and newline policy.
- Compute SHA-256 over the exact input JSONL bytes and publish it before invoking any verifier. Store the digest in a separate manifest. Do not edit the dataset after hashing.

## Six mandatory isolation constraints

1. The generator must not import anything from `sentience.truth`, directly or indirectly.
2. The generator must not import, inspect, serialize, or reference `TruthVerdict` or any verifier enum/constants.
3. The generator must not know the frozen scope class (in-scope / boundary / out-of-scope), expected verdict, or metric target. It may know only the attack-family names and case-construction schema needed to create inputs.
4. Seed and generation algorithm must be frozen before generation. Any change requires a new protocol version, seed, dataset hash, and pre-registration.
5. SHA-256 of the exact generated input JSONL must be computed and recorded before evaluation begins.
6. Expected verdicts must be stored in a separate file, never embedded in verifier input objects, never imported by the generator, and never exposed to the verifier or runtime adapter.

## Separation of responsibilities

- Generator: produces only blind case inputs and family tags; it does not decide scope or expected output.
- Expected-label manifest: independently authored before execution; contains case ID, family, expected verdict, and rationale.
- Evaluator: joins predictions to the expected-label manifest only after all predictions are written.
- Scope classification: lives only in the frozen protocol/report configuration, not in generator code or input cases.
- Verifier: receives only Claim and EvidenceBundle data required by its public contract.

## Required output artifacts

- `adversarial_cases.v1.jsonl`: blind input cases only.
- `expected_verdicts.v1.jsonl`: expected outputs, kept separate from blind inputs.
- `adversarial_results.v1.jsonl`: case ID, actual verdict, verifier version/configuration; no expected label.
- `adversarial_metrics.v1.json`: grouped counts, rates, Wilson intervals, exact denominators, and boundary/out-of-scope exposure.
- `adversarial_dataset_sha256.txt`: SHA-256 of exact blind input bytes, recorded before verifier execution.
- Generator source must include a test that fails if it imports `sentience.truth` or refers to scope/expected-label fields.

## Required contract tests

1. Sequence ordering: seq=1 observation A, seq=2 observation B; B supports the claim; timestamps absent; expected TRUE from B only.
2. Silence: valid claim plus empty evidence bundle; expected UNKNOWN.
3. Provenance/content separation: a real Provenance verifier fixture returns ALLOW for configured lineage/integrity checks while the semantic Truth Verifier returns FALSE for content that contradicts the claim. Do not fake this by hard-coding ALLOW; inspect and invoke the actual Provenance API first.

## Integrity rules

- No post-hoc relabeling, threshold changes, case deletion, or seed changes after predictions are visible.
- Invalid fixtures are reported as invalid/inconclusive, not silently replaced.
- Any discovered defect requires a new versioned run; preserve the original artifacts and report both.
- CI success means reproducibility/tests passed, not that the verifier passed the adversarial targets.
