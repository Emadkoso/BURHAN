# SENTIENCE Universal Cognitive Engine

**Status: target architecture / implementation not yet unified.**
**Change policy:** additive migration; preserve existing NPC, Agent, and native ABI behavior until parity tests pass.

## Product objective

SENTIENCE is intended to become one installable cognitive runtime that can be attached to different kinds of entities: game NPCs, software agents, ground robots, aerial systems, and later other domains.

"One engine" means one shared cognitive lifecycle, state model, evidence/memory services, decision identity, policy boundary, and feedback contract. It does **not** mean that every domain must use the same low-level planner, sensor model, language model, physics, or actuator controller.

## Evidence-based current state

The repository currently contains multiple related but distinct execution paths:

| Path | Existing implementation | What is established | What is not established |
|---|---|---|---|
| NPC cognition | Python NPCBrain, native C++17 core/C ABI, Unity C# cognitive components | Offline/runtime tests and native CI checks; grid-world decision loop | Same internal runtime as Agent Brain; real-world robotics |
| Agent cognition | UniversalAgentBrain around a host-supplied model callable, TII memory, tool registry and approvals | Offline tests and deterministic task suites; a prior small live-provider probe is recorded | Shared internal cognitive kernel with NPCBrain; broad live-model uplift |
| Embodied interface | UniversalEmbodiedAdapter Observe/Decide/Feedback contract | Bounded transport-neutral lifecycle tests and deterministic host simulation | It does not invoke NPCBrain or UniversalAgentBrain, connect ROS/PX4, or control hardware |
| Robotics | Native grid planner and continuous 2-D ground-robot simulator | Software simulations only | Physical robot, ROS 2/Nav2, Gazebo, flight-controller, sensor or hardware validation |
| Engine adapters | Unity source, Godot source, Unreal community source | Source and selected CI/managed ABI checks | Equal runtime qualification across engines |

Therefore, the repository is **not yet one shared cognitive implementation**. It is a set of runtimes and adapters with overlapping concepts and reusable interfaces. This is the baseline, not a defect to hide.

## Target architecture

```text
                    SENTIENCE Universal Cognitive Engine
                                  |
                 +----------------+----------------+
                 |                                 |
          Shared Cognitive Kernel             Capability Providers
                 |                                 |
      +----------+-----------+          +----------+-----------+
      |          |           |          |          |           |
   Context    Evidence     Memory     Planner   LLM/model    Domain
   & state    & trust      & TII      interface  interface   skills
      |          |           |          |          |           |
      +----------+-----------+----------+----------+-----------+
                                  |
                     Common decision lifecycle
                  Observe -> Assess -> Decide -> Request
                                  |
                    Host policy / safety validation
                                  |
                       Host-owned execution
                                  |
                     Outcome feedback -> Learn
                                  |
                    NPC / Agent / Robot / Drone adapters
```

### Shared kernel responsibilities

The shared kernel should own the cross-domain concepts that have stable meaning:

- Versioned observation envelope with source, timestamp/sequence, freshness and provenance metadata.
- Normalized entity/agent identity and bounded working state.
- Evidence records, contradiction tracking, confidence calibration and explicit uncertainty.
- Shared memory interfaces and persistence contracts, while allowing domain-specific storage backends.
- Decision IDs, observation causality, supersession, cancellation requests and terminal feedback.
- Policy hooks, approval requirements, audit events, resource budgets and fail-closed behavior.
- Capability discovery: what the host can sense and what actions it can request.
- Common evaluation hooks and deterministic replay metadata.

### Domain-specific providers that must remain specialized

- NPC navigation, game-world beliefs, animation/game action mapping and frame budgets.
- LLM provider calls, prompts, token budgets, retrieval and tool-call parsing.
- Robot localization, maps, kinematics, motion planning and controller interfaces.
- Aerial-system state estimation, mission planning and flight-controller interfaces.

The shared kernel may select and coordinate these providers; it must not pretend that a grid A* planner is a flight controller or that an LLM response is a verified physical action.

## Non-negotiable execution boundary

SENTIENCE proposes decisions. The host remains authoritative for permissions, validation, and execution. A game engine executes game actions; an application executes approved tools; a robot controller executes bounded motion requests; an independently qualified flight-control stack retains low-level vehicle stabilization and safety functions.

A decision being issued or accepted is not proof that an action completed. The host must report the actual outcome and provide the next authoritative observation. Unknown, stale, malformed or out-of-policy actions must fail closed.

## Additive migration plan

1. **Freeze the baseline.** Record current NPCBrain, UniversalAgentBrain, native ABI and embodied-adapter APIs and their tests. No existing API is removed or silently reinterpreted.
2. **Define the shared contract.** Add versioned observation, capability, decision, feedback and audit envelopes. Map existing API fields explicitly; do not discard domain information.
3. **Build compatibility adapters.** NPC, Agent and embodied hosts implement the same lifecycle contract while initially delegating to their existing engines. This is an integration layer, not yet proof of a single cognitive kernel.
4. **Extract shared services.** Move only genuinely shared memory, evidence/provenance, identity, policy, lifecycle and telemetry into shared modules. Keep domain planners and model-provider logic as providers.
5. **Prove behavioral parity.** Run existing NPC and Agent suites unchanged, then cross-runtime contract tests, serialization/restart tests, failure-injection tests, and paired behavior tests. Require no regression before switching a path to the shared service.
6. **Demonstrate adapter-only portability.** Hold the shared kernel build and cognitive configuration fixed. Change only the host adapter and capability profile across NPC, Agent and simulated robot. Verify identical shared-service semantics and domain-appropriate outputs.
7. **Qualify each deployment separately.** Unity/Godot/Unreal runtime checks, ROS 2/Nav2 or simulator integration, and hardware tests are separate acceptance gates. No simulation result is promoted to hardware certification.

## Acceptance criteria for the "one engine" claim

The claim may be made only when all of the following are demonstrated on a recorded commit:

- NPC, Agent and simulated Robot instantiate the same versioned shared-kernel package and shared state/lifecycle implementation.
- Each uses an adapter for observation and host execution; no forked copy of shared memory, evidence, decision lifecycle or policy logic remains.
- The same shared-kernel conformance suite passes for all three adapters.
- Existing NPC and Agent regression suites pass without weakening assertions.
- A fixed-kernel cross-adapter test demonstrates that changing the adapter does not change shared memory/evidence/decision-lifecycle semantics.
- Failures, unsupported capabilities and stale observations fail closed and are observable in audit output.
- Performance is reported separately by runtime, provider and host; no cross-domain blanket latency claim is made.

Until these gates pass, use the wording **"SENTIENCE is a multi-runtime platform moving toward a shared cognitive kernel"**, not "one proven universal brain."

## Explicit non-claims

This architecture does not establish 100–300 supported domains, production-grade efficiency, autonomous physical control, real-time guarantees, safety certification, or a commercial valuation. Those require domain-specific evidence.

