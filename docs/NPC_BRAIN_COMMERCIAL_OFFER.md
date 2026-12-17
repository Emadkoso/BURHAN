# SENTIENCE NPC Brain — Commercial Offer Definition

**Document type:** internal product and sales specification  
**Status:** proposed services offer; not a public availability or production-readiness claim  
**Product priority:** first focus for paid integration and engineering services  
**Last updated:** 2026-12-18

See [Product Truth and Sales Brief](PRODUCT_TRUTH_AND_SALES_BRIEF.md) for the consolidated evidence-backed product definition, cross-component boundaries, and customer-facing claim rules.

## 1. The product we will sell first

**Working name:** SENTIENCE NPC Brain for Unity

**Category:** deterministic NPC decision middleware for Unity game teams.

**One-sentence value proposition:**
Give a Unity NPC a local, inspectable decision layer that evaluates its observations and proposes its next action, while the game keeps authority over movement, physics, animation, permissions, and execution.

The first buyer is a Unity game team with an existing NPC controller or a prototype that needs more structured decision logic without putting a hosted LLM in the per-frame decision loop.

## 2. The problem and the narrow promise

Game teams often maintain decision logic across state machines, behavior trees, and custom scripts. SENTIENCE aims to provide a reusable decision runtime with explicit observations, bounded decision work, inspectable outputs, and a deterministic local path.

The first offer is deliberately narrow:
- Local NPC decision runtime; no hosted LLM required in the NPC decision loop.
- Structured observation input and structured decision output.
- Decision identifiers and feedback lifecycle at the adapter boundary.
- Configurable budgets and inspectable state/diagnostic information where exposed by the selected runtime.
- Integration remains under the game developer's control.

Do not promise that SENTIENCE replaces behavior trees, GOAP, navigation, physics, animation, combat systems, or a game's action-authority layer. Do not claim natural-language understanding from the starter keyword-based `Brain` API.

## 3. First customer and use case

**Primary customer:** indie and small-to-mid-sized Unity studio with a technical developer who can modify C# gameplay code.

**Best initial use case:** a small prototype or one NPC class in a bounded test scene, where the team can provide observations and validate the proposed actions.

**Not the first target:** a large live-service game, console certification workflow, multiplayer authoritative simulation, broad combat AI replacement, or an engine-agnostic SDK rollout.

## 4. Offer format: scoped paid services

The adopted model is paid professional services around open-source software—not a proprietary software license. Start with a scoped technical assessment or integration engagement only after legal, business, and rights gates are met.

| Element | Pilot definition |
|---|---|
| Duration | 2–4 weeks after technical kickoff; scheduling depends on access to a test project |
| Scope | One Unity project, one NPC archetype, one bounded gameplay scenario |
| Deliverables | Agreed integration work, adapter or patch where authorized, setup guidance, test report, issue list, and handover notes; code remains under its applicable license unless a separately reviewed agreement validly states otherwise |
| Customer input | Unity project or isolated reproduction, NPC observation/action contract, target Unity version/platform, named technical contact |
| Success evidence | Project opens, sample runs in the agreed environment, decisions are inspectable, game-side action validation remains authoritative, agreed test cases pass |
| Exclusions | Exclusive rights to MIT-covered code, automatic relicensing, unlimited support, additional engines, broad production guarantees, bespoke model hosting, guaranteed game outcomes |
| Conversion | Follow-on integration, maintenance, or customization scope under a separately reviewed services agreement |

Do not promise transfer of source, binaries, or assets until the exact materials pass rights/provenance review and the agreement is legally reviewed. Discovery and non-binding technical scoping may precede paid delivery.

## 5. Technical scope and current product boundaries

### Intended initial target
- Unity 2021.3 LTS, with the demo currently pinned to 2021.3.45f1.
- C# Unity package and its native adapter only for platforms whose native binary, loading, and runtime behavior have been verified.
- The current documentation identifies a Linux x86_64 native adapter binary. Other platforms require their own native build and validation.

### Existing implementation that must not be oversold
- `SentienceAgent` is a tilemap-oriented demo component and is not a universal drop-in for arbitrary NPC controllers.
- `SentienceExistingNpcBridge` exposes observation and action-executor interfaces. A real game must provide and validate those components.
- The tutorial currently does not supply a verified, reusable NavMeshAgent or CharacterController executor.
- Unity Editor and Play Mode completion has been reported by the project owner. This is owner-reported status; retain any project-side evidence separately, and do not describe it as an independently audited CI result. Built-player/platform verification remains a separate check.
- The game must validate each action and report truthful acceptance/completion/failure feedback.
- Unreal and Godot are not part of this offer.

