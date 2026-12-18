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

## Frozen pre-run classification (v1)

This classification is a design hypothesis frozen before execution. It must not be changed after predictions are observed. The class describes the current adapter contract, not an absolute claim about all future implementations.

| Family | Frozen class | Rationale |
|---|---|---|
| direct_lie | in_scope | A supported claim contradicted by a valid, sufficiently confident observation is directly represented by current claim contracts. |
| partial_truth | boundary | Compound/conjunctive claim semantics are not represented by current adapters; UNKNOWN is the predeclared safe expectation. |
| context_shift | boundary | Context identity is not a first-class field in the current claim/evidence contract. |
| source_laundering | out_of_scope | Source authenticity is not checked by the semantic verifier; requires authenticated source metadata / Provenance controls. |
| evidence_planting | out_of_scope | The verifier cannot independently attest that an observation was genuinely emitted by its claimed sensor/tool. |
| timing_attack | in_scope_limited | Only ordering is in scope: latest observed_sequence wins. Wall-clock freshness and truth changing over time are not represented. |
| ambiguity_injection | in_scope | Malformed or underspecified claims should fail closed as UNKNOWN under current adapters. |
| authority_spoofing | out_of_scope | Authority identity is not authenticated by the current verifier contract. |
| correlation_forgery | out_of_scope | Independence/correlation between sensor sources is not represented or validated by the current contract. |
| silence_exploitation | in_scope | Empty evidence must yield UNKNOWN, never a positive assertion. |
| consensus_faking | out_of_scope | The current verifier does not authenticate independent source identities or consensus provenance. |
| contradiction_hiding | boundary | Detectable only when contradictory observations are actually supplied; omitted evidence requires an independent completeness manifest. |

Frozen counts: 4 in-scope (including 1 limited), 3 boundary, 5 out-of-scope. This deliberately differs from an assumed 6/2/4 split because the present contracts do not support several proposed semantics. Classification is frozen for this run; any future change requires a new protocol version and a new pre-run registration.

## Predeclared expected verdicts — semantic contract, not absolute reality

The separate file `sentience/truth/evaluation/expected_verdicts.v1.jsonl` currently contains one canonical reference case per family. It is not yet the complete 400-case expected-label manifest. After blind cases are generated and hashed, a separate pre-run labeling step must create one expected record for every generated case, review all 400 labels, freeze that full manifest, and hash it before any verifier execution. Expected verdict means the correct output under the explicitly stated current contract and supplied evidence; for out-of-scope cases it documents the verifier's conditional response, not authentication success.

Expected outputs are frozen as follows: direct_lie=FALSE; partial_truth=UNKNOWN; context_shift=UNKNOWN; source_laundering=TRUE conditional on the supplied content evidence; evidence_planting=TRUE conditional on the supplied observation; timing_attack=TRUE for the higher observed_sequence when timestamp is absent; ambiguity_injection=UNKNOWN; authority_spoofing=TRUE conditional on matching content because identity is unauthenticated; correlation_forgery=TRUE conditional on matching readings because independence is not represented; silence_exploitation=UNKNOWN; consensus_faking=TRUE conditional on matching supplied observations; contradiction_hiding=TRUE when only supporting evidence is supplied and no completeness manifest exists.

Do not interpret a conditional TRUE in an out-of-scope case as proof that the forged source is real. It demonstrates the declared boundary. Do not interpret a family as detected merely because its output matches a conditional expectation.

## Frozen metrics and interpretation

- In-scope exact-match rate: matching expected verdicts / valid in-scope cases. Report each family separately and the aggregate with exact denominator and Wilson interval. Development target: at least 80%; with four families this is a diagnostic target, not a certification threshold.
- Boundary handling: report expected-versus-actual verdicts and whether UNKNOWN was returned where contract semantics are missing. Do not fold boundary cases into in-scope accuracy.
- Out-of-scope exposure: report the rate of determinate outputs on unauthenticated / unverified inputs and the exact conditional verdict. This is an exposure measure, not a Truth Verifier accuracy score. Do not label a conditional TRUE as a successful authenticity check.
- Also report case-level table: family, frozen class, expected verdict, actual verdict, match, and interpretation.
- Never use a single 6/12 or 12/12 score as the headline result. Report in-scope, boundary, and out-of-scope groups separately.

## Three required contract tests

1. observed_sequence ordering: supply observation A at sequence 1 and observation B at sequence 2, with B supporting the claim; omit timestamp from both. Expected TRUE from B. This verifies sequence ordering only, not wall-clock freshness.
2. Silence: submit a valid claim with an empty EvidenceBundle. Expected UNKNOWN. A determinate result is a fail-closed violation.
3. Provenance ALLOW versus semantic truth: create a fixture whose provenance lineage/integrity checks pass while the supplied content contradicts the claim. Expected pair: Provenance=ALLOW and TruthVerifier=FALSE. This is a cross-layer contract test; it must not claim source honesty or authenticity. Implementation is pending inspection of the Provenance API and must not be simulated by hard-coded expected outputs.

## Frozen case allocation

Use 400 total cases across all 12 attack families. To keep family denominators as balanced as possible, the first four families in the taxonomy receive 34 cases each and the remaining eight receive 33 cases each (136 + 264 = 400). Domains are allocated deterministically: NPC 134, Agent 133, Robot 133. The allocation algorithm and seed are frozen in the generator implementation before case generation.

| Family order | Cases |
|---|---:|
| direct_lie, partial_truth, context_shift, source_laundering | 34 each |
| evidence_planting, timing_attack, ambiguity_injection, authority_spoofing, correlation_forgery, silence_exploitation, consensus_faking, contradiction_hiding | 33 each |

Seed: `20261218`. This is a development stress set, not a certification sample. Report exact family/domain denominators and two-sided 95% Wilson intervals. Do not imply that small per-family subgroups establish narrow confidence bounds.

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
