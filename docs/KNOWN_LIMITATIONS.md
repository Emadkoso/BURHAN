# Known Limitations and Compatibility Boundaries

**Current baseline:** 2026-12-18. See [Project Status](PROJECT_STATUS.md) for the canonical evidence baseline. This document distinguishes source availability, automated tests, owner-reported runtime checks, and release qualification.

## 1. Integration classification

| Integration | Source present | Evidence available | Remaining boundary |
|---|---:|---|---|
| Python NPC Brain | Yes | Main CI #968 Python matrix and package checks passed | Application-specific integration and deployment testing remain required |
| Native C++ / C ABI | Yes | Native consumer and lifecycle tests are maintained | Exact target-platform release qualification is separate |
| Unity | Yes | Runtime bridge and C# lifecycle checks; owner reports Editor/Play Mode issues resolved | Independent Editor/Play Mode artifacts and built-player/platform qualification are not recorded in the current release evidence |
| Godot | Yes | Godot 2D bridge and extension source are present | Per-version, per-platform runtime and release qualification must be recorded; documented bridge is 2D-oriented |
| Unreal Engine 5 | Yes | Community plugin/source materials | No UnrealBuildTool/UHT or runtime qualification is established |

A source tree, portable build, or automated unit test is not a substitute for testing the exact engine version, project, and target platform.

## 2. NPC Brain limitations

- The host game remains responsible for action validation, permissions, movement, physics, collision, animation, combat, and execution.
- Universal NPC Adapter ABI v1 accepts its documented grid and scalar fields. It is not arbitrary entity perception, dialogue understanding, continuous geometry, or arbitrary game-specific action schemas.
- Same-handle native adapter calls must be externally serialized.
- A cancellation request is not proof that a host action has stopped; the host must return actual terminal feedback.
- The C# `SemanticMemoryStore` contains bounded in-process structured facts. Do not represent those facts as persistent across process restarts without a separately verified serializer/restore contract.
- Python NPCBrain save/load behavior is a separate implementation path and must not be generalized to the Unity C# store.
- Benchmark figures are tied to their source revision, scenarios, seeds, hardware, and measurement setup. They are not universal performance guarantees.

## 3. Agent Brain limitations

- Agent Brain wraps a host-supplied model; it is not a standalone LLM and does not train or replace one.
- Lexical retrieval is the default. Embedding-assisted ranking is optional and requires a configured host callback/provider.
- Local snapshot persistence and file locking do not provide distributed transactions or distributed locks.
- Storage namespacing does not authenticate users or authorize access. The host must derive tenant/user identities from authenticated principals and enforce authorization.
- A tool allowlist and approval workflow do not make an unsafe handler safe. The host owns handler design, identity, approval UI, credentials, and external side effects.
- Interrupted external side effects may be indeterminate; exactly-once execution is not guaranteed for arbitrary tools.
- Offline scripted suites validate bounded runtime contracts, not general live-model reasoning uplift. The live GPT acceptance job was skipped in the cited main CI baseline.

## 4. AL-MIZAN and evidence limits

- AL-MIZAN evaluates supplied evidence and metadata according to configured policy; it does not independently authenticate a source or establish objective truth.
- A host-provided `verified=True` flag is an attestation, not proof.
- Confidence values are metadata, not calibrated probabilities unless separately calibrated and validated.
- Self-critique by the same model is not independent verification.
- Without a configured semantic checker, some claim-evidence assessments are capability-limited or uncertain rather than factual verdicts.
- The inspected AL-MIZAN integration is in the Python NPCBrain path; do not claim equivalent governance in Unity C# or Universal Agent Brain.

## 5. CI interpretation

Main CI [#968](https://github.com/Emadkoso/Npc-brain-/actions/runs/50159547606) on `58472eb84d92f772373a1c30055d22475f56ab60` passed eight executed jobs; live GPT acceptance was skipped. This is not a production certification.

PR [#110](https://github.com/Emadkoso/Npc-brain-/pull/110) and PR [#113](https://github.com/Emadkoso/Npc-brain-/pull/113) propose separate native-workflow trigger and concurrency changes; neither is part of main until merged and validated against the resulting combined workflow.

A passing CI run validates only its executed jobs. A skipped job is not a pass. A failed PR job is not automatically evidence that main is broken.

## 6. Distribution and services limitations

- Root `LICENSE` and Python package metadata declare MIT for project-owned material; the Unity package has a separate proprietary notice. Review [Rights Audit](RIGHTS_AUDIT.md) before making distribution or ownership claims.
- The bundled Unity native library is Linux x86_64; do not infer Windows/macOS Unity package support from source or metadata alone.
- Full file-level chain-of-title, native binary provenance, dependency/SBOM, and historical-distribution reviews remain incomplete.
- The adopted business model is open source + paid services. It does not create exclusivity over MIT-covered code.
- Paid services are not yet established as an operating business: no verified checkout, billing, invoicing, support operation, or production SLA is in place.
- Any future paid engagement requires a legally authorized adult/business operator and qualified legal review; this document is not a contract or offer.
- No component is certified for production safety-critical use.

See [Project Status](PROJECT_STATUS.md), [Architecture](ARCHITECTURE.md), and [Rights Audit](RIGHTS_AUDIT.md) for the detailed boundaries.
