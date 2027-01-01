# BURHAN Documentation

**Start here:** [Project Status and Evidence Baseline](PROJECT_STATUS.md) — current release, validation evidence, supported targets, and boundaries.

> BURHAN was previously named SENTIENCE. Legacy package names, namespaces, and source paths may still use `sentience`; these identifiers are retained where required for compatibility.

## Product and adoption
- [Product Truth and Sales Brief](PRODUCT_TRUTH_AND_SALES_BRIEF.md) — product boundaries and evidence-backed positioning.
- [Open Source + Paid Services Model](SERVICE_BUSINESS_MODEL.md) — adopted business model and boundaries.
- [Commercial Product Plan](COMMERCIAL_PRODUCT_PLAN.md) — services-led product plan and readiness gates.
- [NPC Brain Commercial Offer](NPC_BRAIN_COMMERCIAL_OFFER.md) — scoped integration and engineering service definition.
- [Service Intake Checklist](SERVICE_INTAKE_CHECKLIST.md) — technical intake and qualification.
- [Service Scope Template](SERVICE_SCOPE_TEMPLATE.md) — non-binding scope planning template, not a contract.
- [Pricing Strategy](PRICING_STRATEGY.md) — internal services-pricing policy; not a public offer or checkout.
- [Rights Audit](RIGHTS_AUDIT.md) — component-level licensing findings and unresolved provenance work.
- [Commercial Technical Audit](COMMERCIAL_TECHNICAL_AUDIT.md) — source, binary, and SBOM findings.
- [Release Checklist](../release/RELEASE_CHECKLIST.md) — source, technical, distribution, and service readiness gates.
- [Evaluator Guide](EVALUATOR_GUIDE.md) — local evaluation and evidence boundaries.

## Core references
- [Repository Map](REPOSITORY_MAP.md) — directory ownership, canonical entry points, and safe cleanup boundaries.
- [Architecture](ARCHITECTURE.md) — system layers and NPC Brain / Universal Agent Brain boundaries.
- [Architecture Audit](ARCHITECTURE_AUDIT_2026-12-20.md) — source-level findings, fixes, and remaining structural work.
- [Temporal Knowledge Ledger](TEMPORAL_KNOWLEDGE_LEDGER.md) — bitemporal fact events, correction history, and persistence contract.
- [API Reference](API_REFERENCE.md) — public API contracts.
- [Universal Agent Brain](UNIVERSAL_AGENT_BRAIN.md) — model adapter, memory, tools, approvals, and persistence.
- [Multi-Agent Governance Kernel](MULTI_AGENT_GOVERNANCE.md) — role-based agent roster, bounded task assignment, independent review, host authorization, and audit limits.
- [Agent Brain Evaluation Protocol](AGENT_BRAIN_EVALUATION_PROTOCOL.md) — evaluation design and acceptance criteria.
- [Compatibility Matrix](COMPATIBILITY_MATRIX.md) — supported targets and validation evidence.
- [Known Limitations](KNOWN_LIMITATIONS.md) — runtime, compatibility, and evidence limits.
- [Limitations and Honest Scope](LIMITATIONS.md) — performance and scope caveats.
- [Performance and Scalability Report](PERFORMANCE_SCALABILITY_REPORT.md) — historical measurements and methodology.
- [Benchmark](BENCHMARK.md) — benchmark methodology and experiment summaries.
- [ABI and Decision Lifecycle](ABI_LIFECYCLE_REFERENCE.md) — native ABI and lifecycle.
- [Production Integration](PRODUCTION_INTEGRATION.md) — host/game responsibilities; not production certification.
- [Python Quickstart](PYTHON_QUICKSTART.md) — local Python setup.
- [Unity Developer Onboarding](UNITY_DEVELOPER_ONBOARDING.md) — Unity package setup and existing-NPC wiring.
- [Unity Quickstart](UNITY_QUICKSTART.md) — Unity setup and troubleshooting.
- [Unity Existing-NPC Tutorial](UNITY_EXISTING_NPC_TUTORIAL.md) — Unity adapter integration.
- [Godot Existing-NPC Tutorial](community/GODOT_EXISTING_NPC_TUTORIAL.md) — Godot GDExtension and GDScript integration.
- [Root changelog](../CHANGELOG.md) — canonical change history.

## Quickstarts and community material
- [Knowledge-to-Consequence Architecture](KNOWLEDGE_TO_CONSEQUENCE_ARCHITECTURE.md) — durable decision lifecycle, authorization, execution, outcome evaluation, and verified-feedback retrieval.
- [Five-line bilingual quickstart](quickstart.md) — compact starter example.
- [Universal NPC Adapter](UNIVERSAL_NPC_ADAPTER.md) and [Universal NPC Integration](UNIVERSAL_NPC_INTEGRATION.md) — adapter-specific contracts.
- [Engine integration guides](community/README.md) — Godot integration and Unreal source material.

## Historical records and audit trail

- [Historical changelog](CHANGELOG.md) — retained release-era notes; the root [CHANGELOG](../CHANGELOG.md) is the canonical current history.
- [Pull Request Backlog Archive](PR_BACKLOG_ARCHIVE.md) — historical dispositions and recovery references for deferred or closed work.
- [Repository Audit Report](archive/AUDIT_REPORT.md) — retained audit findings.
- [Experiment Log](archive/EXPERIMENT_LOG.md) — recorded research and engineering experiment notes.
- [IP and Cleanup Audit](../IP_AUDIT_CLEANUP.md) — historical rights and repository-cleanup findings.

These records are historical snapshots. Verify current source, pull-request, CI, and licensing state before treating an entry as current.

## Documentation conventions
- The root README is the public overview and entry point.
- This index routes readers to detailed references; it does not redefine their technical contracts.
- Project Status is the canonical source for current validation claims.
- The root CHANGELOG.md is the canonical change history; docs/CHANGELOG.md is historical material.
- Performance figures must retain benchmark context and must not be presented as hardware-independent guarantees.
- CI, portable builds, engine runtime tests, and production qualification are distinct evidence levels.
- A skipped CI job is not a pass.
- Owner-reported runtime evidence must be labeled separately from independently reproducible evidence.

## Licensing and business model

BURHAN follows an **open-source + paid-services** direction. The root project and Python package declare MIT for project-owned material; third-party components and separately noticed files retain their own terms. The Unity package currently has a separate proprietary notice whose relationship to root MIT and historical grants remains under review. Do not claim uniform licensing across the repository or Unity package. Paid services are not yet represented as commercially available. See [Rights Audit](RIGHTS_AUDIT.md) and [Service Business Model](SERVICE_BUSINESS_MODEL.md).

## العربية

ابدأ من [حالة مشروع BURHAN والأدلة](PROJECT_STATUS.md)، ثم راجع [المعمارية](ARCHITECTURE.md) و[مرجع الواجهة](API_REFERENCE.md). الاسم الحالي هو BURHAN، وقد تبقى أسماء SENTIENCE القديمة في المسارات والحزم والواجهات البرمجية لأسباب توافقية. نموذج العمل المقصود هو المصدر المفتوح مع خدمات هندسية مدفوعة، مع بقاء مراجعة التراخيص والحقوق غير مكتملة. وجود التكامل أو نجاح CI لا يعني اعتماد كل منصة إنتاجياً.


