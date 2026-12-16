# SENTIENCE Commercial Launch Runbook

**Status:** PRE-LAUNCH — discovery and readiness work only.  
**Product:** SENTIENCE NPC Brain for Unity.  
**Baseline:** main commit `e9db9cc9b2c0c2fb37aee6b52b50ed01e696d70f`.  
**This document is not a commercial license, legal opinion, product warranty, or announcement of general availability.**

## 1. Decision today

**No-go for a paid production SDK or general-availability launch.** The repository and product records do not yet establish all required rights, binary provenance, Unity runtime acceptance, or a releasable closed-source package.

**Permitted activity now:** technical discovery, non-binding expressions of interest, and customer qualification conversations. Do not accept payment, promise delivery dates, provide a production-use license, or distribute a commercial binary until the release gates below are signed off.

## 2. Product to launch first

**SENTIENCE NPC Brain for Unity** — a local NPC decision middleware pilot.

It accepts structured observations and proposes structured actions/decisions. The Unity game remains responsible for validating and executing movement, physics, animation, combat, permissions, and all authoritative game actions.

The first pilot scope is one Unity project, one NPC archetype, and one bounded scenario. It is not a drop-in replacement for a complete NPC controller, Behavior Trees, navigation, physics, or the game's executor.

Universal Agent Brain remains a separate development preview and is not part of this offer. Godot and Unreal are not included in the first commercial target.

## 3. Public-facing positioning (approved only for pre-launch discovery)

> **Make NPC decisions inspectable. Keep gameplay under your control.**
>
> SENTIENCE NPC Brain is being prepared as a local decision layer for Unity game teams. It accepts structured world observations and proposes decisions with inspectable state and evidence metadata, while the game retains authority over action validation and execution.
>
> We are currently qualifying a small number of Unity projects for technical discovery. Commercial pilot availability is subject to release, rights, and target-platform qualification.

### Claims allowed

- The core NPC decision path is designed to run locally without a hosted LLM call.
- The runtime returns proposed decisions; the host game validates and executes actions.
- The project includes temporal state/evidence structures and inspectable decision metadata.
- Historical benchmarks exist with workload-specific limits documented in the performance report.

### Claims prohibited until separately proven

- Production-ready, generally available, or certified Unity SDK.
- Fully proprietary ownership of every repository file or every historical artifact.
- 10,000 NPC capacity, zero CPU use, guaranteed FPS, or universal performance.
- Superior to Behavior Trees, GOAP, or LLMs.
- Consciousness, human-like intelligence, or guaranteed game outcomes.
- Validated Godot/Unreal support as part of the first commercial offer.

## 4. Release gates — all required before accepting paid pilot delivery

### Gate A — rights and source boundary

- [ ] Establish a private source repository or other controlled boundary for proprietary core code; the current GitHub repository is public.
- [ ] Define a public SDK surface containing only approved interfaces, examples, docs, and approved compiled artifacts.
- [ ] Complete file-by-file authorship, contributor, header, asset, and third-party license audit.
- [ ] Reconcile Git history, tags, release assets, package registries, and prior distribution copies.
- [ ] Rebuild or exclude `sentience/bridges/unity/SentienceCognitiveAI/Plugins/x86_64/libsentience_core.so` until its provenance and linked components are verified.
- [ ] Generate release-specific SBOMs and required third-party notices.
- [ ] Obtain qualified legal review of the exact distribution and customer agreement.

### Gate B — Unity runtime acceptance

- [ ] Pin and declare the supported Unity Editor version and target OS/architecture.
- [ ] Run the actual Unity Editor project; record version, machine, logs, and artifacts.
- [ ] Pass Edit Mode and Play Mode tests.
- [ ] Validate observation, decision, host-side execution, feedback, cancellation, duplicate/late feedback, shutdown, error paths, and fallback.
- [ ] Verify clean-project installation and built-player behavior for each advertised target.
- [ ] Publish no compatibility claim beyond the targets with recorded passes.

### Gate C — release artifact

- [ ] Build from a pinned commit and signed/tagged release candidate.
- [ ] Package only approved compiled/object-code deliverables and required runtime files.
- [ ] Prove source and debug-symbol exclusion with an automated archive inspection.
- [ ] Include version, manifest, checksums, SBOM, license notices, install guide, sample, troubleshooting, and known limitations.
- [ ] Install and run the exact archive in a clean Unity project.
- [ ] Pass the release workflow on the exact tag.

### Gate D — customer and commercial operations

- [ ] Complete customer discovery and qualify the customer's Unity version, platform, NPC use case, baseline, and technical contact.
- [ ] Agree measurable pilot acceptance criteria before kickoff.
- [ ] Finalize and legally review the pilot agreement, permitted use, duration, deliverables, support boundaries, confidentiality, feedback rights, liability, and termination.
- [ ] Decide price, payment method, invoicing, tax handling, renewal, and support capacity before offering a paid pilot.
- [ ] Obtain explicit customer permission before using its name, logo, quote, or results.
- [ ] Start with one design partner; expand only after the acceptance report.

## 5. Pilot scorecard

Record baseline and SENTIENCE results on the same scenario, seeds, hardware, and Unity version.

| Metric | Required record |
|---|---|
| Integration time | Engineer hours to first valid decision |
| Functional behavior | Agreed scenario pass/fail and action/feedback trace |
| Decision latency | p50 and p95, workload and hardware disclosed |
| Stability | Exceptions, hangs, recovery, and fallback results |
| Resources | CPU and memory under the same workload |
| Control boundary | Evidence that the host validates and executes actions |
| Developer value | Written customer assessment and willingness to continue |

Acceptance thresholds must be agreed with the customer before testing. Targets are not results.

## 6. Existing release reconciliation

A GitHub release named `v1.0.1` is already published with an asset named `sentience-commercial-v1.0.1.zip`. It must be included in the historical distribution and rights review. Its displayed GitHub asset download count is not proof that no copies exist: public repository clones, source archives, and external copies are not captured by that count.

Do not silently replace, relabel, delete, or claim to revoke rights in any previously distributed copy. Determine the exact contents, provenance, applicable terms, and recipient history before making a new commercial distribution.

## 7. Launch status board

| Workstream | Status at this runbook baseline |
|---|---|
| Product definition | Documented |
| Initial customer segment | Hypothesis; not market-validated |
| Pre-launch discovery | Permitted |
| Paid pilot package | Not release-qualified |
| Unity Editor / Play Mode acceptance | Not evidenced as passed |
| Private core / public SDK boundary | Not implemented |
| Full rights and contributor audit | Incomplete |
| Native binary provenance | Unresolved |
| Release-specific SBOM and archive inspection | Not complete |
| Customer agreement | Not finalized / legally reviewed |
| Pricing and payment operations | Not configured |
| General availability | No-go |

## 8. Go / no-go authority

A commercial release may be marked **GO** only when every applicable Gate A–D item has evidence attached to the exact release candidate and the owner has reviewed the evidence. CI success alone is not sufficient. A pilot may be sold only after its deliverable, rights, target runtime, contract, price, and support obligations are all cleared.

**Current decision: PRE-LAUNCH DISCOVERY ONLY.**
