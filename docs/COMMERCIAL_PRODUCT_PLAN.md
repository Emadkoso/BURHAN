# SENTIENCE Commercial Product Plan

**Status:** internal services-led commercialization plan. This is not a claim that paid services are currently available or that the product is production-certified.

## 1. Adopted business model

The project owner selected **open source + paid services** on 2026-12-18.

SENTIENCE is not being positioned as a proprietary closed-source SDK. The root project and Python package declare MIT for project-owned material; third-party components and separately licensed files remain under their own terms. MIT-covered code may be commercially used and redistributed under the MIT conditions, so the business must not promise exclusivity over that code.

The revenue model is professional services around the open-source project: integration, custom adapters, engineering/customization, maintenance/support, training, and technical consulting. The canonical rules are in [SENTIENCE Open Source + Paid Services Model](SERVICE_BUSINESS_MODEL.md). Operational planning aids: [Service Intake Checklist](SERVICE_INTAKE_CHECKLIST.md) and [Non-binding Service Scope Template](SERVICE_SCOPE_TEMPLATE.md).

## 2. Product definition

- **NPC Brain:** local NPC decision runtime. The game remains responsible for validating and executing actions.
- **Universal Agent Brain:** model-agnostic middleware around a model supplied by the host application; adds memory, retrieval, bounded tool orchestration, approvals, persistence, and audit records. It is not itself a language model.
- **AL-MIZAN:** evidence-assessment component with specific integration boundaries; not a universal truth verifier.

NPC Brain is the first focus for Unity integration services. Agent Brain remains a separately described middleware capability; do not sell it as a foundation model or claim broad live-model performance gains without appropriate evaluation.

## 3. Initial customer profile

Prioritize discovery with:
1. Indie and small-to-mid-sized Unity studios that own existing NPC controllers.
2. Game teams needing local NPC decision logic while retaining control of movement, physics, animation, and action execution.
3. Technical leads evaluating integration, custom adapters, or engineering support.

Qualify every engagement against the actual engine version, target platform, codebase, and available evidence. Unreal/Godot service work must be scoped to the specific verified capabilities and must not be inferred from source materials alone.

## 4. Service catalogue

| Service | Example scope | Required acceptance evidence |
|---|---|---|
| Unity integration | Connect a game's observation/action contract to NPC Brain | Reproducible integration in the named customer environment |
| Custom adapter | Bridge an existing NPC controller or game-specific API | Adapter tests and documented host responsibilities |
| Engineering/customization | Agreed feature, bug fix, or performance investigation | Written acceptance criteria and test report |
| Maintenance/support | Upgrades, compatibility triage, issue investigation | Defined support window and response expectations |
| Training/consulting | Architecture review, onboarding, developer training | Agreed agenda and delivered materials |
| Agent Brain integration | Connect host-selected model/provider and tools | Provider-specific contract tests; no general model-quality claim |

These are proposed service lines, not a statement that a staffed service operation, SLA, billing system, or customer contract currently exists.

## 5. Engagement design

Start with customer discovery and a bounded technical assessment. A paid engagement may proceed only after:
- A legally authorized adult/business operator is responsible for contracting, invoicing, taxes, and customer obligations.
- The exact deliverables and all included code/assets/binaries have a documented rights basis.
- A qualified lawyer has reviewed the service agreement, IP clauses, confidentiality, liability, and payment terms.
- Scope, schedule, acceptance criteria, support expectations, and exclusions are agreed in writing.

A service engagement may include code contributions, but it must state whether they remain under MIT, another existing license, or a separately negotiated license that the project has the rights to grant. Do not silently relicense pre-existing MIT/Apache-licensed material or customer-owned code.

## 6. Rights and distribution gate

The rights audit remains incomplete. Before transferring any code, binary, or asset to a customer, review the exact deliverable file-by-file, verify contributor/ownership history and bundled binary provenance, produce an SBOM/dependency inventory, preserve third-party notices, and obtain qualified legal review.

No paid proprietary release, exclusive license, or closed-source package is part of the adopted model. No commercial distribution should be represented as rights-cleared until the exact materials have passed the review.

## 7. Technical evidence and claims

Do not promise consciousness, general intelligence, replacement of every behavior tree/GOAP/navigation system, GPT/Claude/Gemini equivalence, or universal performance. Distinguish automated CI checks from Unity Editor/Play Mode execution and distinguish owner-reported verification from independently recorded evidence. Agent Brain live-model claims require paired, held-out evaluation and operational-control evidence.

## 8. Execution sequence

| Phase | Deliverable | Exit evidence |
|---|---|---|
| 1. Positioning | Align README, package metadata, offer, rights audit, and release manifest with services model | No contradictory proprietary-SDK claims |
| 2. Legal/business setup | Authorized contracting operator, reviewed service agreement, invoicing/tax process | Written approval and operational readiness |
| 3. Service readiness | Scope templates, support process, intake checklist, acceptance report | Rehearsed end-to-end engagement workflow |
| 4. Rights readiness | File-level chain-of-title, binary provenance, dependency/SBOM, archive review | Exact deliverable documented and approved |
| 5. Customer discovery | Interview Unity teams and validate service demand | Recorded, permissioned feedback; no implied endorsement |
| 6. First engagement | Bounded integration/customization service | Accepted deliverables and measured customer outcome |

This is a sequence, not a promised 90-day launch timeline.

## 9. Current honest position

The model has been selected, but paid commercial operations are **not yet launched**. The repository is publicly accessible and has a root MIT grant for project-owned material, but component-level notices differ. In particular, the Unity package still has a separate proprietary notice whose relationship to root MIT and historical grants is unresolved; do not describe the entire repository or Unity package as uniformly open source until qualified review resolves this. The rights audit is incomplete; billing, invoicing, legal contracting, support operations, and service capacity have not been established by the available evidence.

The correct status is **services-led commercialization preparation**. Do not publish a paid software release or claim an exclusive license. See [Rights Audit](RIGHTS_AUDIT.md), [Service Business Model](SERVICE_BUSINESS_MODEL.md), and [NPC Brain Commercial Offer](NPC_BRAIN_COMMERCIAL_OFFER.md).
