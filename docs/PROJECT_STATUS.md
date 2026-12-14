# SENTIENCE Project Status and Evidence Baseline

**Documentation baseline:** 2026-12-14  
**Latest main code-validation commit:** `a4274113c888efc07cb2051e66060edf1db771fd`  
**Latest main CI baseline:** [Run #308](https://github.com/Emadkoso/Npc-brain-/actions/runs/49274804975), completed successfully with 8 active jobs; semantic-memory-holdout was skipped.  
**Latest PR #50 validation:** [Run #307](https://github.com/Emadkoso/Npc-brain-/actions/runs/49274639830), current PR head `763fd93f93e65903b4f268f15464c68845b49073`, all 9 jobs succeeded.

## ملخص بالعربية

هذه الصفحة هي المرجع الموحد لحالة المشروع والتحقق. نجاح CI يعني نجاح الوظائف التي شغّلها ذلك المسار فقط؛ ولا يعني اعتمادًا إنتاجيًا أو تشغيلًا داخل Unity Editor أو تحسنًا مثبتًا في قدرات نموذج لغوي.

## Product definition

SENTIENCE contains two distinct runtimes:

1. **NPC Brain:** local, deterministic game-NPC decision runtime. Its core decision path does not require an LLM.
2. **Universal Agent Brain:** model-agnostic middleware around a model supplied by the host application. It adds memory, retrieval, bounded tool orchestration, approvals, audit records, and persistence. It is not itself an LLM. AL-MIZAN is a separate evidence-assessment component integrated into the Python NPCBrain path, not a general Agent Brain or Unity C# governance layer.

Do not describe the two paths as one model or claim that Agent Brain is equivalent to GPT, Claude, Gemini, or another language model.

## Current validation baseline

| Area | Current evidence | Classification |
|---|---|---|
| Python SDK | Main CI #308 and PR #50 CI #307: Python 3.9, 3.10, 3.11 and 3.12 jobs succeeded | CI tested |
| Python distribution | Package build and release-archive install smoke jobs succeeded in main CI #308 and PR #50 CI #307 | CI tested |
| Native C++ core / C ABI | Native consumer and lifecycle checks are maintained; CI run #239 matrix does not replace a separate native release qualification | Native test process only |
| Unity portable C# core | Portable C# core job succeeded in main CI #308 and PR #50 CI #307 | Portable build/test only |
| Unity existing-NPC sample | Package Manager sample now contains a concrete grid/XZ NavMesh observation + executor adapter; source-reviewed only | Source only; not runtime-verified |
| Unity Editor and Play Mode | No current Unity Editor run is recorded in this CI baseline | Not runtime-verified |
| Unreal / Godot | Community source materials; no engine runtime validation | Source only |
| Agent Brain offline suite | CI includes deterministic offline contract checks; this does not test a live model | Offline runtime checks |
| Agent Brain live-model utility | Current CI validates the paired benchmark CLI and runs an offline scripted probe; it does not execute a live paired-model comparison | Not established |
| NPC C# semantic memory | Bounded in-process structured facts; no persistence contract in this store | Runtime state only |
| Python NPC save/load | Python NPCBrain to_dict()/from_dict() API is documented | Implementation-specific persistence |

### Main CI #308 details

The run completed with overall conclusion **success** on main commit `a4274113c888efc07cb2051e66060edf1db771fd`. Eight active jobs succeeded: portable-unity-core; Python SDK jobs for 3.9, 3.10, 3.11 and 3.12; Python distribution build; release archive install smoke; and previous TestPyPI release install verification.

The semantic-memory-holdout job was **skipped** in this main-branch run. Do not count it as passed or cite CI #308 as a fresh holdout result.

### PR #50 CI #307 details

PR #50's current head `763fd93f93e65903b4f268f15464c68845b49073` completed all nine jobs successfully, including the latest Wilcoxon fallback regression test and a semantic-memory diagnostic. The diagnostic reported `passed=true` and `semantic_answerability_gate_passed=true`, but `release_gate_passed=false`; its source explicitly labels the 100-query dataset previously inspected and not a blind holdout. The 40-request host-LLM verifier sample is bounded and is not a calibrated probability model. PR #50 remains open and unmerged.

### PR #49 Unity status

PR #49 contains Unity interaction-handler lifecycle changes and EditMode test source. No GitHub Actions run was found for its current head during the latest review. Its Vercel deployment status is not a Unity test result. Unity Editor Test Runner, Play Mode, and a real game build remain unverified. PR #49 remains open and currently reports `mergeable=false`; do not merge until the branch/base conflict state is resolved and the Unity tests are executed.

## Proprietary licensing and rights audit

The repository visibility is **public** at the project owner's request to enable development access. Public visibility makes the source readable and forkable; it does not by itself grant a permissive reuse license. The target model for new releases remains fully proprietary and closed-source for rights-cleared SENTIENCE-owned components: compiled customer deliverables only, under a signed commercial agreement. Do not treat the current public repository as confidential or as a trade secret. The root LICENSE states this policy for SENTIENCE-owned material for which the Licensor holds the necessary rights.

The rights holder confirmed that ENTITY 8 / SENTIENCE Research and the Unity package rights belong to them in full and authorized proprietary designation for new distributions. Accordingly, the Unity package LICENSE, NOTICE, package metadata, and all 19 C# source headers have been aligned with the proprietary policy. This does not retroactively revoke any Apache-2.0 rights granted to prior recipients. See [Rights Audit](RIGHTS_AUDIT.md). A Package Manager sample for an existing grid-aligned NavMesh NPC now demonstrates observation capture, movement submission, cancellation, and terminal feedback. It is source-level only; no Unity Editor/Play Mode/player execution has been recorded. The sample is intentionally limited and is not a universal NPC controller. The package's bundled native binary provenance, complete repository ownership, dependencies, and release artifacts still require review. A targeted default-branch code search for common credential patterns returned no matches, but a complete Git-history secret scan has not been completed. Historical copies remain subject to the terms under which they were distributed. The customer-facing commercial agreement is a draft pending qualified legal review.

## Claims that are not established

- SENTIENCE is not a standalone language model and has not been shown to outperform general-purpose LLMs.
- No broad paired live-LLM evaluation currently establishes that Agent Brain improves a model's reasoning or task success. The benchmark CLI is validated, but the live comparison itself has not been run in current CI.
- A deterministic offline benchmark validates only the harness/runtime contracts it covers, not live provider behavior.
- Historical benchmark figures are specific to their recorded code, scenarios, hardware, seeds, and methodology. They are not universal performance guarantees.
- The current synthetic 200-NPC smoke benchmark measured approximately 23.25 group simulation ticks per second for 50 ticks; the output field name `fps_impact_at_200_npc` is misleading and this is not rendered Unity FPS.
- Portable C# compilation is not Unity Editor/Play Mode verification.
- The new existing-NPC NavMesh sample is source-reviewed only until imported and run in Unity Editor/Play Mode.
- Source files for Unreal and Godot are not proof of working engine integrations.
- A successful CI run is not a production-readiness certification.

## Documentation authority

Use these files as canonical references:

- [Architecture](ARCHITECTURE.md) — system boundaries and component relationships.
- [API Reference](API_REFERENCE.md) — public API contracts.
- [Universal Agent Brain](UNIVERSAL_AGENT_BRAIN.md) — Agent runtime behavior and host responsibilities.
- [Agent Brain Evaluation Protocol](AGENT_BRAIN_EVALUATION_PROTOCOL.md) — evaluation design and acceptance criteria.
- [Compatibility Matrix](COMPATIBILITY_MATRIX.md) — supported targets and evidence classifications.
- [Known Limitations](KNOWN_LIMITATIONS.md) — current limitations and unverified work.
- [Performance and Scalability Report](PERFORMANCE_SCALABILITY_REPORT.md) — historical measurements and methodology.
- [ABI and Lifecycle Reference](ABI_LIFECYCLE_REFERENCE.md) — native ABI and decision lifecycle.

The root CHANGELOG.md is the canonical change history. docs/CHANGELOG.md is a historical summary and must not become a competing source of release truth.

## Update policy

When a validation claim changes, update this page and the relevant detailed reference in the same change set. Record the commit SHA, workflow run, job outcome, and whether a check was skipped. Keep historical measurements labeled as historical; do not silently promote them to current results.
