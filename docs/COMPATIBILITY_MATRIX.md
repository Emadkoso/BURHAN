# Compatibility Matrix

**Current baseline:** [Project Status](PROJECT_STATUS.md). This matrix reports evidence scope, not a blanket compatibility guarantee.

## ملخص بالعربية

توضح هذه المصفوفة ما هو موجود في المستودع وما تم التحقق منه. وجود تكامل أو نجاح اختبار آلي لا يعني اعتماد كل إصدار أو منصة أو مشروع لعبة.

| Component / target | Intended target | Current evidence | Classification / boundary |
|---|---|---|---|
| Python SDK | Python 3.9+ | Main CI #968 Python 3.9–3.12 jobs and distribution checks passed | CI tested on listed versions |
| Python package | Wheel and source distribution | Build and isolated install checks passed in main CI #968 | Build/install tested; not a guarantee for every environment |
| Native C++ core / C ABI | C++17 core / C99 ABI | Native consumer and lifecycle test sources and CI checks | Native test process; target-specific release qualification remains separate |
| Portable Unity C# core | Portable .NET target | C# semantic-memory lifecycle job passed in main CI #968 | Portable C# test only |
| Unity integration | Unity 2021.3 package and runtime bridge | Source and runtime bridge exist; owner reports Editor/Play Mode issues resolved | Owner-reported runtime status; independent Editor/Play Mode artifacts and built-player qualification are not recorded here |
| Unity native binary | Linux x86_64 | Bundled native library exists | Do not infer Windows/macOS support; binary provenance and target loading require qualification |
| Godot integration | Godot 2D / GDExtension and GDScript | Community bridge and extension source exist | Integration source present; per-version/platform release qualification required |
| Godot 3D | Node3D / CharacterBody3D | Not included in the documented bridge path | Not established |
| Unreal Engine 5 | Community plugin source | Source materials exist; no UnrealBuildTool/UHT or runtime evidence recorded | Source only; not runtime-validated |
| Universal Agent Brain | Host-supplied model middleware | Offline runtime tests, memory/tool/approval contracts, benchmark tooling | Development preview; no broad held-out live-model uplift established |
| AL-MIZAN | Python NPCBrain evidence-assessment path | Evidence assessment and policy tests exist | Not a universal truth verifier or cross-runtime governance layer |

## Interpretation rules

- A successful CI job proves only the checks that job actually ran.
- A skipped job is not a pass.
- A portable C# build is not Unity Editor, Play Mode, or built-player verification.
- Owner-reported runtime testing must be labeled as such unless reproducible independent evidence is attached.
- Native C ABI tests do not, by themselves, prove a game-engine integration.
- Godot bridge source does not establish support for every Godot version or platform.
- Unreal material is community-maintained source and is not runtime-verified.
- Agent Brain wraps a host-supplied model; it is not a foundation model.
- Do not describe SENTIENCE as fully release-qualified based only on this matrix.

For operational limitations, see [Known Limitations](KNOWN_LIMITATIONS.md). For current workflow and release evidence, see [Project Status](PROJECT_STATUS.md).
