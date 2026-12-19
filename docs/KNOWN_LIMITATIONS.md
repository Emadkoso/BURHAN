# BURHAN Known Limitations and Compatibility Boundaries

**Current baseline:** 2026-12-18. See [Project Status](PROJECT_STATUS.md) for the canonical evidence baseline. BURHAN was previously named SENTIENCE; legacy package names, namespaces, and paths may remain.

## 1. Integration classification

| Integration | Source present | Evidence available | Remaining boundary |
|---|---:|---|---|
| Python NPC Brain | Yes | Python CI matrix and package checks | Application-specific integration/deployment testing remains required |
| Native C++ / C ABI | Yes | Native consumer and lifecycle tests | Exact target-platform packaging/loading qualification is separate |
| Unity | Yes | Owner-confirmed Editor run after PR #209: three NPCs spawned and acted, clean Console, normalized camera warning absent, and simulation stopped after all goals were reached; package/bridge and portable C# tests also exist | Tested demo configuration accepted; native load/fallback and exported-player qualification remain target-specific |
| Godot | Yes | GDExtension/GDScript source and owner-provided Godot 4 three-NPC demo screenshot | Exact minor version/platform/export qualification remains; documented typed bridge is 2D-oriented |
| Unreal Engine | Yes | Community plugin/tutorial source | No UBT/UHT or runtime qualification established |

A source tree, screenshot, portable build, or automated unit test is not a substitute for testing the exact engine version, project, and target platform.

## 2. Unity limitations

- The owner-provided Unity 2021.3.45f1 screenshot reports 15/15 goals, 15/15 keys, zero failures, and 0.28 ms total frame tick for 15 brains. This is a single reported demo measurement, not an independently reproduced benchmark or hardware-independent guarantee.
- Portable .NET tests do not compile or execute the Unity Editor integration, Play Mode scene, or exported player.
- The existing-NPC NavMesh sample is a reference implementation, not a universal adapter for arbitrary controllers or game mechanics.
- Wait and Interact are illustrative no-op actions in the documented sample; game-specific executors must implement actual behavior.
- Native library loading, fallback, shutdown, scene unload, and exported-player behavior must be qualified on each declared target.
- The host game remains responsible for action validation, permissions, movement, physics, collision, animation, combat, and execution.

## 3. Godot limitations

- The owner-provided screenshot demonstrates one running Godot 4 three-NPC demo; it does not certify all Godot 4 versions or platforms.
- The documented bridge exposes `existing_npc: Node2D` and is 2D-oriented (`Node2D` / `CharacterBody2D`).
- A typed `Node3D` / `CharacterBody3D` integration and 3D demo are not established.
- The host game must provide observation and action-executor Nodes. The extension does not itself provide a universal movement executor.
- Clean import, headless/graphical startup, exported-project execution, native extension loading/fallback, and per-target performance evidence remain required.

## 4. NPC Brain limitations

- The host game remains responsible for action validation, permissions, movement, physics, collision, animation, combat, and execution.
- Universal NPC Adapter ABI v1 accepts its documented structured fields. It is not arbitrary entity perception, dialogue understanding, continuous geometry, or arbitrary game-specific action schemas.
- Same-handle native adapter calls must be externally serialized.
- A cancellation request is not proof that a host action has stopped; the host must return actual terminal feedback.
- The C# `SemanticMemoryStore` exposes a versioned snapshot contract; durable file I/O and storage policy remain host-owned. Portable snapshot tests are not engine-level save/load qualification.
- Python NPCBrain save/load is a separate implementation path and must not be generalized to Unity/Godot persistence.
- Benchmark figures are tied to source revision, scenarios, seeds, hardware, and measurement setup.

## 5. Agent Brain limitations

- Agent Brain wraps a host-supplied model; it is not a standalone LLM and does not train or replace one.
- Lexical retrieval is the default. Embedding-assisted ranking is optional and requires a configured host callback/provider.
- Local snapshot persistence and file locking do not provide distributed transactions or distributed locks.
- Storage namespacing does not authenticate users or authorize access. The host must derive tenant/user identities from authenticated principals and enforce authorization.
- A tool allowlist and approval workflow do not make an unsafe handler safe. The host owns handler design, identity, approval UI, credentials, and external side effects.
- Interrupted external side effects may be indeterminate; exactly-once execution is not guaranteed for arbitrary tools.
- Offline scripted suites validate bounded runtime contracts, not general live-model reasoning uplift. The reported 20/20 live pilot is limited to its four predeclared test arms and model/provider configuration.

## 6. AL-MIZAN and evidence limits

- AL-MIZAN evaluates supplied evidence and metadata according to configured policy; it does not independently authenticate a source or establish objective truth.
- A host-provided `verified=True` flag is an attestation, not proof.
- Confidence values are metadata, not calibrated probabilities unless separately calibrated and validated.
- Self-critique by the same model is not independent verification.
- Without a configured semantic checker, some claim-evidence assessments are capability-limited or uncertain rather than factual verdicts.
- The inspected AL-MIZAN integration is in the Python NPCBrain path; do not claim equivalent governance in every Unity, Godot, or Agent Brain path.

## 7. Distribution, licensing, and services

- Root `LICENSE` and Python package metadata declare MIT for project-owned material; the Unity package has a separate proprietary notice. Review [Rights Audit](RIGHTS_AUDIT.md) before making distribution or ownership claims.
- The tracked Unity native binary's provenance and reproducible source correspondence require review; a CI-built artifact does not retroactively establish provenance of a different checked-in binary.
- Full file-level chain-of-title, native binary provenance, resolved dependency/SBOM, and historical-distribution reviews remain incomplete.
- The adopted direction is open source + paid services; it does not create exclusivity over MIT-covered code.
- Paid services are not yet established as an operating business with verified checkout, billing, support operations, or production SLA.
- No component is certified for safety-critical production use.

See [Project Status](PROJECT_STATUS.md), [Compatibility Matrix](COMPATIBILITY_MATRIX.md), [Rights Audit](RIGHTS_AUDIT.md), and [Commercial Technical Audit](COMMERCIAL_TECHNICAL_AUDIT.md).
