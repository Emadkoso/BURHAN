# Compatibility Matrix

**Current baseline:** [Project Status](PROJECT_STATUS.md). Engine runtime status for Unity and Godot is owner-confirmed; CI links below refer only to the listed automated checks.

## ملخص بالعربية

هذه المصفوفة تفرق بين الاختبارات الآلية المحمولة وبين تشغيل التكامل داخل محرك اللعبة. أكد مالك المشروع التشغيل الفعلي لـSENTIENCE داخل Unity وGodot. Unreal ما زال تكاملًا مجتمعيًا مصدريًا فقط.

| Component / target | Intended target | Current evidence | Classification |
|---|---|---|---|
| Python SDK | Python 3.9+ | CI matrix jobs for 3.9, 3.10, 3.11 and 3.12 succeeded in run #239 | CI tested |
| Python package | Current package metadata / wheel and source archive | Build and release-archive install smoke checks succeeded in run #239 | CI tested |
| Native C++ core / C ABI | C++17 / C99 ABI | Native consumer and lifecycle test suite; see native test instructions | Native runtime tested |
| Portable Unity C# core | .NET Standard 2.1 | Portable core CI job succeeded in run #239 | Portable build/test only |
| Unity integration | Unity project and runtime bridge | Project owner confirms actual runtime operation; exact editor/player version and reproducible run logs are not yet recorded in this matrix | Runtime integration — owner-confirmed |
| Unity native binary | Linux x86_64 artifact | Native library provenance and target-platform loading must be qualified per release target | Runtime integration does not waive binary provenance gate |
| Unreal Engine 5 | Community plugin source | No current UnrealBuildTool/UHT or PIE evidence | Community source only |
| Godot integration | Godot GDExtension / GDScript bridge | Project owner confirms actual runtime operation; exact Godot version, build target and runtime logs are not yet recorded in this matrix | Runtime integration — owner-confirmed |
| Godot 3D | Node2D / CharacterBody2D documented bridge path | Owner-confirmed Godot runtime does not establish Node3D / CharacterBody3D support | Not established for 3D path |

## Interpretation rules

- A successful CI job proves only the checks that job actually ran.
- Portable .NET compilation does not, by itself, prove Unity Editor or Play Mode execution; the separate owner-confirmed runtime report is recorded in the matrix.
- Native C ABI tests do not, by themselves, prove a game-engine integration.
- The owner-confirmed Unity and Godot runtime status does not imply support for every engine version, platform, template, NPC type, or feature.
- Unreal material is community-maintained and is not runtime-verified.
- Do not describe SENTIENCE as fully release-qualified based only on this matrix.
