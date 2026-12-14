# SENTIENCE — Buyer Technical Evidence Report

**Evidence date:** 2026-12-14  
**Repository:** https://github.com/Emadkoso/Npc-brain-  
**Purpose:** Separate verified engineering evidence from claims that still require independent validation.

## Executive assessment

SENTIENCE has reproducible CI evidence for its Python package, portable C# core, native adapter lifecycle, deterministic Agent Brain orchestration contracts, and per-agent snapshot persistence. The current evidence supports describing it as a functioning engineering prototype / development-preview SDK.

It does **not** yet support describing the entire product as production-ready, independently validated, a generally superior LLM, or a fully release-cleared acquisition asset. The semantic-memory diagnostic explicitly reports `release_gate_passed=false`, and Unity Editor/Play Mode validation, blind holdout evaluation, full rights provenance, and production deployment evidence remain outstanding.

## 1. Main-branch CI

- [SENTIENCE CI run #306](https://github.com/Emadkoso/Npc-brain-/actions/runs/49273339831)
- Main commit tested: `dcb73dc53a126fe609055c0c9b1b67e057c50a73`
- Result: **8 active jobs succeeded**:
  - Python SDK / benchmark matrix: 3.9, 3.10, 3.11, 3.12
  - Portable Unity C# core
  - Python distribution build
  - Release archive installation smoke test
  - Previous TestPyPI release installation verification
- The semantic-memory-holdout job was **skipped** in this main-branch run. It is not a passing result.

## 2. TII persistence isolation — PR #50

- [PR #50](https://github.com/Emadkoso/Npc-brain-/pull/50) — remains open and unmerged.
- [CI run #301, attempt 3](https://github.com/Emadkoso/Npc-brain-/actions/runs/49189804210)
- Tested head commit: `f676ce9f33f84a1f61106d6b38b5e1836b501ae1`
- Result: all nine jobs succeeded, including the semantic-memory diagnostic.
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

Source: semantic-memory artifact from PR #50 CI run #301.

- Dataset: 100 queries; Arabic, English, and Arabic-English mixed.
- Dataset status: **previously inspected; not a blind holdout**.
- Answerable / unanswerable split: 80 / 20.

| Metric | Lexical baseline | Hybrid semantic candidate |
|---|---:|---:|
| Candidate Recall@5 | 47.5% | 98.75% |
| Top-1 accuracy | — | 93.75% |
| Recall@5 after raw retrieval threshold | — | 67.5% |
| False-positive rate on unanswerable queries at raw threshold | 50% | 10% |

A separate bounded answerability-verifier diagnostic used 40 requests (30 answerable, 10 unanswerable) and reported 90% accepted-answer recall and 0% false positives on that small sample. The configured verifier was `command-a-plus-05-2026`; this was a host-LLM semantic-verifier layer, not a calibrated probability model.

Operational measurements for the hybrid candidate:
- Mean retrieval latency: approximately 180.3 ms; p95 approximately 194.8 ms.
- Combined model load time: approximately 14.82 seconds.
- Resident memory after evaluation: approximately 1,766 MB.

**Release decision:** the report records `passed=true` for its diagnostic acceptance checks, but `release_gate_passed=false`. The dataset is not blind, the verifier sample is bounded, and the diagnostic is not sufficient for a release claim. Do not present the 98.75% candidate-ranking recall as the full end-to-end accepted-answer recall.

## 6. Unity integration evidence

- Portable C# runtime target and core tests passed in CI #301 and main CI #306.
- Native adapter ABI build and lifecycle tests with AddressSanitizer passed in the Python CI matrix.
- [PR #49](https://github.com/Emadkoso/Npc-brain-/pull/49) contains Unity interaction-handler lifecycle hardening and EditMode test source.
- Unity Editor Test Runner, Play Mode, and a real game build have **not** been verified in the recorded evidence.
- A source-level NavMesh sample is not proof of universal NPC integration or production-scale performance.

## 7. Additional statistical fallback correction

During source review of PR #50, the no-SciPy Wilcoxon fallback was found to drop zero differences, while the SciPy path used `zero_method="zsplit"`. That could produce different p-values for mixed zero/nonzero paired samples.

A correction and regression test were committed to the existing PR #50 branch:
- Fix commit: `3330e4888163b416d5481dc4fb7ef62f49ba82e8`
- Test commit / current branch head: `763fd93f93e65903b4f268f15464c68845b49073`
- A local parity check over 1,000 deterministic generated cases matched SciPy's asymptotic `zsplit` calculation to a maximum absolute p-value difference of approximately `2.8e-16`.
- **This correction was added after CI run #301 and has not yet been validated by a new GitHub Actions run.** Do not attribute the earlier CI pass to this later commit.

## 8. Open diligence items

1. Run a new blind, held-out multilingual retrieval and answerability evaluation with pre-registered thresholds; require `release_gate_passed=true` before making a release claim.
2. Run paired live-LLM comparisons across multiple providers, with repeated trials, fixed prompts, identical tools/context, failure accounting, confidence intervals, and independent review.
3. Run Unity Editor EditMode and PlayMode tests, then a real sample game build and profiler capture on documented hardware.
4. Establish provenance and licensing for every bundled binary, especially `libsentience_core.so`; produce an SBOM and dependency/license report.
5. Complete a full repository and Git-history secret scan. `.gitignore` prevents future local secret files from being added; it does not remove secrets already committed.
6. Complete ownership/chain-of-title review and obtain qualified legal review of the commercial agreement. A user confirmation of ownership is not a substitute for documentary diligence.
7. Validate realistic NPC load, memory, latency, and failure behavior in a real engine rather than relying only on synthetic benchmarks.

## Buyer-facing conclusion

The strongest defensible statement today is:

> SENTIENCE has passing automated evidence for its tested Python and portable C# components, deterministic orchestration contracts, and isolated per-agent file persistence. It remains a development-preview asset pending blind semantic evaluation, real Unity runtime validation, broader live-LLM evaluation, and complete software-rights and binary-provenance diligence.

Do not describe this report as an independent third-party certification. The evidence is generated by the project's own CI and benchmark harnesses; an acquirer should reproduce the critical tests in its own environment.
