# SENTIENCE Commercial Product Plan

**Status:** internal productization plan — not a statement that the product is production-certified or that commercial customers exist.

## 1. Product definition

SENTIENCE is a developer SDK with two distinct components:

- **NPC Brain:** a local, deterministic NPC decision runtime. Its core decision path does not require a hosted language model. The game remains responsible for validating and executing actions.
- **Universal Agent Brain:** a model-agnostic middleware preview that wraps a model supplied by the host application and adds memory, retrieval, bounded tool orchestration, approvals, persistence, and audit records. It is not a language model and is not production-certified.

The target commercial model is **fully proprietary and closed-source**. Customers receive compiled deliverables only under a signed commercial agreement; source access is not included by default. NPC Brain is the first commercial product focus. The first offer is a tightly scoped Unity design-partner pilot, not a general-purpose production SDK. Its product and acceptance boundaries are defined in [NPC Brain Commercial Offer](NPC_BRAIN_COMMERCIAL_OFFER.md). Agent Brain remains a separately labeled development preview until live-model evaluations and operational controls meet release gates.

## 2. Initial customer profile

Prioritize discovery with:
1. Indie and small-to-mid-sized Unity studios that own existing NPC controllers.
2. Game teams that need deterministic, local NPC decisions and want to retain control of movement, physics, animation, and action execution.
3. Technical directors evaluating middleware for a prototype or a controlled pilot.

Unity is the only officially targeted engine in the current documentation, but Unity Editor and Play Mode verification remain pending. Unreal and Godot materials are community/source-level only and are not runtime-verified.

## 3. Defensible product promise

> A local NPC decision layer that produces inspectable, deterministic decisions and evidence while leaving game-side action validation and execution under the developer's control.

Do not promise consciousness, general intelligence, LLM equivalence, superiority to general-purpose models, production-ready Unity integration before runtime gates pass, or universal performance based on historical benchmarks.

## 4. Proprietary packaging and commercial model

The intended customer delivery is compiled/object-code SDK components, integrations, and runtime packages. SENTIENCE source code is not included by default. The adopted internal target ranges are $149–$249 for a Unity/Fab developer asset, $299–$399 for a Cognitive Engine license, and $999–$2,999 for a Studio Commercial License; see [Pricing Strategy](PRICING_STRATEGY.md). These are planning ranges, not currently purchasable offers or validated market-clearing prices.

| Proposed agreement | Intended buyer | Scope to define in signed order |
|---|---|---|
| Individual / Indie | One named developer | Seat, project scope, permitted compiled distribution |
| Studio | One legal studio entity | Authorized staff, internal use, distribution in its own titles |
| Enterprise / SaaS / OEM | Platform or middleware provider | Hosted deployment, embedding, OEM and sublicensing rights |

Payment, invoicing, support operations, renewal, and automated license delivery are not yet implemented. Do not claim that a purchase workflow exists. Final public prices and SKU boundaries remain subject to customer discovery, release qualification, and legal review.

**Rights gate:** historical Apache-2.0, AGPL-3.0, legacy file headers, contributor rights, and third-party dependencies require a file-by-file audit. Previously granted licenses remain applicable to copies distributed under those earlier terms. Before shipping a closed-source distribution, confirm that every included component is owned by the Licensor or can lawfully be included in compiled form; exclude or replace anything that cannot. A repository-level notice is not proof of complete rights clearance.

The customer-facing agreement is a draft and requires qualified legal review before execution.

## 5. Release gates before a paid production launch

### Gate A — distribution and rights
- Reconcile package metadata, release manifest, README, and license notices.
- Complete a file-by-file copyright, contributor, dependency, and third-party license audit.
- Confirm proprietary distribution rights for every component in the exact release archive.
- Produce reproducible compiled packages, checksums, and a software bill of materials.
- Inspect the archive to ensure no SENTIENCE source files are included unless separately authorized.
- Publish a stable release only after the exact tagged commit passes the release workflow.

### Gate B — engine integration
- Run the Unity project in the actual Unity Editor.
- Pass Edit Mode and Play Mode tests on the declared Unity version.
- Validate existing-NPC integration, action feedback, cancellation, duplicate/late feedback, shutdown, native-library absence, and fallback.
- Record reproducible performance and memory measurements on named hardware.
- Keep Unreal and Godot classified as unsupported/source-only until their own runtime gates pass.

### Gate C — Agent Brain
- Run a preregistered, held-out paired evaluation against the same base model without middleware.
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
| 1. Product truth | Consistent proprietary product definition, status, license metadata, release checklist | No contradictory licensing claims |
| 2. Developer adoption | One tested Unity sample, concise setup, troubleshooting, API examples | An external developer reproduces quickstart |
| 3. Reliability | Unity runtime gates, package checks, failure/fallback tests | Logs and artifacts from exact release candidate |
| 4. Pilot | Design-partner onboarding and feedback process | Measured integration outcomes |
| 5. Commercial launch decision | Rights clearance, support model, pricing, signed license workflow, release artifacts | Explicit go/no-go review |

The sequence is a planning target, not a promise that every phase can be completed within 90 calendar days.

## 7. Product metrics

Track activation, time-to-value, integration success, reliability, p50/p95 latency, memory footprint, retention, qualified pilot conversion, and renewal. Establish baselines before setting targets; do not report targets as achieved results.

## 8. Current honest position

The repository is private and the intended licensing model is proprietary and closed-source. The repository contains substantial implementation and documentation, and CI run #239 passed its recorded jobs. That run does not establish Unity Editor/Play Mode support; the semantic-memory holdout job was skipped; Agent Brain does not have broad live-model validation; and the project is not production-certified.

The correct status is **commercialization in preparation**, not a generally available, production-certified commercial product. The next milestone is a reproducible Unity Editor/Play Mode sample, a release-qualified compiled package, completed rights and distribution audits, and one or two qualified design-partner pilots. The offer definition is documented in [NPC Brain Commercial Offer](NPC_BRAIN_COMMERCIAL_OFFER.md).
