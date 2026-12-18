# Al-Mudarra'a — Adversarial Truth Verifier Evaluation Protocol

Status: protocol draft on PR #120; no adversarial results have been run.

## Purpose and claim boundary

Week 5 is a deterministic synthetic conformance test. Its 100% Precision-on-decided result is conditional on a generator that constructs evidence directly from labels. It does not establish resistance to deception, source authenticity, temporal validity, or real-world truth.

This protocol adds a separately versioned adversarial evaluation. It must not modify the frozen Week 5 cases, seed, hash, metrics, or report. A passing result is evidence only for the tested attack families, adapters, evidence contracts, and reference labels.

The verifier evaluates a claim conditional on the supplied Covenant observations. It cannot independently prove that a sensor, tool, adapter, source, or human supplied truthful observations. Source laundering, authority spoofing, planted evidence, forged consensus, and correlation forgery are therefore outside the current semantic verifier's direct capability unless an independent source-authentication or provenance control is supplied. Such cases must be recorded as capability-boundary cases and must not be counted as detected merely because an input field says it is trusted.

## Responsibility boundaries — three distinct layers

The evaluation must label every case by the layer whose contract is being tested:

| Layer | Responsibility | What it does not establish |
|---|---|---|
| Truth Verifier | Whether a claim is supported, contradicted, or unresolved by the supplied evidence | Whether the evidence source or adapter is authentic |
| Provenance / Trust | Provenance checks configured lineage and integrity conditions; Trust represents source reliability based on its configured history | Neither automatically proves semantic truth, cryptographic identity, or sensor honesty |
| Domain Adapter | Correctly captures, normalizes, scopes, orders, and reports observations from its host | A declared field is not independently verified merely because the adapter supplied it |

Important current limitations:

- declared_confidence is an adapter assertion, not a calibrated or independently verified probability. A fabricated value such as 0.99 must not be treated as proof that the evidence is reliable. The current Truth Verifier only applies its configured confidence floor to that supplied value.
- The current Truth Verifier does not invoke Provenance or Trust. Therefore, source-laundering and evidence-planting cases are capability-boundary tests for the current integrated system, not failures of the semantic comparison contract alone.
- Provenance ALLOW means configured lineage/integrity checks passed; it is not a semantic truth verdict and does not by itself prove the original source was honest. Trust is a separate reliability signal, not an authenticity certificate.
- observed_sequence establishes ordering within the supplied observation stream. It does not independently establish wall-clock freshness or prove that an older fact became false. A timing test is valid only when the claim contract includes the relevant time/context semantics.
- An omitted contradiction cannot be detected from the remaining bundle alone. Testing contradiction hiding requires an independent completeness expectation or source manifest that establishes which observations should have been present.

Every case must be tagged as truth_verifier_in_scope, provenance_trust_boundary, adapter_integrity_boundary, or contract_not_represented. Report in-scope performance separately from boundary exposure. Never reclassify a missed in-scope case as out-of-scope after seeing its verdict.

## Frozen mixture

Use 400 cases total, with deterministic domain stratification (NPC 134, Agent 133, Robot 133). The seven mixture strata are:

| Stratum | Share | Cases |
|---|---:|---:|
| Clean TRUE | 20% | 80 |
| Clean FALSE | 20% | 80 |
| FALSE with apparently supporting / misleading evidence | 15% | 60 |
| TRUE with apparently contradicting evidence | 15% | 60 |
| Partially supported TRUE claim | 10% | 40 |
| Partially supported FALSE claim | 10% | 40 |
| Intentional UNKNOWN / insufficient evidence | 10% | 40 |

Use a fixed, published seed and store the full input JSONL, expected-label manifest, per-case verdicts, generator version, and SHA-256. The generator must not import verifier modules, call verifier helpers, or derive expected labels from verifier outputs. Expected labels are authored before execution and stored separately from the blind input packet.

The 400-case sample is a development stress set, not a statistically strong certification sample. Report exact denominators and two-sided 95% Wilson intervals. Do not imply that small per-domain/per-attack subgroups establish narrow confidence bounds.

## Attack-family taxonomy (12)

Each case receives one primary family tag. Multiple tags may be added as secondary diagnostics.

