# BURHAN — Product Truth, Positioning, and Adoption Brief

**Document date:** 2026-12-18  
**Product identity:** BURHAN (formerly SENTIENCE; legacy source/package identifiers may remain).  
**Authority:** For exact validation details, consult [Project Status](PROJECT_STATUS.md), [Compatibility Matrix](COMPATIBILITY_MATRIX.md), [Known Limitations](KNOWN_LIMITATIONS.md), [Performance Report](PERFORMANCE_SCALABILITY_REPORT.md), and [Rights Audit](RIGHTS_AUDIT.md).

## 1. One-sentence definition

**BURHAN is a local-first cognitive runtime for game NPCs and structured agents, combining decision/memory components with evidence-aware state and inspectable records.** It is not a standalone foundation model.

## 2. Two distinct runtime paths

### NPC Brain

A local decision runtime for game NPCs. It processes structured observations and returns proposed decisions with inspectable state/evidence metadata. The core decision path does not require a hosted LLM.

**Developer value:** a controllable decision layer that can be integrated with a game's existing NPC controller.

**Boundary:** the game remains responsible for movement, physics, animation, combat, permissions, and final action execution. A proposed or accepted action is not proof that an in-game action completed.

### Universal Agent Brain

Provider-neutral middleware around a model callable supplied by the host application. It adds structured persistent memory, retrieval, bounded tool orchestration, approval requests, persistence snapshots, and audit records.

**Developer value:** structured runtime controls around a model the application already supplies.

**Boundary:** it does not contain, train, or replace an LLM. The bounded live causal-memory pilot reported 20/20 across four predeclared arms, but this does not prove general reasoning uplift, autonomous source-authenticity discovery, or broad held-out task improvement. Keep it described as middleware, not a foundation model.

## 3. Evidence-backed capability map

| Area | What can be said | What must not be claimed |
|---|---|---|
| NPC runtime | Local/offline decision path; deterministic behavior is a design goal tested in defined harnesses | Universal bitwise determinism across every OS/compiler/CPU |
| Native core | C++17 core and C ABI with native consumer/lifecycle tests | All engine bridges are validated by native tests |
| Python SDK | CI-tested on the recorded Python matrix | Every possible Python/platform combination |
| Unity | Package, bridge, existing-NPC sample, portable C# tests; owner-provided Unity 2021.3.45f1 screenshot reports 15/15 goals, 15/15 keys, zero failures | All Unity versions/platforms, independent exported-player qualification, or universal performance guarantees |
| Godot | GDExtension/GDScript bridge and owner-provided Godot 4 three-NPC demo screenshot | All Godot 4 minor versions/platforms or 3D support; documented typed bridge is 2D-oriented |
| Unreal | Community/source material | A working, runtime-qualified Unreal integration |
| Agent Brain | Offline runtime-contract tests and one bounded 20/20 live pilot | Proven general live-model reasoning uplift or autonomous truth verification |
| AL-MIZAN | Configured evidence/provenance assessment and abstention behavior in implemented paths | Independent proof that a source or claim is objectively true |
| Performance | Historical and demo measurements with specific workloads | Rendered game FPS, universal NPC capacity, or hardware-independent guarantees |
| Commercial readiness | Open-source + paid-services direction selected | Operating paid-service business, complete rights clearance, production SLA, or paid proprietary release |

## 4. Unity and Godot demonstrations

The owner-provided Unity screenshot identifies Unity 2021.3.45f1 and displays a 15-NPC stress test reporting 15/15 goals, 15/15 keys, zero failures, and 0.28 ms total frame tick for 15 brains. This is evidence for that run, not an independent benchmark.

The owner-provided Godot screenshot displays a running Godot 4 demo with three NPC status panels. This is evidence for that demo run. The documented bridge targets `Node2D` / `CharacterBody2D`; it does not establish a 3D adapter.

Production qualification still requires clean installation/import, engine-native test logs, native extension/plugin loading and fallback, exported-player execution, lifecycle/error-path tests, and a declared OS/architecture/version matrix. See the engine guides and [Release Checklist](../release/RELEASE_CHECKLIST.md).

## 5. Evidence and claim discipline

- CI results apply only to the exact commit and jobs that ran; skipped jobs are not passes.
- Owner-provided screenshots are labeled as such and are not independently reproduced evidence.
- The reported Agent Brain 20/20 pilot tests trusted recall, empty-memory abstention, explicit correction/supersession, and rejection of provenance-tagged untrusted evidence. Its D arm exercises an existing gate; it does not prove autonomous source authenticity.
- Historical benchmark scores retain their source revision, scenario set, seeds, hardware, and measurement method.
- Portable C# tests are not Unity Editor, Play Mode, or exported-player tests.
- A running Godot demo does not establish all engine versions, platforms, or 3D support.

## 6. Adoption and commercial posture

The adopted direction is open source + paid engineering services. Root project and Python package metadata declare MIT for project-owned material; the Unity package carries a separate proprietary notice whose relationship to root MIT and historical grants remains unresolved. Do not imply uniform licensing or exclusivity.

Possible future services include Unity/game integration, custom adapters, engineering/customization, maintenance/support, training, and technical consulting. These are service categories, not a statement that a staffed commercial operation, billing, contracts, or production SLA is already in place. File-level chain-of-title, historical distribution, native binary provenance, dependency/SBOM, and exact-deliverable review remain open. See [Rights Audit](RIGHTS_AUDIT.md) and [Commercial Technical Audit](COMMERCIAL_TECHNICAL_AUDIT.md).

## 7. Recommended public description

> BURHAN is a local-first cognitive runtime for game NPCs and structured agents. It provides memory, evidence-aware state, decision proposals, and inspectable records while leaving action execution and application policy with the host. Unity and Godot integration implementations and demo runs are available; production support is scoped to the exact engine/platform targets that have been qualified.

This description communicates the product without claiming unsupported universality, production certification, or global novelty.
