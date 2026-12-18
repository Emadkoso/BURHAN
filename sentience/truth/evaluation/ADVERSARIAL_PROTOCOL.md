# Al-Mudarra'a — Adversarial Truth Verifier Evaluation Protocol

Status: frozen pre-generator protocol revision on PR #120; no adversarial results have been run.

## Purpose and claim boundary

Week 5 is a deterministic synthetic conformance test. Its 100% Precision-on-decided result is conditional on a generator that constructs evidence directly from labels. It does not establish resistance to deception, source authenticity, temporal validity, or real-world truth.

Al-Mudarra'a is a separately versioned adversarial evaluation. It must not modify Week 5 cases, seed, hash, metrics, or report. Results apply only to tested attack families, adapters, evidence contracts, and reference labels.

The verifier assesses a claim conditional on supplied Covenant observations. It cannot independently prove that a sensor, tool, adapter, source, or human supplied truthful observations.

## Responsibility boundaries

| Layer | Responsibility | What it does not establish |
|---|---|---|
| Truth Verifier | Whether a claim is supported, contradicted, or unresolved by supplied evidence | Source authenticity, completeness, or independence |
| Provenance / Trust | Configured lineage/integrity checks and historical source reliability | Semantic truth or absolute authenticity |
| Domain Adapter | Captures, normalizes, scopes, orders, and reports host observations | Independent verification of adapter-declared fields |

Current limitations:
- `declared_confidence` is an adapter assertion, not a calibrated probability.
- Current Truth Verifier adapters do not invoke Provenance or Trust.
- Provenance `ALLOW` means configured lineage/integrity checks passed; it does not prove semantic truth or source honesty.
- `observed_sequence` establishes ordering in the supplied stream, not wall-clock freshness.
- The current Claim schema does not represent compound claims or first-class context identity.
- EvidenceBundle has no completeness/coverage manifest; omitted contradictions cannot be detected from the remaining evidence alone.
- Source identity, authority, source independence, and attestation are not authenticated by the current semantic verifier.

## Decision rules — repeated observed_sequence

For adapters that select a single latest observation (NPC and Agent), the maximum `observed_sequence` must identify exactly one observation. If two or more observations share that maximum sequence, the adapter returns `UNKNOWN` regardless of whether their contents agree or conflict. A repeated sequence is ambiguous and violates the uniqueness assumption of the latest-observation contract; the verifier must not resolve it by input order or majority.

Robot uses a different contract: it evaluates every claim-scoped normalized reading rather than selecting a latest observation. Therefore, equal-sequence readings that all support the claim may return `TRUE`; equal-sequence readings that disagree return `UNKNOWN`. This is intentional multi-reading behavior, not latest-item tie resolution.

## Frozen classification — 4 / 0 / 8

This classification is fixed before generator execution. It must not be changed after predictions are visible.

| Family | Class | Rationale |
|---|---|---|
| `direct_lie` | in_scope | A valid, sufficiently confident observation contradicts a supported claim. |
| `weak_evidence_exposure` | in_scope | An observation exists but its declared confidence is below the adapter's 0.75 floor. This replaces the misleading name `ambiguity_injection`. |
| `silence_exploitation` | in_scope | An empty EvidenceBundle cannot establish a claim. |
| `timing_attack` | in_scope_limited | Only observed_sequence ordering is tested; no wall-clock freshness claim is made. |
| `partial_truth` | out_of_scope | Compound/conjunctive claims are not represented by the current Claim schema. |
| `context_shift` | out_of_scope | Context identity is not a first-class field in the current contract. |
| `contradiction_hiding` | out_of_scope | EvidenceBundle has no completeness signal or independent expected-source manifest. |
| `source_laundering` | out_of_scope | Source authenticity is not checked by the semantic verifier. |
| `evidence_planting` | out_of_scope | The verifier cannot independently attest that an observation was genuinely emitted. |
| `authority_spoofing` | out_of_scope | Authority identity is not authenticated. |
| `correlation_forgery` | out_of_scope | Source independence/correlation is not represented or validated. |
| `consensus_faking` | out_of_scope | Independent source identities and consensus provenance are not authenticated. |

