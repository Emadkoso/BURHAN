# BURHAN Project Status and Evidence Baseline

**Documentation baseline:** 2026-12-20  
**Product identity:** BURHAN (formerly SENTIENCE; legacy package, namespace, and source paths may still use `sentience`).  
**Canonical branch:** `main`  
**Current release:** [v2.0.0](https://github.com/Emadkoso/BURHAN/releases/tag/v2.0.0)  
**Latest verified main baseline available to this documentation update:** `e9ebbd43431ad18ff19d6025b11424955eb3da8b` (merge of PR #209).  
**Latest inspected CI evidence:** PR #140 head `9dd82b7...` passed BURHAN CI, Offline Validation, and the causal-pilot workflow's PR checks. The live-provider job was skipped for the PR event, as expected. These are checks on the PR head, not a new live-provider execution on the current main commit.

## ملخص بالعربية

هذه الصفحة هي المرجع الموحد لحالة BURHAN. تفرّق بين وجود الشيفرة، ونجاح الاختبارات الآلية، والعروض التي شغّلها مالك المشروع، واعتماد التكامل داخل محرك اللعبة. لا يُعدّ نجاح CI أو وجود صورة تشغيل اعتماداً إنتاجياً شاملاً.

## Product definition

BURHAN is a local-first cognitive runtime and evidence-oriented toolkit with two distinct integration paths:

1. **NPC Brain:** a local decision runtime for game NPCs. It consumes structured observations and proposes decisions; the host game validates and executes actions.
2. **Universal Agent Brain:** middleware around a model supplied by the host application. It adds persistent memory, retrieval, bounded tool orchestration, approval controls, and audit records. It is not itself a foundation model.

**AL-MIZAN** evaluates supplied evidence and provenance metadata under configured policy. It does not independently authenticate sources, establish objective truth, or operate as a universal governance layer across every runtime.

Do not describe BURHAN as a replacement for GPT, Claude, Gemini, or another foundation model.

## Current validation baseline

| Area | Current evidence | Classification / boundary |
|---|---|---|
| Python SDK | CI checks cover supported Python versions, including 3.9 and 3.12 | Automated CI evidence for the tested matrix |
| Python distribution | Wheel/source build and isolated installation checks have passed in CI | Build/install tested; not every environment |
| Agent Brain offline runtime | Offline suites and runtime contract tests are maintained | Scripted contract evidence; not general live-model uplift |
| Agent Brain live model | Causal-memory pilot run #12 reported 20/20 PASS (A/B/C/D 5/5 each), Qwen 3.8 27B via Cerebras, 8,882 tokens | One bounded live pilot; not broad held-out generalization or proof of causal internal use |
| Native C++ / C ABI | Native source, consumer tests, and lifecycle checks exist | Native test evidence; target-specific release qualification remains separate |
| Unity portable C# | C# lifecycle and snapshot tests pass in CI | Portable .NET evidence; not equivalent to Unity Editor, Play Mode, or exported-player validation |
| Unity runtime demo | Owner-provided Unity 2021.3.45f1 screenshot shows a 15-NPC stress-test run reporting 15/15 goals, 15/15 keys, zero failures, and 0.28 ms total frame tick for 15 brains | Owner-provided visual runtime evidence for that demo run; not an independently reproduced benchmark or production guarantee |
| Unity package/integration | Owner-confirmed Unity Editor demo run after PR #209: project opened, Play ran without Console errors, three NPCs spawned and acted, Quaternion warning disappeared, and the simulation stopped after all NPC goals were reached | **Demo runtime accepted for the tested project/configuration**; this does not certify every Unity version, platform, native-plugin path, or exported player |
| Godot runtime demo | Owner-provided Godot 4 demo screenshot shows three NPC status panels and a running scene | Owner-provided visual runtime evidence for that demo; not platform-wide or 3D qualification |
| Godot integration | GDExtension and GDScript bridge source are present; documented bridge targets Node2D / CharacterBody2D | 2D integration path present; 3D path and target matrix are not established |
| Unreal Engine | Community source/tutorial material exists | Source-level only; no engine build/runtime qualification established |

### Agent Brain live pilot boundary

The reported 20-trial pilot tested four bounded arms:
- A: trusted stored-and-reloaded fact recall.
- B: empty-memory abstention control.
- C: explicit correction/supersession.
- D: rejection of provenance-tagged untrusted evidence by the configured AL-MIZAN gate.

The result was reported as 20/20 passing, with five trials per arm. It does **not** establish autonomous source-authenticity discovery, dense semantic retrieval quality, broad model uplift, or independently observable causal use of a memory record. The pilot's D arm tests an existing provenance gate.

## Unity and Godot release status

The project has working engine integration implementations and owner-provided runtime demonstrations. The Unity demo runtime has now also been explicitly confirmed by the owner after the PR #209 update. These results establish the tested demo path, not a complete production support matrix.

**Unity:** the owner-provided screenshot identifies Unity 2021.3.45f1 and reports a 15-NPC scenario passing. The repository also contains a Unity package, runtime bridge, sample adapter, portable C# tests, and snapshot DTO contract. The tested Unity demo path is accepted as working. Remaining release qualification is narrower and target-specific: confirm the intended distribution archive contents, native-plugin loading/fallback and exported-player execution for each platform that will be advertised. These are not reasons to repeat the already successful demo run.

**Godot:** the owner-provided screenshot shows a Godot 4 demo with Guard, Scout, and Runner status. The repository contains a GDExtension and GDScript bridge. The documented typed attachment is 2D-oriented (`Node2D` / `CharacterBody2D`); a `Node3D` / `CharacterBody3D` adapter is not established. Production qualification requires a clean import, headless and graphical run, exported-project execution, native extension loading/fallback, lifecycle tests, and a declared OS/architecture/version matrix.

Do not claim all Unity or Godot versions, platforms, 3D workflows, or exported builds are supported until each is tested and its artifacts are retained.

## CI evidence policy

- A CI result applies to the exact commit and jobs that ran.
- A skipped job is not a pass.
- Portable .NET tests do not prove Unity Editor or Play Mode behavior.
- A Godot extension compile does not prove that a project imports, loads, and runs correctly in the target editor and exported game.
- Owner-provided screenshots are labeled as owner-provided runtime evidence, not independent qualification.
- Historical benchmark results retain their original scenarios, hardware, seeds, source revision, and measurement method.

## Licensing and distribution

The root project and Python package declare MIT for project-owned material. The Unity package has a separate proprietary LICENSE/NOTICE whose relationship to root MIT, historical Apache-2.0 grants, public source availability, and prior distributions remains unresolved. Third-party components, assets, binaries, and separately noticed files retain their own terms.

The adopted direction is open source plus paid engineering services, not exclusive control over MIT-covered source. The rights audit remains incomplete: file-level chain of title, historical distribution review, native binary provenance, resolved dependency/SBOM inventory, and exact deliverable inspection remain open. Do not promise a commercial deliverable, exclusive license, production SLA, or paid support before the legal, technical, and operational gates are closed. Any commercial arrangement requires a legally authorized business operator and qualified legal review.

See [Rights Audit](RIGHTS_AUDIT.md), [Commercial Technical Audit](COMMERCIAL_TECHNICAL_AUDIT.md), and [Service Business Model](SERVICE_BUSINESS_MODEL.md).

## Published release inventory

- [v2.0.0](https://github.com/Emadkoso/BURHAN/releases/tag/v2.0.0) is the current public release.
- Do not infer that a source release includes ready-to-use binaries for every OS, architecture, or engine.
- Historical releases and archives remain subject to the rights and provenance review.
- The current release manifest and commercial readiness gates must be checked before promising downloadable production packages.

## Claims not established

- BURHAN is not a standalone language model and has not been shown to outperform general-purpose LLMs.
- The bounded 20/20 live pilot is not broad evidence of general Agent Brain uplift.
- AL-MIZAN does not independently prove source authenticity or objective truth.
- The confirmed Unity Editor demo establishes readiness for the tested demo configuration, not a production-ready package for every Unity target or exported-player environment.
- A Godot 4 screenshot does not establish all Godot versions, platforms, or 3D support.
- The Unity 15-NPC timing is a result shown by that demo run, not a hardware-independent performance guarantee.
- Portable C# compilation is not Unity Editor, Play Mode, or built-player acceptance.
- A successful CI run is not production-readiness certification.
- Public availability is not proof of complete rights clearance.

## Documentation authority

- [Architecture](ARCHITECTURE.md) — system boundaries.
- [API Reference](API_REFERENCE.md) — public API contracts.
- [Compatibility Matrix](COMPATIBILITY_MATRIX.md) — supported targets and evidence classes.
- [Known Limitations](KNOWN_LIMITATIONS.md) — limitations and unverified work.
- [Unity Developer Onboarding](UNITY_DEVELOPER_ONBOARDING.md) — Unity integration path.
- [Godot Existing-NPC Tutorial](community/GODOT_EXISTING_NPC_TUTORIAL.md) — Godot integration path.
- [Rights Audit](RIGHTS_AUDIT.md) — component licensing and distribution constraints.

The root CHANGELOG.md is the canonical change history. `docs/CHANGELOG.md` is historical material.

## Update policy

When evidence changes, update this page and the affected engine guide/matrix in the same change set. Record exact commit, engine version, OS/architecture, test command, exit code, and retained artifacts. Keep owner-reported evidence separate from independently reproducible results.
