# SENTIENCE — Product Truth, Positioning, and Sales Brief

**Document date:** 2026-12-18  
**Applies to:** repository state on the documentation branch, based on `main`  
**Authority:** This brief consolidates product positioning. For exact validation details, consult [Project Status](PROJECT_STATUS.md), [Compatibility Matrix](COMPATIBILITY_MATRIX.md), [Known Limitations](KNOWN_LIMITATIONS.md), [Performance Report](PERFORMANCE_SCALABILITY_REPORT.md), and [Rights Audit](RIGHTS_AUDIT.md).

## 1. One-sentence definition

**SENTIENCE is a developer-focused cognitive runtime for game NPCs, plus a separate model-wrapping agent middleware preview.** It is not a standalone foundation model.

## 2. Two products, two promises

### NPC Brain — primary product focus

A local decision runtime for game NPCs. It processes structured observations and returns proposed decisions with inspectable state/evidence metadata. Its core decision path does not require a hosted LLM.

**Promise:** give developers a controllable, inspectable decision layer while leaving movement, physics, animation, combat, permissions, and final action execution inside the game.

**Integration contract:** Observe → Decide → host validates and executes → host returns actual outcome feedback. A proposed or accepted action is not proof that an in-game action completed.

### Universal Agent Brain — development preview

Provider-neutral middleware around a model callable supplied by the host application. It adds TII-backed memory, retrieval, bounded allowlisted tool orchestration, approval requests, persistence snapshots, and audit records.

**Promise:** structured runtime controls around a model the customer already supplies.

It does not contain, train, or replace an LLM. No broad paired held-out live-model evaluation currently proves improved reasoning or task success. Keep it explicitly labeled development preview; do not bundle its claims into NPC Brain marketing.

## 3. Evidence-backed capability map

| Area | What can be said | What must not be claimed |
|---|---|---|
| NPC runtime | Local/offline decision path; deterministic behavior is an explicit design goal and tested in defined harnesses | Universal bitwise determinism across every OS/compiler/CPU |
| Native core | C++17 core and C ABI with native consumer/lifecycle tests | All game-engine bridges are validated by native tests |
| Python SDK | CI-tested Python 3.9–3.12 in the recorded baseline | Every possible Python/platform combination |
| Unity | Runtime integration exists; portable C# CI checks pass in the recorded workflow; project owner reports Unity Editor and Play Mode issues resolved | Independent Unity Editor/Play Mode logs and built-player/platform qualification are not recorded in this brief; do not claim every sample or target is independently validated |
| Godot | Runtime integration exists; documented bridge targets Node2D/CharacterBody2D; Windows extension binary routing was updated in repository history | Godot 3D/Node3D support or cross-platform performance certification |
| Unreal | Community/source material | A working, runtime-validated Unreal integration |
| Agent Brain | Offline runtime-contract tests, memory/tool/approval controls and persistence behavior | Proven live-model reasoning uplift, production certification, or autonomous truth verification |
| AL-MIZAN | Assesses evidence metadata supplied by the host and can ACCEPT/ABSTAIN/CONFLICT | Independent proof that a source or claim is objectively true |
| Performance | Historical Python/native measurements with disclosed workload and limits | Rendered game FPS, engine-bridge performance, or universal NPC capacity |
| Commercial readiness | Open-source + paid-services model selected; services planning templates drafted | Paid service operation, authorized contracting, billing/invoicing, support capacity, customer contracts, complete rights clearance, or a paid proprietary release |

The latest repository history identified during this review includes Unity interaction-handler lifecycle hardening, multi-agent TII persistence-isolation regression coverage, and Godot Windows extension routing. These are code-history facts, not a substitute for reviewing the corresponding CI artifacts and actual engine runtime acceptance.

## 4. Current release and proof boundaries

- Main-branch CI evidence previously documented in the project status is historical baseline evidence. A newer main-head workflow run was recorded as queued in that baseline; do not call it passed unless its completed run and jobs are inspected.
- PR #53 (determinism/performance harness), PR #54 (5,000-tick replay), and PR #55 (per-tick CSV diagnostics) are open and unmerged in the reviewed repository state. Treat their work as proposed, not part of the released/main product.
- PR #53 reports a previously passed 16-case native parity matrix and x86/ARM migration fingerprint comparison, while its performance acceptance run remains incomplete.
- PR #54 proposes record/replay comparison across 5,000 ticks and Linux/macOS; it does not establish a completed cross-platform pass by itself.
- PR #55 adds diagnostics intended to locate the first divergence; a diagnostic artifact is not a fix and is not proof of parity.
- The latest cross-platform 5,000-tick Linux/Apple Silicon equality result was not established by this documentation review.
- Unity Editor/Play Mode acceptance, Godot 3D support, Unreal runtime validation, complete Phase 3 engine performance measurements, full rights/provenance audit, SBOM, and qualified legal review remain release gates.

Always report the exact commit, workflow run, job result, skipped jobs, target hardware/engine version, and artifact inspected when making a validation claim.

## 5. Competitive position — what we sell

