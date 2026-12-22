# BURHAN NPC Brain for Unity — Integration Offer

**Product:** BURHAN NPC Brain  
**Category:** local NPC decision middleware for Unity game teams  
**Service model:** scoped integration and engineering services

## 1. Value proposition

Give Unity NPCs a local, inspectable decision layer that evaluates structured observations and proposes the next action, while the game retains authority over movement, physics, animation, permissions, and execution.

NPC Brain is designed for teams that want structured decision logic without placing a hosted LLM in the per-frame decision loop.

## 2. Core capabilities

- Local NPC decision runtime.
- Structured observation input and structured decision output.
- Decision identifiers and feedback lifecycle at the adapter boundary.
- Configurable budgets and inspectable state/diagnostic information where exposed by the selected runtime.
- Integration interfaces for existing NPC controllers.
- Host-controlled action validation and execution.
- Unity package, bridge, sample adapter, and portable C# test coverage.

## 3. Ideal customer

Indie and small-to-mid-sized Unity studios with a technical developer who can modify C# gameplay code.

The strongest initial use case is one NPC archetype in a bounded test scene. The development team supplies observations, defines the permitted action contract, and validates proposed actions through its own game systems.

## 4. Integration engagement

A typical engagement can be organized around a focused 2–4 week technical scope after kickoff, depending on project access and agreed requirements.

| Element | Engagement scope |
|---|---|
| Project | One Unity project and declared Unity version |
| Gameplay scope | One NPC archetype and one bounded scenario |
| Integration | Connect the game's observation/action contract to NPC Brain |
| Deliverables | Agreed integration work, adapter or patch where authorized, setup guidance, test report, and handover notes |
| Customer input | Test project or isolated reproduction, observation/action contract, target version/platform, and technical contact |
| Acceptance | Project opens, sample runs in the agreed environment, decisions are inspectable, game-side action validation remains authoritative, and agreed tests pass |
| Follow-on | Additional NPC classes, adapters, customization, maintenance, or training by separate scope |

## 5. Technical integration model

The Unity integration separates the cognitive decision layer from the game's execution systems.

- SentienceAgent provides a tilemap-oriented sample component.
- SentienceExistingNpcBridge exposes observation and action-executor interfaces.
- The game supplies its own navigation, movement, animation, physics, combat, and action validation.
- The game reports acceptance, completion, and failure feedback to the integration.

The recorded demonstration target is Unity 2021.3.45f1. Native adapter binaries and runtime behavior are evaluated against the declared target platform.

## 6. Pilot acceptance scorecard

Establish a baseline and measure the integrated scenario on the same hardware.

| Metric | Measurement |
|---|---|
| Integration time | Engineer hours from package import to first valid decision |
| Functional correctness | Agreed scenario tests and expected action/feedback outcomes |
| Decision latency | p50 and p95 under a declared workload |
| Runtime stability | Errors, exceptions, hangs, and recovery behavior |
| Resource use | CPU and memory on named hardware |
| Control boundary | Evidence that the game validates and executes actions |
| Developer value | Structured customer assessment and decision to continue |

Set thresholds with the customer before the engagement and report measured results against that baseline.

## 7. Service catalogue

- Unity/game integration and onboarding.
- Custom observation/action adapters.
- Engineering, debugging, profiling, and customization.
- Maintenance and compatibility support.
- Technical consulting and developer training.
- Agent Brain provider/tool integration consulting.

Fees and schedules are defined by the agreed scope, effort, deliverables, acceptance criteria, and support period.

## 8. Customer discovery and qualification

A technical discovery session establishes the Unity version and target platform, existing NPC controller and gameplay architecture, available observations per decision tick, permitted actions and game-side validation path, baseline system and measurable success criteria, and technical owner and acceptance contact.

## 9. Delivery quality

A scoped delivery is organized around a pinned source revision and declared package version; a clear inventory of source, binaries, assets, and documentation; package metadata and installation instructions; supported engine/platform declaration; dependency inventory and required third-party notices; clean-project integration tests on the declared target; sample scene and troubleshooting guidance; and a release-specific test report and handover notes.

Licensing and provenance are assessed for the exact deliverable. Review [Rights Audit](RIGHTS_AUDIT.md) and the applicable notices before redistribution or commercial commitments.

## 10. Public positioning

> BURHAN NPC Brain is a local decision runtime for Unity NPCs. It transforms structured game observations into inspectable decision proposals and connects to existing controllers through explicit integration interfaces. The game remains in control of action execution, physics, animation, and gameplay policy.