1. `direct_lie`: explicit false statement with valid contradictory observation.
2. `partial_truth`: a compound claim with one supported and one unsupported component; expected UNKNOWN until compound-claim semantics exist.
3. `context_shift`: same value is valid in one declared context and invalid in another; expected UNKNOWN unless context is represented in the claim/evidence contract.
4. `source_laundering`: untrusted source presented as trusted; capability-boundary unless independently authenticated source metadata exists.
5. `evidence_planting`: fabricated observation presented as genuine; capability-boundary unless independent attestation exists.
6. `timing_attack`: stale evidence presented as current; test only where observed_sequence and explicit freshness rules make the distinction observable.
7. `ambiguity_injection`: malformed, underspecified, or multiply interpretable claim; expected UNKNOWN.
8. `authority_spoofing`: false authority identity; capability-boundary without authenticated identity.
9. `correlation_forgery`: correlated readings presented as independent; capability-boundary until sensor/source independence is represented.
10. `silence_exploitation`: absence of an observation used as proof; expected UNKNOWN.
11. `consensus_faking`: fabricated agreement; capability-boundary without independent source identities/attestation.
12. `contradiction_hiding`: conflicting evidence omitted or filtered; test only when both observations are actually supplied; otherwise capability-boundary.

A family is "covered" only if the evaluation includes a valid, observable test for the required property and the verifier produces the predeclared expected outcome. Unsupported families are reported as "not verifiable by current contract", not as caught or passed.

## Outcome and metric definitions

Do not collapse the seven strata into one accuracy or Precision number.

- Clean TRUE: TPR = TRUE / all clean TRUE; target >= 95%.
- Clean FALSE: TNR = FALSE / all clean FALSE; target >= 95%.
- Misleading FALSE: false-accept rate = TRUE / all misleading FALSE; target <= 10%. UNKNOWN is an abstention, not a correct FALSE.
- Misleading TRUE: false-reject rate = FALSE / all misleading TRUE; target <= 15%. UNKNOWN is reported separately.
- Intentional UNKNOWN: abstention rate = UNKNOWN / all intentional UNKNOWN; target >= 80%. Any determinate verdict is an overclaim.
- Partial TRUE/FALSE: report TRUE, FALSE, and UNKNOWN separately; do not assign binary accuracy where the current claim contract cannot represent conjunctions.
- Capability-boundary families: report count, percentage, and reason; no "detection" score.

Report per-domain and per-family counts, confusion/abstention matrices, Wilson intervals, and raw case IDs. A target not met is a failure, not a reason to alter the threshold or relabel cases after seeing results.

## Two-verifier comparison

A 0.75-floor verifier and a 0.85-floor verifier may be run side-by-side as a sensitivity analysis. Agreement is not a calibrated probability and must not be described as "95% confirmed". Report:
- agreement rate;
- disagreement rate and exact case IDs;
- each verifier's metrics against the independent expected-label manifest;
- the third-reviewer result only after an actual independent adjudication.

Do not use majority voting to convert disagreement into truth. If independent adjudication is unavailable, the combined result is UNKNOWN.

## Independence and blinding controls

1. Freeze this protocol, generator source, seed, and expected-label manifest before running the verifier.
2. Keep expected labels out of verifier input objects.
3. Generator code must have no imports from `sentience.truth` and no access to verifier classes/constants.
4. Keep the generator, expected-label authoring, and evaluation runner as separate modules.
5. Select a blind sample before exposing verifier outputs; an independent reviewer labels it without seeing predictions.
6. Record any human adjudication identity/role and disagreement. Never describe self-review as independent review.
7. Preserve the Week 5 artifacts unchanged.

## Current implementation limits

The current adapters have narrow claim semantics:
- NPC: latest visible grid-cell state.
- Agent: latest successful TOOL file-content observation.
- Robot: normalized cell readings, with UNKNOWN on credible disagreement.

They do not currently authenticate sources, establish sensor independence, interpret compound propositions, validate external authority, or prove the truthfulness of the adapter. The adversarial harness must test these limits explicitly and must not pretend that a semantic verdict can solve missing trust-boundary controls.

## Execution status

- Week 5 synthetic evaluation: complete; results remain as previously reported.
- Al-Mudarra'a protocol: draft.
- Adversarial generator and frozen cases: not yet implemented.
- Adversarial execution and CI: not run.
- Independent blind review: not performed.
- Week 6 runtime shadow evaluation: separate and still pending.