Do not sell SENTIENCE as “smarter than Behavior Trees” or as a universal replacement for Behavior Trees, GOAP, or LLMs.

Sell a narrower, testable proposition:

- A structured decision runtime that can sit beside an existing NPC controller.
- A local decision path that does not require a hosted LLM for its core NPC operation.
- Inspectable decision/evidence metadata for debugging and evaluation.
- A host-owned execution boundary: the studio keeps control of game actions and safety rules.
- A focused integration/pilot that measures whether SENTIENCE solves a real problem better or more economically than the studio's current approach.

A Behavior Tree may remain the better choice for simple, stable, hand-authored behaviors. SENTIENCE earns adoption only where its decision/evidence/runtime model measurably reduces developer effort, improves a required behavior, or provides valuable control/diagnostics.

Use the [NPC Brain Demo Evaluation Protocol](DEMO_EVALUATION_PROTOCOL.md) to run a fair, pre-registered comparison. It is a test plan, not a completed demo or performance result.

## 6. Recommended first service

**Unity NPC Brain Integration Assessment** — a scoped engineering service around the publicly accessible project, not a proprietary software license or a claim of a generally production-ready SDK.

Suggested pilot scope:
1. One existing NPC archetype and one bounded gameplay scenario.
2. Baseline the customer's current controller before integration.
3. Integrate SENTIENCE as a decision layer while retaining the original executor and fallback.
4. Agree in advance on task success, decision latency, failure rate, integration hours, debugging time, and fallback behavior.
5. Compare both approaches on the same scenarios, seeds, hardware, and acceptance criteria.
6. Deliver reproducible logs and a written go/no-go report.

Do not promise a fixed price, delivery date, support SLA, or compatibility target until the exact scope, technical fit, deliverable rights, and customer requirements are reviewed. Any paid work requires an adult legally authorized operator and qualified legal review.

## 7. Customer-facing short pitch

> **Your NPCs do not need another black box. They need decisions your team can inspect and control.**
>
> SENTIENCE adds a local cognitive decision layer to game NPCs. It turns structured world observations into proposed actions and evidence-aware diagnostics, while your game keeps authority over movement, physics, animation, permissions, and execution.
>
> Start with one NPC and one measurable gameplay problem. Compare it against your current system. Keep it only if the evidence says it earns its place.

## 8. Honest answers to hard questions

**“Why not just use a Behavior Tree?”**  
If the behavior is simple and hand-authored, a Behavior Tree may be enough. We propose a controlled comparison for cases where inspectable decision state, evidence handling, or a reusable runtime layer may help. We do not claim universal superiority.

**“Is this an AI model like GPT?”**  
No. NPC Brain is a local decision runtime, not a generative language model. Universal Agent Brain wraps a model supplied by the application; it does not supply one.

**“Does it work with Unity, Godot, and Unreal?”**  
Unity and Godot runtime integrations exist, with specific limitations and release-validation gates. The documented Godot bridge is 2D-oriented. Unreal is source material only and is not runtime-validated.

**“How many NPCs can it handle?”**  
There is no universal supported NPC count. Existing benchmark figures use specific synthetic workloads and hardware; they are not rendered game FPS or a guarantee for a customer's game. We measure the customer's scenario during a pilot.

**“Is it production-ready?”**  
The repository contains functioning components and automated tests, but commercial release qualification remains open, including engine-specific acceptance, performance, rights/provenance, packaging, and operational gates.

**“Can you prove it improves a language model?”**  
Not yet. The Agent Brain utility claim requires a controlled, held-out paired live-model evaluation using the same base model and tasks.

## 9. Commercial and rights status

The adopted model is **open source + paid services**, not proprietary software licensing. The repository-root LICENSE and Python package metadata declare MIT for project-owned material, but component-level notices differ. The Unity package currently contains a separate proprietary LICENSE/NOTICE whose relationship to root MIT, historical Apache-2.0 grants, public source availability, and prior distributions remains unresolved. Do not describe the entire repository or Unity package as uniformly open source, closed-source, confidential, or a trade secret until qualified review resolves the discrepancy.

The rights audit is incomplete. Binary provenance, complete file/contributor ownership, dependency licensing, a complete SBOM, exact deliverable inspection, and qualified legal review remain outstanding. Paid services are not commercially launched; authorized contracting, billing/invoicing, support operations, and service capacity are not established. No paid proprietary software release is authorized under the adopted model.

## 10. Message discipline

Use these labels consistently:
- **Implemented:** present in the reviewed source tree.
- **CI-tested:** the named CI job passed the named checks.
- **Runtime-integrated:** the engine bridge exists and has runtime integration evidence at the stated scope.
- **Proposed:** contained in an open/unmerged PR.
- **Unmeasured:** no qualifying benchmark evidence.
- **Not established:** no sufficient evidence for the claim.
- **Release gate:** required before a paid production release.

Never convert “implemented” into “production-ready,” “offline test passed” into “live model improved,” “integrated” into “every target validated,” or “benchmark result” into “universal performance.”
