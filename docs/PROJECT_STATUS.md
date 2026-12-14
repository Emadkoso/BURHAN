# SENTIENCE Project Status and Evidence Baseline

**Documentation baseline:** 2026-12-14  
**CI-tested commit:** 21535e6d0642ba944047662a4d4955c1d5b88a80  
**CI baseline:** [Run #239](https://github.com/Emadkoso/Npc-brain-/actions/runs/49159843601), completed successfully.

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
| Python SDK | CI #239: Python 3.9, 3.10, 3.11 and 3.12 jobs succeeded | CI tested |
| Python distribution | Package build and release-archive install smoke jobs succeeded in CI #239 | CI tested |
| Native C++ core / C ABI | Native consumer and lifecycle checks are maintained; CI run #239 matrix does not replace a separate native release qualification | Native test process only |
| Unity portable C# core | Portable C# core job succeeded in CI #239 | Portable build/test only |
| Unity Editor and Play Mode | No current Unity Editor run is recorded in this CI baseline | Not runtime-verified |
| Unreal / Godot | Community source materials; no engine runtime validation | Source only |
| Agent Brain offline suite | CI includes deterministic offline contract checks; this does not test a live model | Offline runtime checks |
| Agent Brain live-model utility | Small historical paired probe exists; no broad, current held-out evaluation | Not established |
| NPC C# semantic memory | Bounded in-process structured facts; no persistence contract in this store | Runtime state only |
| Python NPC save/load | Python NPCBrain to_dict()/from_dict() API is documented | Implementation-specific persistence |

### CI #239 details

The run completed with overall conclusion **success**. The following jobs succeeded: portable-unity-core; Python SDK jobs for 3.9, 3.10, 3.11 and 3.12; Python distribution build; release archive install smoke; and previous TestPyPI release install verification.

The semantic-memory-holdout job was **skipped** in this run. Do not count it as passed or cite CI #239 as a fresh holdout result. The separate Vercel deployment check is not part of this CI conclusion.

## Proprietary licensing and rights audit

The repository visibility is **private**. The target model for new releases is fully proprietary and closed-source: compiled customer deliverables only, under a signed commercial agreement. The root LICENSE states this policy for SENTIENCE-owned material for which the Licensor holds the necessary rights.

This does not erase historical Apache-2.0 or AGPL-3.0 grants, third-party licenses, or file-level notices. A confirmed example is the Unity package at `sentience/bridges/unity/SentienceCognitiveAI/`: its nested LICENSE, NOTICE, package.json, and NPCBrain.cs header identify Apache-2.0 and ENTITY 8 / SENTIENCE Research. That package is not currently cleared as proprietary and must not be included in a fully proprietary distribution until the rights holder authorizes relicensing or the package is replaced/excluded. See [Rights Audit](RIGHTS_AUDIT.md). A file-by-file copyright, contributor, dependency, and provenance audit remains mandatory before a distribution can be represented as exclusively proprietary. Historical copies remain subject to the terms under which they were distributed. The customer-facing commercial agreement is a draft pending qualified legal review.

## Claims that are not established

- SENTIENCE is not a standalone language model and has not been shown to outperform general-purpose LLMs.
- No broad paired evaluation currently establishes that Agent Brain improves a model's reasoning or task success.
- A deterministic offline benchmark validates only the harness/runtime contracts it covers, not live provider behavior.
- Historical benchmark figures are specific to their recorded code, scenarios, hardware, seeds, and methodology. They are not universal performance guarantees.
- Portable C# compilation is not Unity Editor/Play Mode verification.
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