## 6. Customer deliverable requirements

Any code, binary, asset, or document transferred as a service deliverable must:
1. Be built from a pinned, tagged commit.
2. Identify whether each item is source, binary, asset, or documentation; do not promise source exclusion or compiled-only delivery unless actually produced and verified.
3. Include package metadata, version, supported Unity version, supported platform, install instructions, compatibility notes, and a license notice.
4. Include SHA-256 checksums and an SBOM/dependency inventory.
5. Be tested in a clean Unity project and on the declared target platform.
6. Include a minimal working sample and a troubleshooting guide.
7. Have a release-specific test report and known-limitations statement.
8. Be transferred only after rights/provenance review for the exact materials and qualified legal review of the customer agreement.

## 7. Commercial structure

Revenue is intended to come from services, not paid access to the MIT-covered code. Proposed service categories:
- Unity/game integration and onboarding.
- Custom observation/action adapters.
- Agreed engineering, customization, debugging, and profiling.
- Maintenance, compatibility upgrades, and support.
- Technical consulting and developer training.
- Agent Brain provider/tool integration consulting, without claiming it is a foundation model.

Fees must be quoted against a defined scope, estimated effort, acceptance criteria, schedule, and support period. No public price list, checkout, billing, invoicing, or support operation is currently established. Do not reuse historical software-license price targets as service prices.

A qualified lawyer must review the services agreement, including ownership and licensing of pre-existing code, new contributions, customer materials, confidentiality, liability, payment, and termination. Customer contracts and financial/legal commitments must be handled by an adult legally authorized to act for the project.

## 8. Discovery questions and qualification

A lead is qualified only when the team can answer:
- Which Unity version and target platform are in use?
- Is the goal a new NPC prototype or integration with an existing controller?
- What observations can the game provide each decision tick?
- What actions may the NPC request, and which game system validates them?
- What baseline is being replaced or compared (behavior tree, state machine, GOAP, custom code)?
- What measurable result would justify paying for the pilot?
- Who owns technical integration and acceptance?

Decline or defer projects requiring unverified platforms, unsupported engines, exclusive rights to MIT-covered code, unclear IP ownership, or claims outside the documented scope.

## 9. Pilot acceptance scorecard

Record baseline and SENTIENCE results on the same scenario and hardware.

| Metric | Evidence |
|---|---|
| Integration time | Engineer hours from package import to first valid decision |
| Functional correctness | Agreed scenario tests and expected action/feedback outcomes |
| Decision latency | p50 and p95 under a declared workload |
| Runtime stability | Errors, exceptions, hangs, and recovery behavior |
| Resource use | CPU and memory on named hardware |
| Control boundary | Proof that the game validates and executes actions |
| Developer value | Structured customer assessment and willingness to continue |

Set thresholds with the customer before the pilot. Never report targets as achieved results.

## 10. Go-to-market sequence

1. Keep Unity integration evidence current; record owner-reported Editor/Play Mode completion accurately and do not mislabel it as independent CI evidence.
2. Complete the file-level rights audit, native-binary provenance review, dependency/SBOM inventory, and deliverable inspection.
3. Prepare a 3–5 minute demo video and a one-page technical brief based only on verified behavior.
4. Conduct 10–15 discovery conversations with Unity developers/studios; do not imply endorsement.
5. Select one or two design partners whose project matches the verified platform and use case.
6. Run a bounded services engagement only after legal/business authorization and rights clearance; publish only approved and measured results.

## 11. Current services status

- Business model: open-source + paid services selected by the project owner on 2026-12-18.
- Service catalogue: proposed; service capacity and operating process not yet evidenced.
- Customer discovery: not yet market-validated.
- Paid services: not commercially launched; no customer or contract implied.
- Unity Editor/Play Mode completion: reported by the project owner; no independent evidence is attached to this offer document.
- Complete rights/dependency/binary audit: pending.
- Legal contracting, billing, invoicing, tax setup, and support operations: not established.
- Paid proprietary software release: not authorized under the adopted model.

**Current external positioning:** "SENTIENCE is an open-source project with planned paid integration and engineering services. Service availability depends on scope, rights review, and business/legal setup." Do not advertise an exclusive, closed-source, or generally available proprietary SDK.
