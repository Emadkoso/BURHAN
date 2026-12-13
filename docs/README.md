# SENTIENCE Documentation

**Start here:** [Project Status and Evidence Baseline](PROJECT_STATUS.md). It defines the current repository baseline, CI evidence, support classifications, and documentation authority.

## Core references

- [Architecture](ARCHITECTURE.md) — NPC Brain and Universal Agent Brain boundaries.
- [API Reference](API_REFERENCE.md) — Python, NPC, scheduler, and native bridge APIs.
- [Universal Agent Brain](UNIVERSAL_AGENT_BRAIN.md) — model adapter, memory, tools, approvals, persistence, and host responsibilities.
- [Agent Brain Evaluation Protocol](AGENT_BRAIN_EVALUATION_PROTOCOL.md) — paired evaluation design and acceptance criteria.
- [ABI and Decision Lifecycle](ABI_LIFECYCLE_REFERENCE.md) — native ABI, decision states, feedback, and lifecycle.
- [Compatibility Matrix](COMPATIBILITY_MATRIX.md) — supported targets and evidence classifications.
- [Known Limitations](KNOWN_LIMITATIONS.md) — unverified integrations and current constraints.
- [Performance and Scalability](PERFORMANCE_SCALABILITY_REPORT.md) — measurement methodology and historical results.
- [Production Integration](PRODUCTION_INTEGRATION.md) — safe host/game integration boundaries; not a production certification.
- [Python Quickstart](PYTHON_QUICKSTART.md) — beginner Python API.
- [Unity Quickstart](UNITY_QUICKSTART.md) — Unity source setup and validation caveats.
- [Existing NPC tutorial](UNITY_EXISTING_NPC_TUTORIAL.md) — Unity adapter integration.
- [Quickstart video script](VIDEO_SCRIPT.md) — script and media references.
- [Root changelog](../CHANGELOG.md) — canonical change history.

## Specialized and community material

- [Universal NPC Adapter](UNIVERSAL_NPC_ADAPTER.md) and [Universal NPC Integration](UNIVERSAL_NPC_INTEGRATION.md) — adapter-specific contracts.
- [Quick Start](QUICK_START.md) and [five-line quickstart](quickstart.md) — focused examples; the Python Quickstart is the canonical beginner walkthrough.
- [Community integrations](community/README.md) — Unreal and Godot source-only examples. These are not official engine support and are not runtime-verified.

## Documentation conventions

- The root README.md is the public overview and entry point.
- This index routes readers to detailed references; it does not redefine their technical contracts.
- Project Status is the canonical source for current validation claims.
- The root CHANGELOG.md is the canonical history. docs/CHANGELOG.md is retained as a historical summary.
- Performance values must retain their benchmark context and must not be presented as hardware-independent guarantees.
- CI, portable builds, engine runtime tests, and production certification are different evidence levels.

## العربية

ابدأ من [حالة المشروع والأدلة](PROJECT_STATUS.md)، ثم انتقل إلى [المعمارية](ARCHITECTURE.md) و[مرجع الواجهة](API_REFERENCE.md). Unity هو المحرك المستهدف رسميًا، لكن نجاح البناء المحمول لا يثبت التشغيل داخل Unity Editor أو Play Mode. تكاملات Unreal وGodot مجتمعية ومصدرية فقط دون تحقق وقت التشغيل.
