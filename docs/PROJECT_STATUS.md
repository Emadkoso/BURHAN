# SENTIENCE Project Status and Evidence Baseline

**Documentation baseline:** 2026-12-18  
**Canonical branch:** `main`  
**Main HEAD reviewed:** `58472eb84d92f772373a1c30055d22475f56ab60`  
**Latest completed main CI inspected:** [Run #968](https://github.com/Emadkoso/Npc-brain-/actions/runs/50159547606) on the main HEAD above. Eight executable jobs passed; live GPT acceptance was skipped.  
**Documentation candidate:** [PR #114](https://github.com/Emadkoso/Npc-brain-/pull/114), head `8f863e6f47f8ccd94b930c47e616c39a4c52d8f9). Its latest inspected SENTIENCE CI run [#989](https://github.com/Emadkoso/Npc-brain-/actions/runs/50171164513) passed eight executable jobs; live GPT acceptance was skipped. Its Spy benchmark run [#108](https://github.com/Emadkoso/Npc-brain-/actions/runs/50171165144) passed. These are PR-branch checks, not main-branch results. PR #114 remains open and draft.

## ملخص بالعربية

هذه الصفحة هي المرجع الموحد لحالة المشروع والأدلة. يجب التمييز بين الكود الموجود، واختبارات CI، والاختبارات التي أبلغ عنها مالك المشروع، واعتماد الإصدار الفعلي. نجاح CI لا يعني اعتمادًا إنتاجيًا أو تحسنًا مثبتًا في قدرات نموذج لغوي.

## Product definition

SENTIENCE contains two distinct runtimes:

1. **NPC Brain:** local decision runtime for game NPCs. It processes structured observations and returns proposed decisions; the host game validates and executes actions.
2. **Universal Agent Brain:** middleware around a model supplied by the host application. It adds persistent TII-backed memory, retrieval, bounded tool orchestration, approval controls, and audit records. It is not itself a language model.

AL-MIZAN is an evidence-assessment component in the Python NPCBrain path. It does not independently authenticate sources or establish objective truth, and it is not a universal governance layer across every runtime.

Do not describe NPC Brain and Agent Brain as one model or claim that Agent Brain is equivalent to GPT, Claude, Gemini, or another foundation model.

## Current validation baseline

| Area | Current evidence | Classification / boundary |
|---|---|---|
| Python SDK | Main CI #968 passed Python 3.9, 3.10, 3.11 and 3.12 jobs | CI-tested on the named versions |
| Python distribution | Main CI #968 wheel/build and isolated install checks passed | Build/install tested; not every environment |
| Agent Brain offline runtime | Main CI #968 includes focused tests, deterministic 1,000-task suite, and verified-feedback transfer benchmark | Scripted/offline contract evidence; not live-model uplift |
| Agent Brain live model | Live GPT acceptance was skipped in main CI #968 | Live acceptance not established by that run |
| Native C++ / C ABI | Native source, consumer tests, and lifecycle checks exist | Exact platform release qualification must be recorded separately |
| Unity portable C# | C# semantic-memory lifecycle test passed in main CI #968 | Portable C# test; not Editor/Play Mode or built-player qualification |
| Unity Editor / Play Mode | Project owner reports the earlier Editor/Play Mode issues resolved | Owner-reported completion; independent logs/artifacts and built-player qualification are not attached here |
| Godot | Godot 2D bridge and extension source are present | Per-version/platform runtime and release qualification remain required |
| Unreal Engine 5 | Community plugin/source material exists | No UBT/UHT or runtime qualification established |
| NPC C# semantic memory | Bounded in-process structured facts | Do not claim persistence across process restarts without a verified serializer/restore contract |
| Python NPC save/load | Python NPCBrain `to_dict()/from_dict()` path exists | Separate implementation-specific persistence path |

### Main CI #968

The inspected main-branch workflow run completed successfully on commit `58472eb84d92f772373a1c30055d22475f56ab60`. Eight executable jobs passed, covering the Python SDK matrix, distribution build/install checks, and the C# semantic-memory lifecycle check.

The live GPT acceptance job was **skipped** because live credentials were not available to that workflow. A skipped job is not a pass and does not establish live-model behavior.

### PR #114 documentation-candidate CI

PR #114 is a documentation and package-metadata alignment proposal; it does not modify runtime source or license grants. On its inspected head `8f863e6f47f8ccd94b930c47e616c39a4c52d8f9`, SENTIENCE CI #989 passed eight executable jobs and skipped live GPT acceptance. Spy benchmark run #108 passed. These results apply only to that PR head and do not change the evidence status of `main` until the PR is reviewed and merged.

### Engine runtime status

The project owner reports that Unity Editor and Play Mode issues have been resolved. This is recorded as owner-reported completion; it is not represented as an independently inspected test artifact. Built-player and platform-specific release qualification remain separate gates.

The Godot 2D bridge and extension source are present, but this does not establish qualification for every Godot version, platform, or 3D integration. Unreal remains source-only without engine build/runtime evidence.

## Open-source licensing and paid-services model

The project owner selected **open source + paid services** on 2026-12-18. The repository-root LICENSE and Python package metadata declare MIT for project-owned material. Third-party components, bundled binaries, assets, and separately noticed files remain under their own terms.

The Unity package currently carries a separate proprietary LICENSE/NOTICE. Its relationship to root MIT, historical Apache-2.0 grants, public source availability, and previous distributions remains unresolved. Do not claim the entire repository or Unity package is uniformly open source until qualified review resolves the boundary. Do not remove or rewrite existing license notices as a shortcut.

The intended revenue streams are integration, custom adapters, engineering/customization, maintenance/support, training, and consulting—not exclusive access to MIT-covered code. These services are not yet commercially launched; contracting, invoicing, support operations, and service capacity are not established by the available evidence. Any future customer contract and financial/legal commitments require a legally authorized adult/business operator and qualified legal review.

The full rights audit remains incomplete: file-level chain-of-title, historical distribution review, native binary provenance, dependency/SBOM resolution, and exact deliverable inspection remain open. No paid proprietary software release, exclusive license, or closed-source package is authorized under the adopted model.

See [Service Business Model](SERVICE_BUSINESS_MODEL.md), [Commercial Product Plan](COMMERCIAL_PRODUCT_PLAN.md), and [Rights Audit](RIGHTS_AUDIT.md).

## Published release inventory

- `v1.5.2` is published as a GitHub release without attached binary assets.
- `v1.0.1` is a historical release with a ZIP asset. Its old title and included commercial-license materials do not establish that the archive is rights-cleared under the current model. Preserve the artifact and prior recipient rights; include it in the historical distribution and rights review.
- The current release manifest remains `publish_ready: false`.

## Claims that are not established

- SENTIENCE is not a standalone language model and has not been shown to outperform general-purpose LLMs.
- No broad held-out paired live-model evaluation currently establishes that Agent Brain improves a model's general reasoning or task success.
- A deterministic offline benchmark validates only the runtime contracts it covers, not live provider behavior or autonomous learning.
- Historical benchmark figures are specific to their source revision, scenarios, hardware, seeds, and methodology; they are not universal performance guarantees.
- The synthetic 200-NPC measurement is group simulation throughput, not rendered Unity FPS.
- Portable C# compilation is not Unity Editor, Play Mode, or built-player acceptance.
- Godot source is not proof of 3D support or cross-platform release qualification.
- Unreal source files are not proof of a working engine integration.
- A successful CI run is not production-readiness certification.
- A public repository or a release asset is not proof of complete rights clearance.

## Documentation authority

Use these files as canonical references:

- [Architecture](ARCHITECTURE.md) — system boundaries and component relationships.
- [API Reference](API_REFERENCE.md) — public API contracts.
- [Universal Agent Brain](UNIVERSAL_AGENT_BRAIN.md) — Agent runtime behavior and host responsibilities.
- [Agent Brain Evaluation Protocol](AGENT_BRAIN_EVALUATION_PROTOCOL.md) — evaluation design and acceptance criteria.
- [Compatibility Matrix](COMPATIBILITY_MATRIX.md) — supported targets and validation evidence.
- [Known Limitations](KNOWN_LIMITATIONS.md) — current limitations and unverified work.
- [Rights Audit](RIGHTS_AUDIT.md) — component licensing and distribution constraints.
- [Service Business Model](SERVICE_BUSINESS_MODEL.md) — adopted commercial model.
- [Performance and Scalability Report](PERFORMANCE_SCALABILITY_REPORT.md) — historical measurements and methodology.
- [ABI and Lifecycle Reference](ABI_LIFECYCLE_REFERENCE.md) — native ABI and decision lifecycle.

The root CHANGELOG.md is the canonical change history. docs/CHANGELOG.md is historical material and must not become a competing source of release truth.

## Update policy

When a validation claim changes, update this page and the relevant detailed reference in the same change set. Record the exact commit SHA, workflow run, job outcome, target, and whether a check was skipped. Keep owner-reported checks distinct from independent evidence. Keep historical measurements labeled as historical; do not silently promote them to current results.
