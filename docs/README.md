# SENTIENCE Documentation

**Start here:** [Project Status and Evidence Baseline](PROJECT_STATUS.md) — current CI evidence, supported targets, and validation boundaries.

## Product and adoption
- [Product Truth and Sales Brief](PRODUCT_TRUTH_AND_SALES_BRIEF.md) — product boundaries, evidence-backed claims, and positioning.
- [SENTIENCE Open Source + Paid Services Model](SERVICE_BUSINESS_MODEL.md) — adopted business model and boundaries.
- [Commercial Product Plan](COMMERCIAL_PRODUCT_PLAN.md) — services-led product plan and readiness gates.
- [NPC Brain Commercial Offer](NPC_BRAIN_COMMERCIAL_OFFER.md) — scoped integration and engineering service definition.
- [Service Intake Checklist](SERVICE_INTAKE_CHECKLIST.md) — technical intake and qualification.
- [Service Scope Template](SERVICE_SCOPE_TEMPLATE.md) — non-binding scope planning template, not a contract.
- [Pricing Strategy](PRICING_STRATEGY.md) — internal services-pricing policy; not a public offer or checkout.
- [Rights Audit](RIGHTS_AUDIT.md) — component-level licensing findings and unresolved provenance work.
- [Release Checklist](../release/RELEASE_CHECKLIST.md) — source, technical, distribution, and service readiness gates.
- [Evaluator Guide](EVALUATOR_GUIDE.md) — local evaluation and evidence boundaries.

## Core references
- [Architecture](ARCHITECTURE.md) — system layers and NPC Brain / Universal Agent Brain boundaries.
- [API Reference](API_REFERENCE.md) — public API contracts.
- [Universal Agent Brain](UNIVERSAL_AGENT_BRAIN.md) — model adapter, memory, tools, approvals, persistence.
- [Agent Brain Evaluation Protocol](AGENT_BRAIN_EVALUATION_PROTOCOL.md) — evaluation design and acceptance criteria.
- [Compatibility Matrix](COMPATIBILITY_MATRIX.md) — supported targets and evidence classifications.
- [Known Limitations](KNOWN_LIMITATIONS.md) — runtime, compatibility, and evidence limits.
- [Limitations and Honest Scope](LIMITATIONS.md) — performance and scope caveats.
- [Performance and Scalability Report](PERFORMANCE_SCALABILITY_REPORT.md) — historical measurements and methodology.
- [Benchmark](BENCHMARK.md) — benchmark methodology and experiment summaries.
- [ABI and Decision Lifecycle](ABI_LIFECYCLE_REFERENCE.md) — native ABI and lifecycle.
- [Production Integration](PRODUCTION_INTEGRATION.md) — host/game responsibilities; not production certification.
- [Python Quickstart](PYTHON_QUICKSTART.md) — local Python setup.
- [Unity Developer Onboarding](UNITY_DEVELOPER_ONBOARDING.md) — package setup, existing-NPC wiring, and validation checklist.
- [Unity Quickstart](UNITY_QUICKSTART.md) — Unity setup and troubleshooting.
- [Existing NPC tutorial](UNITY_EXISTING_NPC_TUTORIAL.md) — Unity adapter integration.
- [Root changelog](../CHANGELOG.md) — canonical change history.

## Quickstarts and community material
- [Five-line bilingual quickstart](quickstart.md) — compact starter example.
- [Universal NPC Adapter](UNIVERSAL_NPC_ADAPTER.md) and [Universal NPC Integration](UNIVERSAL_NPC_INTEGRATION.md) — adapter-specific contracts.
- [Engine integration guides](community/README.md) — Godot integration and Unreal community source.

## Documentation conventions
- The root README is the public overview and entry point.
- This index routes readers to detailed references; it does not redefine their technical contracts.
- Project Status is the canonical source for current validation claims.
- The root CHANGELOG is the canonical change history; docs/CHANGELOG.md is historical material.
- Performance figures must retain benchmark context and must not be presented as hardware-independent guarantees.
- CI, portable builds, engine runtime tests, and production certification are distinct evidence levels.
- A skipped CI job is not a pass.
- Label owner-reported runtime checks separately from independently recorded evidence.

## Licensing and business model
SENTIENCE follows an **open-source + paid-services** model. The root project and Python package declare MIT for project-owned material; third-party components and separately noticed files retain their own terms. The Unity package currently has a separate proprietary notice whose relationship to the root MIT grant and historical grants remains under review. Do not claim uniform licensing across the entire repository or Unity package. Paid services are not yet represented as commercially available. See [Rights Audit](RIGHTS_AUDIT.md) and [Service Business Model](SERVICE_BUSINESS_MODEL.md).

## العربية
ابدأ من [حالة المشروع والأدلة](PROJECT_STATUS.md)، ثم راجع [المعمارية](ARCHITECTURE.md) و[مرجع الواجهة](API_REFERENCE.md). نموذج المشروع هو المصدر المفتوح مع خدمات مدفوعة، مع بقاء اختلاف التراخيص بين مكونات المستودع قيد المراجعة. لا يعني وجود التكامل أو نجاح CI اعتماد كل منصة أو إصدار.
