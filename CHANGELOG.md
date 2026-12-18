## Unreleased — Al-Mudarra'a adversarial generator

- Freeze the Truth Verifier adversarial scope at 4 in-scope families, 0 boundary families, and 8 diagnostic-only out-of-scope families.
- Add seven independently scored in-scope subcases, including four explicit timing-order cases; a subcase passes at 80% exact-match and the development gate is at least 5/7 passing subcases.
- Add a deterministic 400-case blind-input generator, separate construction-facts sidecar, and independent expected-label derivation; preserve SHA-256 manifests and a pre-prediction 30-case review sample.
- Keep generator isolated from Truth Verifier imports and expected labels. CI checks reproducibility and label separation only; it does not run adversarial predictions or claim verifier success.

- Expand Week 5 synthetic Truth Verifier evaluation to 1,500 cases (400 balanced + 100 prevalence cases per domain), add 95% Wilson intervals, per-case failure taxonomy, and a predeclared coverage-first threshold tradeoff under precision/FPR gates. Synthetic results remain distinct from production claims.

- Add a reproducible Week 5 synthetic Truth Verifier evaluation harness: 600 cases across balanced and 70/30 cohorts, frozen seed, per-case JSONL, SHA-256 dataset hash, three evidence-confidence-floor sensitivity points, and explicit coverage/decided-accuracy/FPR metrics. Synthetic results are not production accuracy claims.

- Add a Robot Truth Verifier that evaluates multiple normalized cell-reading observations, returns UNKNOWN on credible disagreement or low-confidence readings, and fails closed if non-cell modalities (for example IMU) enter a claim-scoped bundle; the shared ABC and EvidenceBundle remain unchanged; add fourteen focused acceptance tests.

- Add an Agent file-content Truth Verifier that compares claims with the latest successful TOOL observation, returns UNKNOWN for missing/failed/low-confidence results, and leaves the shared ABC and EvidenceBundle unchanged; add ten focused adapter tests.

- Add the week-one Truth Verifier contracts: a strict three-value verdict, typed claims, Evidence wrappers around canonical Covenant observations, domain-validated bundles, and an abstract verifier interface. Add focused contract tests; no verification logic is implemented.

## Unreleased

- Add an NPC grid-state Truth Verifier that evaluates the newest visible-cell observation, applies the 0.75 confidence floor, and remains independent of source trust and provenance verdicts; add focused adapter tests.

- Document the approved Discovery-first Truth Verifier contract: calibrated domain thresholds, independent reference labels for Comparison evaluation, and the conditional trust boundary of adapter-supplied EvidenceBundles; implementation remains a later phase.

## Unreleased — NPC Truth Verifier tie handling

- Return `UNKNOWN` when multiple observations share the maximum `observed_sequence`; the verifier no longer resolves an ambiguous tie by input order.
- Add regression coverage proving conflicting equal-sequence observations return `UNKNOWN` regardless of input order.

## Unreleased — Cross-adapter sequence-tie policy

- Apply the same fail-closed latest-sequence tie handling to AgentTruthVerifier; this is preventive hardening of a latent max-selection defect, not a previously observed Al-Mudarra'a failure.
- Document that NPC and Agent return `UNKNOWN` for any repeated maximum sequence, even when tied observations agree.
- Lock Robot's distinct all-evidence behavior: equal-sequence agreement may return `TRUE`; equal-sequence disagreement returns `UNKNOWN`.

- Add a frozen post-fix Al-Mudarra'a regression runner and CI workflow; enforce the original dataset/label hashes and require 8/8 timing_attack.C UNKNOWN, 400/400 exact matches, and 30/30 agreement with the previously reviewed human sample.
- Record the post-fix synthetic result: 7/7 scored subcases and 400/400 exact matches; retain the one-reviewer / 30-reviewed / 370-unreviewed limitation.
