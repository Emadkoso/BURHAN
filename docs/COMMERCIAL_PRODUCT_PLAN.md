# SENTIENCE Commercial Product Plan

**Status:** internal productization plan — not a statement that the product is production-certified or that commercial customers exist.  
**Repository baseline:** `main` at `34fe63e7426c45a732a274a5807475fadb0b8ca2`.

## 1. Product definition

SENTIENCE is a developer SDK with two distinct components:

- **NPC Brain:** a local, deterministic NPC decision runtime. Its core decision path does not require a hosted language model. The game remains responsible for validating and executing actions.
- **Universal Agent Brain:** a model-agnostic middleware preview that wraps a model supplied by the host application and adds memory, retrieval, bounded tool orchestration, approvals, persistence, and audit records. It is not a language model and is not production-certified.

The first commercial product wedge should be **NPC Brain for game developers**. It has a clearer buyer, a bounded integration problem, and a more defensible local/offline value proposition. Agent Brain should remain a separately labeled preview until live-model evaluations and operational controls meet release gates.

## 2. Initial customer profile

Prioritize discovery with:
1. Indie and small-to-mid-sized Unity studios that own existing NPC controllers.
2. Game teams that need deterministic, local NPC decisions and want to retain control of movement, physics, animation, and action execution.
3. Technical directors evaluating middleware for a prototype or a controlled pilot.

Do not target every game engine at once. Unity is the only officially targeted engine in the current documentation, but Unity Editor and Play Mode verification remain pending. Unreal and Godot materials are community/source-level only and are not runtime-verified.

## 3. What the product should promise

A defensible initial promise:

> A local NPC decision layer that produces inspectable, deterministic decisions and evidence while leaving game-side action validation and execution under the developer's control.

Do not promise:
- Human-level intelligence, consciousness, general intelligence, or LLM equivalence.
- Better reasoning than GPT, Claude, Gemini, or other language models.
- Production-ready Unity integration before Editor, Play Mode, existing-NPC, fallback, and shutdown tests pass.
- Official Unreal or Godot support.
- Universal performance numbers based on historical benchmark runs.

## 4. Packaging and commercial model

The repository currently documents a dual-license model: AGPL-3.0-or-later OR the SENTIENCE Commercial License. The commercial license describes these intended tiers:

| Package | Intended buyer | Commercial scope |
|---|---|---|
| Indie / Individual | One named developer | Single-seat use and distribution of compiled integrations as specified by the agreement |
| Studio | One legal studio entity | Studio-wide internal use and distribution in its own titles as specified by the agreement |
| Enterprise / SaaS / OEM | Platform or middleware provider | Separate written agreement |

**Pricing is not set in this plan.** Do not publish prices or claim a purchase workflow exists until pricing, payment, invoicing, support, renewal, and license delivery are implemented and reviewed.

**Rights gate:** the root NOTICE records historical Apache-2.0 and legacy file headers that have not yet received a file-by-file rights review. Before offering a commercial license over a particular distribution, complete a provenance and third-party notice audit and confirm that the licensor has the necessary rights to every included component. The project-level license notice must not be treated as proof that every historical file has been reconciled.

Commercial terms should receive qualified legal review before customer execution. This document is a product plan, not legal advice or a substitute for the license agreement.

## 5. Release gates before a paid production launch

### Gate A — distribution and rights
- Reconcile package metadata, release manifest, README, and license notices.
- Complete a file-by-file copyright, contributor, dependency, and third-party license audit.
- Produce a reproducible source archive and wheel with checksums and a software bill of materials.
- Publish a stable release only after the exact tagged commit passes the release workflow.

### Gate B — engine integration
- Run the Unity project in the actual Unity Editor.
- Pass Edit Mode and Play Mode tests on the declared Unity version.
- Validate an existing NPC integration, action feedback, cancellation, duplicate/late feedback, shutdown, native-library absence, and fallback to the original controller.
- Record reproducible performance and memory measurements on named hardware.
- Keep Unreal and Godot classified as unsupported/source-only until their own runtime gates pass.

### Gate C — Agent Brain
- Run a preregistered, held-out paired evaluation against the same base model without the middleware.
- Include multiple task categories, seeds, repetitions, failure cases, latency, token/cost overhead, and confidence intervals.
- Verify tool allowlists, approval boundaries, persistence recovery, budget enforcement, audit integrity, and provider failure behavior.
- Keep the component in preview until acceptance thresholds are met.

### Gate D — customer proof
- Recruit a small number of design partners for a bounded pilot.
- Measure time-to-first-decision, integration time, crash/error rate, decision latency, developer effort, and willingness to pay.
- Obtain permission before publishing any customer name, quote, logo, or result.
- Convert only pilots with demonstrated value into paid contracts.

## 6. First 90-day execution sequence

| Phase | Deliverable | Exit evidence |
|---|---|---|
| 1. Product truth | Consistent product definition, status, license metadata, and release checklist | No contradictory public claims |
| 2. Developer adoption | One tested Unity sample, concise setup, troubleshooting, API examples | A developer outside the project can reproduce the quickstart |
| 3. Reliability | Unity runtime gates, package checks, failure/fallback tests | Logs and artifacts from the exact release candidate |
| 4. Pilot | Design-partner onboarding and feedback process | Measured integration outcomes and documented feedback |
| 5. Commercial launch decision | Rights clearance, support model, pricing, license delivery, release artifacts | Explicit go/no-go review |

The sequence is a planning target, not a promise that every phase can be completed within 90 calendar days.

## 7. Product metrics

Track these before optimizing for vanity metrics:

- Activation: percentage of evaluators who reach a first valid decision.
- Time-to-value: elapsed time from installation to first working NPC.
- Integration success: percentage of pilots that complete the supported integration path.
- Reliability: crash-free sessions, error rate, and recovery/fallback success.
- Performance: p50/p95 decision latency, memory footprint, and NPC count under a reproducible workload.
- Retention: teams still using the SDK after 30 and 90 days.
- Commercial conversion: qualified pilots converted to paid licenses and renewal/expansion.

Do not report targets as achieved results. Establish baselines first, then set thresholds with pilot users.

## 8. Current honest position

The repository contains substantial implementation and documentation, and CI run #239 passed its recorded jobs. That run does not establish Unity Editor/Play Mode support; the semantic-memory holdout job was skipped; Agent Brain does not have broad live-model validation; and the project is not production-certified.

Accordingly, the correct present status is **commercialization in preparation**, not a generally available, production-certified commercial product. The next milestone is a reproducible Unity developer experience plus a completed rights/distribution audit—not a valuation claim.
