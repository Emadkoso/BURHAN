# Known Limitations and Compatibility Boundaries

**Current baseline:** 2026-12-17. See [Project Status](PROJECT_STATUS.md) for the current CI and PR evidence.

## 1. Integration classification

| Integration | Source present | Automated evidence inspected | Runtime/release qualification |
|---|---:|---|---|
| Python NPC Brain | Yes | Main CI #961 Python matrix passed | Application-specific integration still required |
| Native C++ / C ABI | Yes | Consumer/lifecycle test sources exist; PR #110 Linux and Windows jobs failed | Native release qualification not passed by PR #110 |
| Unity | Yes | C# semantic-memory lifecycle job passed in main CI #961 | Unity Editor, Play Mode, clean import, and release-target tests not established by that CI run |
| Godot | Yes | Community bridge and extension source present | Current release-specific platform/runtime qualification not established here |
| Unreal Engine 5 | Yes | Community source files | No UnrealBuildTool/UHT or runtime validation |

A source tree, portable build, or automated unit test is not a substitute for testing the exact engine version and target platform.

## 2. NPC Brain limitations

- The game remains responsible for action validation, permissions, movement, physics, collision, animation, and execution.
- Universal NPC Adapter ABI v1 accepts its documented grid and scalar fields. It does not provide arbitrary entity perception, dialogue understanding, continuous geometry, or arbitrary game-specific action schemas.
- Same-handle native adapter calls must be externally serialized.
- Cancellation requests are not proof that a host action has stopped; the host must return actual terminal feedback.
- The C# semantic-memory store contains bounded in-process structured facts. A process-restart serialization/restore contract is not established for that store.
- Python NPCBrain save/load behavior is a separate path and must not be generalized to the Unity C# implementation.
- Benchmark figures in historical reports are tied to their original source revision, scenarios, seeds, and measurement setup. They are not current universal performance guarantees.

## 3. Agent Brain limitations

- Agent Brain wraps a host-supplied model; it is not a standalone LLM and does not train or replace a model.
- Retrieval is lexical by default. Embedding-assisted ranking is optional and requires a host-supplied embedding callback; SENTIENCE does not bundle or host an embedding model.
- Local snapshot persistence and file locking do not provide distributed transactions or a distributed lock.
- Storage namespacing does not authenticate users or authorize access. The host must derive tenant/user identities from authenticated principals and enforce authorization.
- A tool allowlist and approval workflow do not make an unsafe handler safe. The host owns handler design, identity, approval UI, credentials, and external side effects.
- Interrupted external side effects may be indeterminate; the wrapper cannot guarantee exactly-once execution for arbitrary tools.
- The deterministic offline 1,000-task suite is not a live-model evaluation. No broad held-out paired live-model capability result is established by main CI #961.
- The live GPT acceptance job was skipped in main CI #961.

## 4. AL-MIZAN and evidence limits

- AL-MIZAN evaluates supplied evidence and metadata according to configured policy; it does not independently authenticate a source or establish objective truth.
- A host-provided `verified=True` flag is an attestation, not proof.
- Confidence values are metadata, not calibrated probabilities unless separately calibrated and validated.
- Self-critique by the same model is not independent verification.
- Without a configured semantic checker, some claim-evidence assessments are capability-limited or uncertain rather than factual verdicts.
- The inspected AL-MIZAN integration is in the Python NPCBrain path; do not claim equivalent governance in Unity C# or Universal Agent Brain.

## 5. CI interpretation

Main CI [#961](https://github.com/Emadkoso/Npc-brain-/actions/runs/50116556470) passed eight executed jobs; live GPT acceptance was skipped.

PR [#110](https://github.com/Emadkoso/Npc-brain-/pull/110) is not merged. Its inspected Spy benchmark, native Windows/Linux, and SENTIENCE CI jobs failed; the Unity package and live GPT jobs were skipped. The root cause is unresolved because the relevant logs were unavailable during inspection.

A passing main CI run validates only its executed jobs. A failed PR job is not automatically evidence that main is broken, and a skipped job is never a pass.

## 6. Distribution and commercial limitations

- Root LICENSE and Python package metadata currently declare MIT for project-owned material; the Unity package has a separate package-level proprietary notice. Review [Rights Audit](RIGHTS_AUDIT.md) before making any distribution or ownership claim.
- The bundled Unity native library is Linux x86_64; do not infer Windows/macOS Unity package support from source or metadata alone.
- A complete binary provenance review, file-by-file chain-of-title review, dependency/SBOM review, and exact archive inspection remain open.
- Internal pricing ranges are planning targets, not live offers or verified market prices.
- Payment, billing, automated license delivery, support operations, and production SLA are not implemented.
- No component is certified for production safety-critical use.

