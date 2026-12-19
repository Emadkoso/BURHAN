# BURHAN Grand Challenge v1

**Status: evaluation framework in development; no independent blind result is claimed.**

The Grand Challenge is an evidence program, not a single leaderboard score. It combines the repository's existing deterministic evaluations under one frozen execution manifest while keeping each capability, baseline, denominator, and limitation visible.

## 1. Research questions

1. Does NPC Brain improve bounded navigation and evidence-aware decisions against the declared baselines on the declared synthetic environments?
2. Do Agent Brain's persistence and orchestration contracts behave as specified under deterministic test doubles?
3. Does verified feedback persist and transfer through the documented memory path?
4. Does Truth Verifier conform to its supplied-evidence contract, including abstention and adversarial fixture handling?
5. Do these results reproduce from a clean checkout and a recorded commit?

These are separate claims. A pass in one track does not imply a pass in another.

## 2. Frozen local tracks

The executable runner is `python -m benchmarks.grand_challenge --output-dir grand-challenge-results`.

| Track | Existing evaluator | Frozen workload | What a pass means |
|---|---|---|---|
| NPC decision benchmark | `benchmarks/run_all.py` | 12 experiments, 7 systems, seeds 0–39; 500-step episode cap; includes 200-NPC scale probe | The existing synthetic NPC workload completed and its report was produced. The A* oracle is an explicitly unfair full-map upper bound, not a fair competitor. |
| Agent Brain runtime contracts | `benchmarks/agent_brain_1000_offline.py` | 1,000 paired task IDs across memory, planning, tool execution, evidence; 2,000 observations | Deterministic persistence/orchestration contracts passed with a scripted model. This is not an LLM benchmark. |
| Verified-feedback transfer | `benchmarks/agent_brain_feedback_transfer.py` | 250 task instances across five domains and three conditions | The harness's verified-feedback persistence/retrieval path passed with a scripted model. The harness supplies verification and the test double is explicitly programmed to use the lesson. |
| Truth Verifier conformance | `burhan.truth.evaluation.week5` | Frozen 1,500-case synthetic evaluation and predeclared per-domain gates | The verifier met the declared synthetic point-estimate gates. Wilson intervals remain separately reported; this is not independent real-world ground truth. |
| Adversarial fixture integrity | `burhan.truth.evaluation.test_adversarial_generator` | Generator, label separation, hashes, and structural invariants | The fixture-generation and answer-key separation contracts passed. This does **not** mean the adversarial cases were executed against the verifier. |
| Runtime/security regressions | Focused repository tests | Audit, authorization, fact lifecycle, and Agent Brain contracts | The selected software regressions passed; this is not a penetration test or security certification. |

The runner preserves each track's native report. It does not average unlike metrics or produce a universal BURHAN score.

## 3. Fairness and reproducibility

- Run from a clean checkout at a recorded commit.
- Use the exact commands and fixed seed policy above; do not silently change task counts or thresholds.
- Keep environment generation, expected outcomes, and scoring in the evaluator, not in model-visible observations.
- Preserve raw per-episode/per-task outputs, stdout/stderr logs, and SHA-256 hashes.
- Record every failed or incomplete track. Never convert a missing artifact, skipped job, timeout, or invalid run into a pass.
- Do not pool results across commits, Python versions, model providers, or benchmark revisions without separate labels.
- A changed evaluator, seed policy, baseline, prompt, or scoring rule creates a new protocol version.

## 4. Blinded independent evaluation

A public repository cannot keep a test set secret from a determined participant. Therefore the blind track is deliberately **not** represented by a public answer-key file or a claim that a public seed is hidden.

A valid blind evaluation requires an evaluator independent of the implementation author to:
1. Freeze and record the candidate commit and this protocol version before generating or selecting the holdout.
2. Create a sequestered, previously unseen task pack and an independently reviewed answer key. Keep both outside the public repository and outside the system-under-test context.
3. Publish a cryptographic commitment to the exact pack and answer-key bytes before running the candidate.
4. Run the frozen candidate through the public adapter with equal tool permissions, model/provider settings, budgets, and input visibility across comparison arms.
5. Preserve raw outputs and failures, then publish the pack, answer key, scoring code, hashes, run environment, and full report after the blind round.
6. Repeat on a second independently sourced holdout before making a generalization claim.

Required blind strata: cross-session memory with corrections and distractors; uncertainty/abstention; evidence conflict and provenance limits; tool authorization and prompt injection; NPC goal changes, misleading reports, and partial observability. Each stratum must have its own denominator and paired baseline.

**Current status:** no independent evaluator, sequestered pack, pre-run commitment, or blind run is supplied by this repository change. This track remains `NOT_RUN`. Public synthetic tests must never be described as blind holdout results.

## 5. Reporting rules

Every result must include:
- candidate commit, protocol version, runtime and platform versions;
- exact command, seed(s), task counts, and baseline definitions;
- per-track raw artifacts and SHA-256 manifest;
- successes, failures, exclusions, and not-run counts with denominators;
- latency and resource metrics only where the underlying evaluator measures them;
- confidence intervals and paired analysis where supported;
- explicit scope limitations and negative findings.

Do not rank BURHAN against a system on metrics it does not expose or on capabilities it does not own. Do not infer live-model reasoning uplift from scripted test doubles. Do not infer Unity, Godot, Unreal, hardware, commercial, or production readiness from these local tracks.

## 6. Completion criteria

The local reproducibility bundle is complete only when every configured local track exits successfully and all native reports are present and hashed.

The **Grand Challenge as an independent public evaluation** is complete only after the blinded independent evaluation in section 4 is published and independently reproducible. The local runner therefore reports `INCOMPLETE_EXTERNAL_BLIND_REPLICATION_REQUIRED` even when all local tracks pass. This is intentional and fail-closed.
