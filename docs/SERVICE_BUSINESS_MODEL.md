# SENTIENCE — Open Source + Paid Services Model

**Decision status:** adopted by the project owner on 2026-12-18.  
**Commercial posture:** services-led; no paid proprietary software release is authorized by this decision.

## 1. Core model

The adopted product, licensing, packaging, service, and release decisions are recorded in [Commercial Decisions](COMMERCIAL_DECISIONS.md). The Unity package's future MIT direction remains conditional on verified rights and qualified legal review.

SENTIENCE is developed as an open-source project. The repository-root LICENSE and Python package metadata declare MIT for project-owned material. Third-party components, bundled binaries, assets, and files with separate notices remain governed by their own terms. The Unity package currently contains a separate proprietary LICENSE/NOTICE whose relationship to root MIT, historical Apache-2.0 grants, public source availability, and prior distributions is unresolved. The repository is therefore not yet confirmed to be uniformly open source at every component boundary. The MIT grant permits commercial use and redistribution subject to its conditions; it does not create exclusivity over MIT-covered code.

Revenue is earned by providing professional services around the project—not by charging for access to MIT-covered source code or claiming exclusive ownership of it.

## 2. Services that may be offered after operational and legal setup

- **Unity/game integration:** scoped help adapting a game's observation and action interfaces to the NPC Brain.
- **Custom adapters:** implementation of customer-specific bridges, provided the resulting code's ownership and license are stated clearly.
- **Engineering and customization:** agreed feature work, profiling, debugging, and integration support.
- **Maintenance and support:** version upgrades, compatibility assistance, issue triage, and agreed response windows.
- **Training and technical consulting:** architecture walkthroughs, onboarding, and developer training.
- **Agent Brain integration consulting:** model-provider integration and workflow design, while accurately describing Agent Brain as middleware—not a foundation model.

These are service categories, not claims that every service is currently staffed, available, or covered by a service-level agreement. Each engagement needs a defined scope, capability check, schedule, and acceptance criteria.

## 3. What remains open source

- MIT-covered project-owned source remains available under the applicable MIT terms.
- Existing Apache-2.0 and other file-level grants remain intact; no later notice or commercial plan retroactively withdraws rights already granted.
- Third-party dependencies and assets retain their own licenses and notices.
- Customer-specific deliverables must not be silently relicensed. Their ownership, reuse rights, contribution status, and applicable license must be agreed in writing before work begins.

Do not market the whole repository or Python package as closed-source, exclusive, confidential, or a trade secret. Do not imply that purchasing integration services is required to use, copy, modify, or redistribute MIT-covered code in accordance with its license.

## 4. Service engagement structure

A service proposal should define:
1. The customer project, engine version, platform, and technical environment.
2. Exact work items, exclusions, milestones, and estimated effort.
3. Customer-provided access, assets, specifications, and technical contact.
4. Deliverables and objective acceptance criteria.
5. Fees, payment schedule, cancellation, and change-control process.
6. Support period and response expectations, if any.
7. Confidential information handling and data/security responsibilities.
8. Ownership and licensing of pre-existing code, new contributions, and customer materials.
9. Warranty disclaimers, liability allocation, and termination terms, reviewed by a qualified lawyer.

Do not accept payment or sign customer contracts until an adult legally authorized to act for the project has arranged the required business, tax, invoicing, and legal setup. This is a necessary operational safeguard, not a software release gate.

## 5. Rights and provenance gate

Before any customer engagement that includes transferring code, binaries, assets, or other project materials:
- Complete a file-by-file rights and contributor review for the exact materials.
- Verify the provenance and license of bundled native binaries.
- Generate a dependency inventory/SBOM and preserve required third-party notices.
- Inspect the exact deliverable and document which license applies to each component.
- Obtain qualified legal review of the service agreement and IP clauses.

No paid proprietary software release, exclusive license, or closed-source package may be offered on the basis of this model. A future separate proprietary component would require a new explicit decision and its own verified chain-of-title and legal review.

## 6. Product and evidence boundaries

- NPC Brain is a local decision runtime; the host game remains responsible for validating and executing actions.
- Agent Brain is middleware around a model supplied by the host application; it is not itself an LLM.
- AL-MIZAN is an evidence-assessment component with documented integration boundaries, not a universal truth verifier.
- Do not promise consciousness, general intelligence, GPT/Claude/Gemini equivalence, or universal performance.
- Report only tests and runtime environments actually evidenced. Owner-reported Unity Editor/Play Mode completion may be recorded as owner-reported, not as independently audited CI evidence.

## 7. Launch status and no-go rules

**Current status: services model selected; commercial operations and rights review are not yet complete. The Unity package license boundary is unresolved, so do not claim that the entire repository or Unity package is uniformly open source until reviewed.**

Permitted preparation includes documentation, public project maintenance, customer discovery without commitments, service-scope drafting, use of the [Service Intake Checklist](SERVICE_INTAKE_CHECKLIST.md) and [Non-binding Service Scope Template](SERVICE_SCOPE_TEMPLATE.md), and non-confidential technical demonstrations using rights-cleared materials. Track unresolved blockers in the [Commercial Readiness Root-Cause Register](COMMERCIAL_READINESS_ROOT_CAUSE_REGISTER.md).

Do not:
- Publish a paid proprietary release or claim an exclusive license to the MIT-covered project.
- Sell or distribute an unreviewed compiled customer package.
- Promise source exclusion or closed-source delivery as part of a service.
- Publish customer names, logos, quotes, or results without permission.
- Claim that checkout, invoicing, support operations, or a service contract is ready unless actually configured and reviewed.

A commercial service launch is ready only when legal/business authorization, service capacity, rights for the exact work materials, customer terms, billing/invoicing, support process, and truthful product documentation are in place.
