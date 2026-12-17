# SENTIENCE — Buyer Technical Evidence Report

**Evidence date:** 2026-12-14  
**Status:** HISTORICAL SNAPSHOT — this report is not the current project status and its CI run numbers, PR states, and release conclusions must not be presented as current. See [Project Status](PROJECT_STATUS.md), [Compatibility Matrix](COMPATIBILITY_MATRIX.md), and [Known Limitations](KNOWN_LIMITATIONS.md) for the current baseline.  
**Repository:** https://github.com/Emadkoso/Npc-brain-  
**Purpose:** Preserve the evidence and limitations recorded on 2026-12-14; distinguish them from later validation.

## Executive assessment

SENTIENCE has reproducible CI evidence for its Python package, portable C# core, native adapter lifecycle, deterministic Agent Brain orchestration contracts, and per-agent snapshot persistence. The current evidence supports describing it as a functioning engineering prototype / development-preview SDK.

It does **not** yet support describing the entire product as production-ready, independently validated, a generally superior LLM, or a fully release-cleared acquisition asset. The semantic-memory diagnostic explicitly reports `release_gate_passed=false`, and Unity Editor/Play Mode validation, blind holdout evaluation, full rights provenance, and production deployment evidence remain outstanding.

## 1. Main-branch CI

- [SENTIENCE CI run #308](https://github.com/Emadkoso/Npc-brain-/actions/runs/49274804975)
- Main commit tested: `a4274113c888efc07cb2051e66060edf1db771fd`
- Result: **8 active jobs succeeded**:
  - Python SDK / benchmark matrix: 3.9, 3.10, 3.11, 3.12
  - Portable Unity C# core
  - Python distribution build
  - Release archive installation smoke test
  - Previous TestPyPI release installation verification
- The semantic-memory-holdout job was **skipped** in this main-branch run. It is not a passing result.
- Earlier main CI run #306 also passed its eight active jobs; run #308 is the latest main-branch evidence reviewed here.

## 2. TII persistence isolation — PR #50

- [PR #50](https://github.com/Emadkoso/Npc-brain-/pull/50) — remains open and unmerged.
- [Latest CI run #307](https://github.com/Emadkoso/Npc-brain-/actions/runs/49274639830)
- Tested head commit: `763fd93f93e65903b4f268f15464c68845b49073` (the current PR head at validation time).
- Result: **all nine jobs succeeded**, including the updated Wilcoxon fallback regression test and the semantic-memory diagnostic.
- PR #50 remains open and unmerged.
- Regression coverage:
  - 32 independent TIIEngine instances.
  - 32 distinct on-disk snapshot files.
  - Three reload / restart cycles.
  - Exact checks of per-agent identity, knowledge-node keys, semantic-memory keys, working-memory state, and persistence paths.
  - Final fresh-load verification of all 32 snapshots.
- Scope limitation: this tests independent snapshot files within one process. It does not prove shared-database isolation, multi-process locking, distributed persistence, or cross-host concurrency.

## 3. Agent Brain deterministic orchestration suite

The 1,000-task report was independently downloaded from CI artifacts for each Python version (3.9, 3.10, 3.11, 3.12). The summary was identical across all four versions:

| Stratum | Agent Brain | Raw scripted baseline |
|---|---:|---:|
| Memory | 250/250 (100%) | 0/250 (0%) |
| Planning | 250/250 (100%) | 250/250 (100%) |
| Tool execution | 250/250 (100%) | 250/250 (100%) |
| Evidence | 250/250 (100%) | 250/250 (100%) |
| **Total** | **1,000/1,000 (100%)** | **750/1,000 (75%)** |

**Interpretation:** this is a deterministic software-contract test. The model is a scripted test double, not an LLM. The memory baseline intentionally has no prior context or persistent memory. These results validate the tested persistence and orchestration paths; they do not establish reasoning uplift, model-provider quality, safety certification, or production readiness.

## 4. Verified-feedback transfer probe

CI artifacts for Python 3.9–3.12 all reported the same success counts:

- Verified-feedback path: 250/250.
- Transcript-only path: 0/250.
- Raw-model path: 0/250.

**Interpretation:** the benchmark's scripted model is explicitly programmed to consume a structured lesson field. The test validates persistence, retrieval, and feedback-plumbing behavior. It does not establish autonomous learning or generalization by a real LLM.

## 5. Multilingual semantic-memory diagnostic

Source: semantic-memory artifact from PR #50 CI run #307.

- Dataset: 100 queries; Arabic, English, and Arabic-English mixed.
- Dataset status: **previously inspected; not a blind holdout**.
- Answerable / unanswerable split: 80 / 20.

| Metric | Lexical baseline | Hybrid semantic candidate |
|---|---:|---:|
| Candidate ranking Recall@5 (raw cross-encoder ranking logits) | 47.5% | 98.75% |
| Top-1 accuracy | — | 93.75% |
| Recall@5 after raw retrieval threshold | — | 67.5% |
| False-positive rate on unanswerable queries at raw threshold | 50% | 10% |

A separate bounded answerability-verifier diagnostic used 40 requests (30 answerable, 10 unanswerable) and reported 93.33% accepted-answer recall (28/30) and 0% false positives (0/10) on that small sample. The configured verifier was `command-a-plus-05-2026`; this was a host-LLM semantic-verifier layer, not a calibrated probability model.

Operational measurements for the hybrid candidate in run #307:
- Mean retrieval latency: approximately 154.12 ms; p95 approximately 166.48 ms.
- Combined embedding and reranker model load time: approximately 16.15 seconds.
- Resident memory after evaluation: approximately 1,771.9 MB.

The run reported `passed=true` and `semantic_answerability_gate_passed=true`, but `release_gate_passed=false`. The benchmark source and output explicitly identify the 100-query set as previously inspected, not a blind holdout. The 40-request verifier sample is bounded. Do not present 98.75% candidate-ranking recall as threshold-filtered retrieval recall or end-to-end accepted-answer recall. The measured threshold-filtered Recall@5 was 67.5%.

## 6. Unity integration evidence

- Portable C# runtime target and core tests passed in PR #50 CI #307 and main CI #308.
- Native adapter ABI build and lifecycle tests with AddressSanitizer passed in the Python CI matrix.
- [PR #49](https://github.com/Emadkoso/Npc-brain-/pull/49) contains Unity interaction-handler lifecycle hardening and four EditMode regression tests in source.
- No GitHub Actions workflow run was found for PR #49's current head during this review; the visible Vercel status is a deployment status, not a Unity test result.
- Unity Editor Test Runner, Play Mode, and a real game build have **not** been verified. The current execution environment also has no Unity Editor or .NET SDK installed.
- A source-level NavMesh sample is not proof of universal NPC integration or production-scale performance.
- PR #49 remains open and unmerged; its current mergeability status is false and requires reconciliation before any merge decision.

## 7. Additional statistical fallback correction

During source review of PR #50, the no-SciPy Wilcoxon fallback was found to drop zero differences, while the SciPy path used `zero_method="zsplit"`. That could produce different p-values for mixed zero/nonzero paired samples.

A correction and regression test were committed to the existing PR #50 branch:
- Fix commit: `3330e4888163b416d5481dc4fb7ef62f49ba82e8`
- Test commit / current branch head: `763fd93f93e65903b4f268f15464c68845b49073`
- A local parity check over 1,000 deterministic generated cases matched SciPy's asymptotic `zsplit` calculation to a maximum absolute p-value difference of approximately `2.8e-16`.
- The correction and regression test were validated by the latest GitHub Actions run #307 on the exact current head commit above; all nine jobs succeeded.

## 8. NPC scalability measurement

The latest PR #50 CI log reported the synthetic 200-NPC benchmark as:
- 200 NPCs, 50 group ticks, total elapsed time approximately 2.1509 seconds.
- Approximately 23.25 **group simulation ticks per second**.
- Per-NPC decision-step latency p50 approximately 0.128 ms and p99 approximately 0.1563 ms.
- Average reported memory approximately 91.147 KB per NPC.

The benchmark's output field is named `fps_impact_at_200_npc`, but its implementation measures completed group ticks divided by wall-clock time. It does not run a rendered Unity frame loop and must not be described as Unity FPS or a game frame-rate measurement.

## 9. Live-model comparison status

The current CI validates the paired live-model benchmark CLI and runs a separate credential-free scripted probe. It does **not** execute the live paired comparison. The live benchmark requires `OPENAI_API_KEY` and a configured model/provider endpoint. No multi-provider live comparison, repeated-trial result, or independent model-quality conclusion is established by the current CI evidence.

## 10. Open diligence items

1. Run a genuinely sequestered multilingual evaluation set that was not used to tune or inspect the retrieval pipeline; pre-register thresholds and require `release_gate_passed=true` before making a release claim.
2. Run paired live-LLM comparisons with authorized provider credentials, fixed prompts, identical tools/context, repeated trials, failure accounting, confidence intervals, and independent review.
3. Run Unity Editor EditMode and PlayMode tests, then a real sample game build and profiler capture on documented hardware.
4. Establish provenance and licensing for every bundled binary, especially `libsentience_core.so`; produce an SBOM and dependency/license report.
5. Complete a full repository and Git-history secret scan. The current targeted default-branch code searches returned no matches for common token/key patterns, but they are not a full history scan. `.gitignore` prevents future local secret files from being added; it does not remove secrets already committed.
6. Complete ownership/chain-of-title review and obtain qualified legal review of the commercial agreement. A user confirmation of ownership is not a substitute for documentary diligence.
7. Validate realistic NPC load, memory, latency, and failure behavior in an actual engine and rendered game loop rather than relying only on synthetic benchmarks.

## Buyer-facing conclusion

The strongest defensible statement today is:

> SENTIENCE has passing automated evidence for its tested Python and portable C# components, deterministic orchestration contracts, the corrected statistical fallback, and isolated per-agent file persistence. It remains a development-preview asset pending a genuinely blind semantic evaluation, real Unity runtime validation, live-LLM comparisons, and complete software-rights and binary-provenance diligence.

Do not describe this report as an independent third-party certification. The evidence is generated by the project's own CI and benchmark harnesses; an acquirer should reproduce the critical tests in its own environment.
