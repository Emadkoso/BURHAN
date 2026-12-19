# BURHAN Compatibility Matrix

**Canonical baseline:** [Project Status and Evidence Baseline](PROJECT_STATUS.md). This matrix reports implementation and evidence scope; it is not a blanket compatibility guarantee.

## ملخص بالعربية

توضح المصفوفة أين توجد الشيفرة، وما الذي شُغّل فعلياً، وما الذي اجتاز اختبارات آلية. لا يعني نجاح عرض تجريبي أن كل إصدار أو نظام تشغيل أو منصة تصدير معتمدة إنتاجياً.

| Component / target | Intended target | Current evidence | Classification / boundary |
|---|---|---|---|
| Python SDK | Python 3.9+ | CI matrix and package build/install checks have passed on the recorded versions | CI-tested on listed versions |
| Python package | Source distribution and wheel | Build and isolated install checks passed in CI | Packaging tested; not every deployment environment |
| Native C++ core / C ABI | C++17 core / C99 ABI | Native consumer and lifecycle tests are maintained and run in CI | Native test evidence; per-platform packaging/loading qualification remains separate |
| Agent Brain | Host-supplied LLM middleware | Offline contract suites plus one reported 20/20 live causal-memory pilot | Bounded evaluation only; not a general model uplift claim |
| Portable Unity C# core | Portable .NET target | C# lifecycle/snapshot checks in CI | Portable C# evidence only |
| Unity runtime demo | Unity 2021.3.45f1 | Owner-provided screenshot reports 15/15 goals, 15/15 keys, zero failures, and 0.28 ms total tick for 15 brains | Demonstrated for one owner-run scenario; not independently reproduced or a performance guarantee |
| Unity package / bridge | Unity 2021.3 demo project and existing-NPC bridge | Owner-confirmed Editor run after PR #209: clean Console, three NPCs spawned and acted, Quaternion warning absent, all goals reached, and simulation stopped | **Demo runtime accepted for the tested configuration**; native-plugin and exported-player qualification remains target-specific |
| Unity platforms | Windows/Linux/macOS x86_64/arm64 as applicable | Native CI/package workflows exist, but artifact presence and successful load must be checked for each exact target | Do not claim a target from source or workflow definition alone |
| Godot integration | Godot 4 GDExtension + GDScript | Owner-provided Godot 4 demo screenshot; extension and bridge source exist | Runtime demo shown; exact minor-version and export qualification still required |
| Godot 2D | Node2D / CharacterBody2D | Current documented typed bridge targets Node2D | 2D source path present; qualify exact project/version/platform |
| Godot 3D | Node3D / CharacterBody3D | No typed 3D adapter documented | Not established |
| Unreal Engine | Community integration material | Source/tutorial material only | Not engine-build or runtime qualified |
| AL-MIZAN | Configured evidence assessment | Python NPCBrain integration and policy tests | Not a universal source-authenticity or truth oracle |

## Interpretation rules

- A successful CI job proves only the checks executed by that job.
- A skipped job is not a pass.
- Portable C# tests do not prove Unity Editor, Play Mode, or exported-player behavior. The separately owner-confirmed Unity Editor run is evidence for that exact demo configuration only.
- A screenshot demonstrates one run; it does not prove reproducibility, support for all platforms, or production readiness.
- A Godot extension build does not prove the extension loads in every editor/export target.
- Native C ABI tests do not by themselves prove a game-engine integration.
- Agent Brain wraps a host-supplied model; it is not a foundation model.
- Legacy `sentience` package names, namespaces, and paths may remain in source for compatibility; the current product identity is BURHAN.

For operational limitations, see [Known Limitations](KNOWN_LIMITATIONS.md). For current evidence and release boundaries, see [Project Status](PROJECT_STATUS.md).
