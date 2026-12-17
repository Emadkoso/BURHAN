# SENTIENCE Project Status and Evidence Baseline

**Status baseline:** 2026-12-18  
**Main HEAD:** `58472eb84d92f772373a1c30055d22475f56ab60`  
**Latest main CI:** [Run #968](https://github.com/Emadkoso/Npc-brain-/actions/runs/50159547606) — attempt 2 completed successfully; all 8 executable jobs passed; live GPT acceptance was skipped.  
**Repository visibility:** public.

This is the canonical current status page. Older run numbers and benchmark reports elsewhere in the repository are historical evidence and must not be presented as the current validation baseline.

## 1. Product definition

SENTIENCE contains distinct technical paths:

1. **NPC Brain:** local game-NPC decision runtime. Python and native C++/C ABI paths consume structured observations and return decisions. The host game remains responsible for validation, physics, movement, animation, permissions, and execution.
2. **Universal Agent Brain:** model-agnostic middleware around a chat model supplied by the host. It adds TII-backed persistence, retrieval, bounded tool orchestration, allowlisting, default approval requests, and audit records. It is not an LLM and does not train or replace one.
3. **AL-MIZAN:** evidence-assessment functionality integrated into the Python NPCBrain path. It is not equivalent to a general factual verifier, and it is not an AL-MIZAN governance layer across every engine or Agent runtime.

Do not merge these into a claim that SENTIENCE is one general-purpose AI model or equivalent to GPT, Claude, or Gemini.

## 2. Latest main-branch CI evidence

Run #968 (attempt 2) completed successfully on main commit `58472eb84d92f772373a1c30055d22475f56ab60`.

| Job | Result |
|---|---|
| Python SDK and benchmarks — Python 3.9 | PASS |
| Python SDK and benchmarks — Python 3.10 | PASS |
| Python SDK and benchmarks — Python 3.11 | PASS |
| Python SDK and benchmarks — Python 3.12 | PASS |
| Python distribution build | PASS |
| Release archive install smoke | PASS |
| NPC semantic-memory lifecycle (C#) | PASS |
| Previous TestPyPI release install verification | PASS |
| Live GPT acceptance | SKIPPED |

The four Python jobs exercised the Agent Brain focused suite, Universal Embodied Adapter tests, deterministic simulator tests, the offline paired Agent Brain probe, the deterministic 1,000-task Agent Brain runtime suite, the verified-feedback transfer benchmark, and Python examples. The optional 3-D physics tests ran on Python 3.12. This is automated test evidence for the named jobs only.

**Interpretation:** main's executed CI checks passed. The skipped live GPT acceptance is not a pass. This run does not establish live-model capability gains, Unity Editor/Play Mode acceptance, all-platform native release readiness, security certification, or commercial readiness.

## 3. Open PR #110 — not part of main

PR [#110](https://github.com/Emadkoso/Npc-brain-/pull/110), titled `CI: run native cross-platform build on main`, remains open and unmerged at the time of this baseline.

Inspected validation outcomes for its head `7b16ff9ecb3994fb104187d55080aa51f007aa87`:

- Spy benchmark job: **failed**.
- Native core Windows x86_64: **failed**.
- Native core Linux x86_64: **failed**.
- Unity package job: **skipped**.
- SENTIENCE CI jobs for Python, C#, package build and release archive: **failed**.
- Live GPT acceptance: **skipped**.

The available job-log retrieval returned unavailable log objects, so the root cause of these failures is **unresolved**. Do not attribute them to private-repository visibility, source changes, or any single cause without logs or a reproducible diagnosis. Do not merge PR #110 based only on its description.

## 4. Validation of documentation PR #111

PR [#111](https://github.com/Emadkoso/Npc-brain-/pull/111) is the documentation synchronization branch. Initial CI [run #964](https://github.com/Emadkoso/Npc-brain-/actions/runs/50155581087) failed before any job steps executed. A retry of [run #965](https://github.com/Emadkoso/Npc-brain-/actions/runs/50155704928), attempt 2, reproduced the same startup pattern: seven SENTIENCE CI jobs and the Spy benchmark failed with `runner_id=0` and zero executed steps; Python 3.9 remained queued at the last inspection; live GPT acceptance was skipped. No source-level test steps ran in the failed jobs. GitHub's public status page listed Actions as operational and reported no incident for 2026-12-17, so the precise cause remains unresolved and may be specific to runner assignment or this repository/workflow context. This is not evidence that the documentation changes caused a code failure. Those #964/#965 startup failures are historical and occurred before the documentation branch was synchronized with the latest main workflow. Main CI #968 subsequently executed all 8 non-live jobs successfully. This does not by itself prove the current PR #111 head is green; its latest-head checks must be inspected separately. Keep the PR draft until its current checks and documentation review are complete.

## 5. Component status and evidence boundaries

| Component | Current status | What the evidence does not prove |
|---|---|---|
| Python NPC Brain | Source, API, examples, tests and package build are present; main CI passed its named checks | Universal superiority, game-engine runtime certification, or hardware performance guarantees |
| Native C++ core / C ABI | Source, adapter ABI, consumer test and native workflow definitions are present | The PR #110 Windows/Linux native builds passed; they did not |
| Unity package | C# runtime, native interop, adapter and samples are present; C# semantic-memory lifecycle job passed | Unity Editor, Play Mode, clean-machine import, or all-platform package acceptance |
| Godot | Community integration source and extension projects are present | Current release-specific engine/platform runtime qualification |
| Unreal | Community source material is present | UnrealBuildTool/UHT or runtime validation |
| Agent Brain | Middleware prototype, offline tests, deterministic 1,000-task suite and feedback-transfer benchmark are present | Live LLM quality, general capability improvement, production readiness |
| AL-MIZAN | Python evidence-assessment component with explicit limitations | Independent source authenticity or objective truth verification |

The presence of source, an example project, or a portable build is not equivalent to an engine Editor/Play Mode test on a named engine version and target platform.

## 6. Agent Brain current behavior

The current implementation provides TII-backed local persistence, lexical retrieval with optional host-supplied embedding ranking, bounded tool orchestration, an allowlisted tool registry, default human approval, expiring/version-bound approval requests, execution records, and storage namespacing hooks.

The host application must authenticate principals and enforce authorization. Storage namespacing is not an authorization boundary. Local file locking is not a distributed transaction system, and arbitrary external side effects are not guaranteed exactly-once.

Main CI #968 validates offline runtime contracts and deterministic suites. The live paired benchmark harness exists, but this run did not perform a live paired-model evaluation. A small exploratory live result, if separately reported, must remain explicitly preliminary and tied to its model, endpoint, task set, repetitions, and artifacts.

## 7. NPC Brain and AL-MIZAN boundaries

- The game/host is the action executor; SENTIENCE returns proposed decisions and consumes actual feedback.
- Universal NPC Adapter ABI v1 accepts its documented grid and scalar observation fields; it is not general-purpose perception for arbitrary entities, dialogue, continuous geometry, or arbitrary action schemas.
- Python NPCBrain persistence and Unity C# semantic-memory state are separate implementations. Do not transfer persistence claims from one to the other.
- The Unity C# semantic-memory store is bounded in-process state; no process-restart persistence contract is established for that store.
- AL-MIZAN's metadata assessment is not a semantic verdict. Without a configured semantic checker, claim verification can be capability-limited. Host-supplied verification flags and source labels do not prove source authenticity.

## 8. License, rights and distribution

The repository is public. The root `LICENSE` and Python package metadata declare MIT for project-owned material, subject to third-party terms. The Unity package has a separate package-level proprietary notice. These signals must not be collapsed into a statement that the entire repository or Python distribution is proprietary.

The intended future commercial model may use separately reviewed compiled deliverables and written commercial terms, but the current rights audit is incomplete. The bundled Linux x86_64 native library's provenance, complete chain of title, historical grants, third-party dependencies, and release-artifact SBOM remain open. See [Rights Audit](RIGHTS_AUDIT.md).

## 9. Commercial status

The internal target price ranges recorded in [Pricing Strategy](PRICING_STRATEGY.md) are planning assumptions, not validated market prices, active offers, or checkout configuration. Payment, invoicing, support operations, renewal, and automated license delivery are not implemented.

No paid production launch or general availability claim is supported by this evidence baseline.

## 10. Historical evidence policy

Keep historical experiment logs and reports intact so their provenance is preserved. Add a date, commit, environment, scenario, and evidence classification when reusing them. Never silently rewrite an old benchmark result to make it appear to have been measured on current main.

For the release gates, see [Release Checklist](../release/RELEASE_CHECKLIST.md). For architecture and constraints, see [Architecture](ARCHITECTURE.md) and [Known Limitations](KNOWN_LIMITATIONS.md).
