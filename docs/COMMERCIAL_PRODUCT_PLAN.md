# SENTIENCE Commercial Product Plan

**Status:** internal commercialization plan. This document is not a production certification, customer commitment, legal opinion, or active sales offer.  
**Evidence baseline:** 2026-12-18 — see [Project Status](PROJECT_STATUS.md).

## 1. Product definition

SENTIENCE contains two separate products/technical paths:

- **NPC Brain:** a local decision runtime for game NPCs. It processes structured observations and returns inspectable decisions. The host game remains responsible for validation and action execution.
- **Universal Agent Brain:** a development-preview middleware layer around a chat model supplied by the host application. It adds persistent memory, retrieval, bounded tool orchestration, approvals, and audit records. It is not a foundation model or LLM replacement.

AL-MIZAN is an evidence-assessment component in the Python NPCBrain path, not a general-purpose truth engine or a governance layer available identically in every runtime.

## 2. Current product maturity

The repository contains substantial implementation, integration source, examples, automated tests, benchmarks, and packaging workflows. Main CI run #968 passed eight executed jobs; the live GPT acceptance job was skipped. This is not production certification.

PR #110 proposes additional native cross-platform workflow coverage and remains unmerged. Its inspected validation jobs failed; the cause remains unresolved. Its changes are not part of main and must not be marketed as shipped functionality.

Unity and Godot integration source exists. The current CI evidence does not establish Unity Editor/Play Mode acceptance, exact release-platform qualification, or complete Godot platform qualification. Unreal remains community source material without engine runtime validation.

## 3. Defensible product promise

> A local NPC decision layer that produces inspectable decisions and evidence while leaving game-side validation and execution under the developer's control.

Do not promise consciousness, general intelligence, equivalence to a language model, guaranteed superiority over Behavior Trees/GOAP/LLMs, universal performance, or production safety.

Agent Brain's defensible description is provider-neutral cognitive middleware that can provide persistent context and controlled tool orchestration around a host-supplied model. Do not claim general model-quality improvement until a preregistered, held-out paired evaluation supports it.

## 4. Licensing and rights boundary

Current licensing signals are not uniform:

- Root `LICENSE` and Python package metadata declare MIT for project-owned material, subject to third-party terms.
- The Unity package has its own package-level proprietary notice and historical-rights qualifications.
- Other files and dependencies may carry separate notices or obligations.

Accordingly, do not describe the whole repository or Python distribution as proprietary. The future commercial strategy may offer separately assembled, rights-cleared compiled deliverables under written commercial terms, but that is a target model—not a blanket change to existing grants or historical copies.

The [Rights Audit](RIGHTS_AUDIT.md) remains incomplete. File-by-file chain of title, contributor and historical rights, native binary provenance, dependency/SBOM review, and exact archive inspection are blocking gates. Obtain qualified legal review before commercial distribution or customer agreements.

## 5. Internal pricing targets

The current internal planning ranges are recorded in [Pricing Strategy](PRICING_STRATEGY.md):

| Proposed offer | Internal target range | Status |
|---|---:|---|
| Unity / Fab developer asset | $149–$249 | Planning only |
| Cognitive Engine license | $299–$399 | Planning only |
| Studio Commercial License | $999–$2,999 | Planning only |

These are not validated market-clearing prices, purchasable offers, or checkout configuration. They require customer discovery, scope definition, release qualification, and legal review. No payment, invoicing, automated license delivery, renewal, or support operation is currently implemented.

## 6. Release gates

### A. Rights and distribution
- Complete file-by-file authorship, contributor, license, and dependency review.
- Resolve native binary provenance and generate a versioned SBOM.
- Inspect the exact candidate archive and verify that every included component can be distributed under its applicable terms.
- Reconcile LICENSE, package metadata, NOTICE files, manifests, and release notes without removing prior grants.

### B. Engine integration
- Run the exact Unity package in the Unity Editor.
- Pass Edit Mode and Play Mode tests on declared versions and platforms.
- Test existing-NPC observation, action submission, cancellation, late/duplicate feedback, shutdown, missing native library, and fallback.
- Qualify each Godot/Unreal platform separately before making support claims.

### C. Agent Brain
- Execute preregistered held-out paired evaluation against the same base model.
- Report task-level outcomes, paired confidence intervals, latency, model calls, provider-reported usage/cost, failures, and exclusions.
- Test prompt injection, tenant isolation, approval replay, persistence recovery, budgets, and provider failures.
- Keep the component in preview until the release gates pass.

### D. Customer validation
- Conduct a bounded, supervised design-partner evaluation using rights-cleared materials.
- Measure integration time, reliability, latency, memory footprint, developer effort, and willingness to pay.
- Obtain permission before publishing customer identities, quotes, logos, or results.

## 7. Current commercial position

**Commercialization in preparation; not generally available and not production-certified.** The next decision should be based on completed rights review, exact release artifact qualification, engine runtime evidence, Agent Brain live-model evaluation, and customer validation—not on documentation or CI success alone.