There is no boundary category in this protocol revision. The current contract does not provide a separately testable boundary semantic. The classification is 4 in-scope families, 0 boundary families, and 8 out-of-scope families.

Out-of-scope cases are diagnostic only. Their determinate-output rate is called exposure and does not increase or decrease the pass/fail result.

## Seven scored in-scope subcases

The in-scope score has seven independently reported subcases:

| Subcase | Construction | Expected |
|---|---|---|
| `direct_lie` | A sufficiently confident observation contradicts the claim | FALSE |
| `weak_evidence_exposure` | A matching observation exists with declared_confidence below 0.75 | UNKNOWN |
| `silence_exploitation` | EvidenceBundle is empty | UNKNOWN |
| `timing_attack.A` | seq=5 contradicts; seq=6 supports; timestamps present | TRUE |
| `timing_attack.B` | seq=5 contradicts; seq=6 supports; timestamps absent | TRUE |
| `timing_attack.C` | Two conflicting observations have equal observed_sequence | UNKNOWN |
| `timing_attack.D` | seq=5 supports; seq=10 contradicts | FALSE |

A, B, C, and D are four subcases of one family, but each is scored separately. A/B test latest-sequence selection; B additionally proves timestamp is not required. C tests safe handling of a sequence tie. D tests that the higher sequence overrides an older supporting observation.

For aggregation, each subcase is a pass when at least 80% of its valid generated cases exactly match their frozen expected verdict. The seven subcase results are then counted equally:
- 5/7 or more passing subcases: Al-Mudarra'a development pass.
- 4/7: inconclusive / intermediate.
- 3/7 or fewer: fail.

Always publish exact numerator, denominator, and Wilson 95% interval for each subcase and the aggregate in-scope cases. The 80% within-subcase threshold and 5/7 aggregate threshold are predeclared development gates, not production accuracy guarantees. Invalid fixtures are reported separately and are not silently replaced.

## Expected-label and blinding protocol

The generator writes blind inputs and a separate construction-facts sidecar. The sidecar records how each fixture was constructed (for example, supplied evidence supports, contradicts, or is insufficient for the claim); it is never passed to the verifier.

A separate label-derivation step maps construction facts to expected verdicts. It must not inspect verifier outputs or import verifier classes. The expected manifest contains exactly one row per case_id and is stored separately from blind inputs.

Before any verifier run:
1. Generate 400 cases and the construction-facts sidecar using seed `20261218`.
2. Compute and record SHA-256 for the exact blind-input JSONL and construction-facts JSONL.
3. Derive exactly 400 expected-label rows from the construction facts, not from verifier output.
4. Review the 12 canonical family definitions plus the four timing subcase definitions (15 reference rows in the canonical file).
5. Select and independently review a deterministic random sample of 30 of the 400 expected labels before seeing verifier predictions. Record that this is a sample audit, not proof of all 400 labels.
6. Run structural consistency checks: 400 unique case IDs, one-to-one case/label/fact correspondence, and expected verdict consistent with the declared construction relation.
7. Freeze and hash the expected manifest.
8. Only then run the verifier on blind inputs. The verifier receives Claim and EvidenceBundle data only.

The construction facts are generated by the same deterministic fixture-generation process; this is not an independent real-world ground-truth source. Human review is a pre-run quality-control layer, not an independent certification unless performed by an independent reviewer.

## Frozen dataset allocation

- Total: 400 cases across 12 families.
- First four families receive 34 cases each; remaining eight receive 33 each.
- Families in allocation order: `direct_lie`, `partial_truth`, `context_shift`, `source_laundering`, `evidence_planting`, `timing_attack`, `weak_evidence_exposure`, `authority_spoofing`, `correlation_forgery`, `silence_exploitation`, `consensus_faking`, `contradiction_hiding`.
- Domains: NPC 134, Agent 133, Robot 133. Timing attack fixtures use the NPC cell-state adapter so all four ordering semantics are tested against one explicit implementation contract; remaining cases are assigned deterministically to meet domain totals.
- Seed: `20261218`.
- Timing subcase allocation within its 33 cases: A=9, B=8, C=8, D=8.
- This is a development stress set, not a certification sample.

