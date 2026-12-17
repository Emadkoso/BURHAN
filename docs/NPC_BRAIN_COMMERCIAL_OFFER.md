# SENTIENCE NPC Brain — Commercial Offer Definition

**Document type:** internal product and sales specification  
**Status:** design-partner offer definition; not a public availability or production-readiness claim  
**Product priority:** first commercial product  
**Last updated:** 2026-12-15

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

## 4. Offer format: paid design-partner pilot

Before general availability, sell a scoped technical pilot rather than an unrestricted production license.

| Element | Pilot definition |
|---|---|
| Duration | 2–4 weeks after technical kickoff; scheduling depends on access to a test project |
| Scope | One Unity project, one NPC archetype, one bounded gameplay scenario |
| Deliverables | Private compiled evaluation package when packaging gates pass; integration guidance; agreed sample; test report; issue list and next-step recommendation |
| Customer input | Unity project or isolated reproduction, NPC observation/action contract, target Unity version/platform, named technical contact |
| Success evidence | Project opens, sample runs in the agreed environment, decisions are inspectable, game-side action validation remains authoritative, agreed test cases pass |
| Exclusions | Source-code access, unlimited support, additional engines, broad production deployment, bespoke model hosting, guaranteed game outcomes |
| Conversion | Studio license or expanded integration scope only after acceptance and a separately signed agreement |

Do not promise a compiled pilot package until the exact package has passed the distribution, rights, and target-runtime gates. Until then, discovery interviews and technical scoping are appropriate; a customer should not be told that a production-ready SDK is available.

## 5. Technical scope and current product boundaries

### Intended initial target
- Unity 2021.3 LTS, with the demo currently pinned to 2021.3.45f1.
- C# Unity package and its native adapter only for platforms whose native binary, loading, and runtime behavior have been verified.
- The current documentation identifies a Linux x86_64 native adapter binary. Other platforms require their own native build and validation.

### Existing implementation that must not be oversold
- `SentienceAgent` is a tilemap-oriented demo component and is not a universal drop-in for arbitrary NPC controllers.
- `SentienceExistingNpcBridge` exposes observation and action-executor interfaces. A real game must provide and validate those components.
- The tutorial currently does not supply a verified, reusable NavMeshAgent or CharacterController executor.
- Unity Editor, Edit Mode, Play Mode, and built-player verification are still required. Portable .NET checks are not substitutes.
- The game must validate each action and report truthful acceptance/completion/failure feedback.
- Unreal and Godot are not part of this offer.

## 6. Product packaging requirements

A customer-facing package must:
1. Be built from a pinned, tagged commit.
2. Contain only the intended compiled/object-code deliverables and required runtime assets; no SENTIENCE source by default.
3. Include package metadata, version, supported Unity version, supported platform, install instructions, compatibility notes, and a license notice.
4. Include SHA-256 checksums and an SBOM/dependency inventory.
5. Be tested in a clean Unity project and on the declared target platform.
6. Include a minimal working sample and a troubleshooting guide.
7. Have a release-specific test report and known-limitations statement.
8. Be distributed only after the complete rights/provenance audit and legal review of the customer agreement.

## 7. Commercial structure

Adopt the following target ranges for internal planning and customer discovery; they are not yet public offers or configured checkout prices. See [SENTIENCE Pricing Strategy](PRICING_STRATEGY.md) for scope, exclusions, and release gates.

- **Unity / Fab developer asset — $149–$249:** individual developer or small-team package, with exact seats, projects, platforms, updates, and compiled redistribution rights defined before launch.
- **Cognitive Engine license — $299–$399:** broader runtime license; included components and permitted deployment contexts must be explicit. This does not imply that Agent Brain is a foundation model or production-certified.
- **Studio Commercial License — $999–$2,999:** studio-use license with named entity, authorized projects/personnel, and compiled distribution in the studio's own titles defined in writing.

Enterprise, OEM, hosted-service, sublicensing, and source-access rights are not included automatically and require separate evaluation. The ranges are targets, not final public prices; willingness to pay, release readiness, and license terms must be validated.

The first paid pilot is a scoped services-plus-evaluation agreement. The contract must clearly define deliverables, permitted use, duration, support, confidentiality, feedback rights, liability, and termination. Obtain qualified legal review before signing.

## 8. Discovery questions and qualification

A lead is qualified only when the team can answer:
- Which Unity version and target platform are in use?
- Is the goal a new NPC prototype or integration with an existing controller?
- What observations can the game provide each decision tick?
- What actions may the NPC request, and which game system validates them?
- What baseline is being replaced or compared (behavior tree, state machine, GOAP, custom code)?
- What measurable result would justify paying for the pilot?
- Who owns technical integration and acceptance?

Decline or defer projects requiring unverified platforms, unsupported engines, source-code delivery, or claims outside the documented scope.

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

1. Finish the Unity sample and actual Editor/Play Mode validation.
2. Complete the package build, native-platform matrix, rights audit, SBOM, and source-exclusion checks.
3. Prepare a 3–5 minute demo video and a one-page technical brief based only on verified behavior.
4. Conduct 10–15 discovery conversations with Unity developers/studios; do not imply endorsement.
5. Select one or two design partners whose project matches the verified platform and use case.
6. Run a bounded pilot, publish only approved and measured results, then decide whether to open a paid stable release.

## 11. Current sales status

- Product definition: drafted.
- Customer segment: initial hypothesis; not market-validated.
- Paid design-partner pilot: defined on paper; no customer or contract implied.
- Unity runtime: not yet verified in Unity Editor/Play Mode.
- Compiled closed-source distribution: not yet release-qualified.
- Complete rights/dependency/binary audit: pending.
- Target pricing ranges: adopted internally; final public prices, checkout, billing, invoicing, and automated license delivery are not set up.
- Stable commercial release: not available.

**Current external positioning:** "SENTIENCE is preparing a private Unity NPC Brain design-partner evaluation. Availability is subject to target-project and platform qualification." Do not advertise a production-ready or generally available SDK yet.
