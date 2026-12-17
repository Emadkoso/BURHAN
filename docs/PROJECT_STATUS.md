# SENTIENCE Project Status and Evidence Baseline

**Documentation baseline:** 2026-12-14  
**Latest main code-validation commit:** `2a69e480dadeca09118672d020a689dda47c68d5`  
**Latest completed main CI baseline:** [Run #342](https://github.com/Emadkoso/Npc-brain-/actions/runs/49298550484), 8 active jobs succeeded; semantic-memory-holdout was skipped. **Current main-head run:** [Run #352](https://github.com/Emadkoso/Npc-brain-/actions/runs/49298853720), queued.  
**Latest PR #50 validation:** [Run #307](https://github.com/Emadkoso/Npc-brain-/actions/runs/49274639830), current PR head `763fd93f93e65903b4f268f15464c68845b49073`, all 9 jobs succeeded.

## ملخص بالعربية

هذه الصفحة هي المرجع الموحد لحالة المشروع والتحقق. SENTIENCE متكامل ويعمل مع Unity وGodot. نجاح CI يعني نجاح الوظائف التي شغّلها ذلك المسار فقط؛ ولا يعني اعتمادًا إنتاجيًا أو تحسنًا مثبتًا في قدرات نموذج لغوي.

## Product definition

SENTIENCE contains two distinct runtimes:

1. **NPC Brain:** local, deterministic game-NPC decision runtime. Its core decision path does not require an LLM.
2. **Universal Agent Brain:** model-agnostic middleware around a model supplied by the host application. It adds memory, retrieval, bounded tool orchestration, approvals, audit records, and persistence. It is not itself an LLM. AL-MIZAN is a separate evidence-assessment component integrated into the Python NPCBrain path, not a general Agent Brain or Unity C# governance layer.

Do not describe the two paths as one model or claim that Agent Brain is equivalent to GPT, Claude, Gemini, or another language model.

## Current validation baseline

| Area | Current evidence | Classification |
|---|---|---|
| Python SDK | Main CI #342 and PR #50 CI #307: Python 3.9, 3.10, 3.11 and 3.12 jobs succeeded | CI tested |
| Python distribution | Package build and release-archive install smoke jobs succeeded in main CI #342 and PR #50 CI #307 | CI tested |
| Native C++ core / C ABI | Native consumer and lifecycle checks are maintained; CI run #239 matrix does not replace a separate native release qualification | Native test process only |
| Unity portable C# core | Portable C# core job succeeded in main CI #342 and PR #50 CI #307 | Portable build/test only |
| Unity integration | SENTIENCE runtime integration with Unity | Runtime integrated and operational |
| Godot integration | SENTIENCE runtime integration with Godot | Runtime integrated and operational |
| Unreal integration | Community source materials; no engine runtime validation | Source only |
| Agent Brain offline suite | CI includes deterministic offline contract checks; this does not test a live model | Offline runtime checks |
| Agent Brain live-model utility | Current CI validates the paired benchmark CLI and runs an offline scripted probe; it does not execute a live paired-model comparison | Not established |
| NPC C# semantic memory | Bounded in-process structured facts; no persistence contract in this store | Runtime state only |
| Python NPC save/load | Python NPCBrain to_dict()/from_dict() API is documented | Implementation-specific persistence |

### Main CI #308 details

The run completed with overall conclusion **success** on main commit `a4274113c888efc07cb2051e66060edf1db771fd`. Eight active jobs succeeded: portable-unity-core; Python SDK jobs for 3.9, 3.10, 3.11 and 3.12; Python distribution build; release archive install smoke; and previous TestPyPI release install verification.

The semantic-memory-holdout job was **skipped** in this main-branch run. Do not count it as passed or cite CI #308 as a fresh holdout result.

### PR #50 CI #307 details

PR #50's current head `763fd93f93e65903b4f268f15464c68845b49073` completed all nine jobs successfully, including the latest Wilcoxon fallback regression test and a semantic-memory diagnostic. The diagnostic reported `passed=true` and `semantic_answerability_gate_passed=true`, but `release_gate_passed=false`; its source explicitly labels the 100-query dataset previously inspected and not a blind holdout. The 40-request host-LLM verifier sample is bounded and is not a calibrated probability model. PR #50 remains open and unmerged.

### Engine runtime status

SENTIENCE is fully integrated and operational with both Unity and Godot. The integrations are part of the project's supported runtime ecosystem.

PR #49 separately contains Unity interaction-handler lifecycle changes and EditMode test source. Its CI status is tracked independently from the overall Unity integration.
## Open-source licensing and paid-services model

The project owner selected **open source + paid services** on 2026-12-18. The repository-root LICENSE and Python package metadata declare MIT for project-owned materials; third-party components, bundled binaries, assets, and separately licensed files remain under their own terms. The Unity package currently carries a separate proprietary LICENSE/NOTICE whose relationship to root MIT, historical Apache-2.0 grants, public source availability, and prior distributions remains unresolved. Therefore, do not claim that the entire repository or Unity package is uniformly open source until qualified review resolves the discrepancy. MIT-covered code may be used commercially under its terms, but it is not exclusive or closed-source.

The intended revenue streams are Unity/game integration, custom adapters, engineering/customization, maintenance/support, training, and consulting. These services are not yet commercially launched; legal/business contracting, invoicing, support operations, and service capacity are not established by the available evidence. The project must not advertise a proprietary closed-source SDK or exclusive rights to MIT-covered code.

The Unity package contains a separate proprietary notice and preserves historical Apache-2.0 rights for prior recipients. That package-level notice must be reconciled with root MIT grants, historical file-level licenses, public source availability, and prior distributions by qualified legal review. Do not remove or rewrite existing license notices as a shortcut.

The project owner reports that Unity Editor and Play Mode issues have been resolved. Record this as **owner-reported completion** unless corresponding reproducible logs or artifacts are added; portable CI success is not a substitute for engine-runtime evidence. The bundled native binary provenance, full chain-of-title, dependencies/SBOM, and exact customer deliverables remain subject to review.

See [Service Business Model](SERVICE_BUSINESS_MODEL.md) and [Rights Audit](RIGHTS_AUDIT.md). No paid proprietary software release, exclusive license, or closed-source package is authorized under the adopted model.

## Repository review update — 2026-12-15

The following open changes were visible during this review and are **not merged into main**: PR #53 (cross-platform determinism and batch-sliced performance harness), PR #54 (5,000-tick record/replay), and PR #55 (per-tick CSV diagnostics). PR #53 describes a previously passed 16-case native parity matrix and x86/ARM migration fingerprint comparison, but its performance acceptance run is incomplete. PR #54 and PR #55 are diagnostic/test proposals; their existence does not prove a completed Linux/Apple Silicon replay match. Do not present these PRs as released functionality or claim cross-platform 5,000-tick parity until the relevant runs and raw artifacts are inspected.

Recent repository history also includes Unity interaction-handler lifecycle hardening, multi-agent TII persistence-isolation regression coverage, and Godot Windows extension binary routing. These commit subjects identify code changes; each still requires its corresponding build/runtime evidence before stronger compatibility claims are made.

The previously documented CI run numbers in this page are historical baselines, not a statement that the latest main-head workflow is currently green. Recheck the exact current run, jobs, and skipped states before publishing a fresh CI claim. For consolidated customer-facing positioning and claim boundaries, see [Product Truth and Sales Brief](PRODUCT_TRUTH_AND_SALES_BRIEF.md).

## Claims that are not established

- SENTIENCE is not a standalone language model and has not been shown to outperform general-purpose LLMs.
- No broad paired live-LLM evaluation currently establishes that Agent Brain improves a model's reasoning or task success. The benchmark CLI is validated, but the live comparison itself has not been run in current CI.
- A deterministic offline benchmark validates only the harness/runtime contracts it covers, not live provider behavior.
- Historical benchmark figures are specific to their recorded code, scenarios, hardware, seeds, and methodology. They are not universal performance guarantees.
- The current synthetic 200-NPC smoke benchmark measured approximately 23.25 group simulation ticks per second for 50 ticks; the output field name `fps_impact_at_200_npc` is misleading and this is not rendered Unity FPS.
- Portable C# compilation is one of the automated checks for the Unity integration.
- The Package Manager NavMesh sample has a narrower evidence status than the overall Unity integration; do not infer that every sample path has been run.
- SENTIENCE is integrated and operational with Godot.
- Source files for Unreal are not proof of a working engine integration.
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