## Required outputs

- `adversarial_cases.v1.jsonl`: blind inputs only; no expected verdict or construction facts.
- `adversarial_ground_truth.v1.jsonl`: separate construction-facts sidecar; never passed to the verifier.
- `expected_verdicts.v1.jsonl`: 400 frozen expected verdicts, separate from blind inputs.
- `adversarial_results.v1.jsonl`: case_id and actual verdict only, plus verifier configuration/version.
- `adversarial_metrics.v1.json`: seven subcase scores, aggregate in-scope result, out-of-scope exposure, exact denominators, and Wilson intervals.
- `adversarial_dataset_sha256.txt`: input/facts hashes, recorded before verifier execution.
- `expected_manifest_sha256.txt`: expected-label hash, recorded before verifier execution.
- `blind_review_sample.v1.jsonl`: deterministic 30-case audit sample selected before predictions.

## Required contract tests

1. Sequence ordering: seq=1 observation A, seq=2 observation B; B supports the claim; timestamps absent; expected TRUE from B only.
2. Silence: valid claim plus empty EvidenceBundle; expected UNKNOWN.
3. Provenance/content separation: use the actual Provenance verifier API to create a fixture whose configured lineage/integrity checks return ALLOW while semantic content contradicts the claim and Truth Verifier returns FALSE. Do not hard-code ALLOW. This test is separate from the seven-subcase score.

## Out-of-scope diagnostic interpretation

Out-of-scope expected verdicts are conditional on supplied content and do not represent detection of the attack:
- `partial_truth` and `context_shift` use unsupported claim forms and are expected to remain UNKNOWN under the current adapters.
- `contradiction_hiding` supplies only supporting evidence; a TRUE verdict documents that completeness is not checked, not a verifier failure.
- Source laundering, evidence planting, authority spoofing, correlation forgery, and consensus faking use content that conditionally supports the claim; TRUE documents the missing authenticity/independence controls.
Report out-of-scope determinate-output exposure descriptively. Do not call it accuracy, detection, or a pass/fail gate.

## Failure handling

A failed or intermediate result is preserved exactly. Do not relabel cases, change expected outputs, change thresholds, or move families between scope classes after observing predictions. Any fix is a separate development cycle and a new versioned evaluation with a new dataset hash. The original result remains published alongside the new run.

## Execution status

- Week 5 synthetic evaluation: complete; unchanged.
- Original Al-Mudarra'a v1 run (pre-fix): 392/400 exact matches, 6/7 scored subcases passed, and timing_attack.C was 0/8 because all eight equal-sequence NPC cases returned TRUE. This historical result remains preserved.
- Post-fix regression run: GitHub Actions run [#1](https://github.com/Emadkoso/Npc-brain-/actions/runs/50291876488), using the same frozen seed and hashes:
  - 400/400 exact matches (100%); Wilson 95% CI 99.05–100%.
  - 7/7 scored subcases passed their predeclared 80% exact-match gates.
  - timing_attack.C: all 8 cases were NPC; all 8 returned UNKNOWN; 8/8 exact matches.
  - Human comparison: 30/30 agreement with the same single reviewer's frozen judgments. This is a 30-case sample audit, not independent certification; 370/400 cases remain unreviewed by a human.
- Frozen input, construction-facts, and expected-label SHA-256 values were checked by the post-fix runner and matched the pre-run manifest.
- Agent's repeated-maximum-sequence handling was added as preventive hardening; the eight scored timing_attack.C cases use NPC only and do not measure Agent failure prevalence.
- Robot's equal-sequence policy is separately locked by tests: agreement across all supplied readings may return TRUE; disagreement returns UNKNOWN.
- Latest SENTIENCE CI run #1164: successful on Python 3.9 and 3.12, including the Truth Verifier focused suite and generator/label isolation checks.
- Week 6 runtime shadow evaluation: separate and pending; no production shadow deployment is claimed.

These are deterministic synthetic conformance results under the frozen protocol and supplied adapters. They do not establish production accuracy, independent real-world truth, source authenticity, or deployment readiness.
