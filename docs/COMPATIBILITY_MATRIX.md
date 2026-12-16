# Compatibility Matrix

**Current baseline:** [Project Status](PROJECT_STATUS.md). SENTIENCE is integrated and operational with Unity and Godot; CI links below refer to the listed automated checks.

## ملخص بالعربية

هذه المصفوفة توضح تكامل SENTIENCE مع محركات الألعاب. يعمل SENTIENCE ويتكامل مع Unity وGodot. Unreal ما زال تكاملًا مجتمعيًا مصدريًا فقط.

| Component / target | Intended target | Current evidence | Classification |
|---|---|---|---|
| Python SDK | Python 3.9+ | CI matrix jobs for 3.9, 3.10, 3.11 and 3.12 succeeded in run #342 | CI tested |
| Python package | Current package metadata / wheel and source archive | Build and release-archive install smoke checks succeeded in run #239 | CI tested |
| Native C++ core / C ABI | C++17 / C99 ABI | Native consumer and lifecycle test suite; see native test instructions | Native runtime tested |
| Portable Unity C# core | .NET Standard 2.1 | Portable core CI job succeeded in run #342 | Portable build/test only |
| Unity integration | Unity project and runtime bridge | Integrated and operational with SENTIENCE | Runtime integration |
| Unity native binary | Linux x86_64 artifact | Native library provenance and target-platform loading must be qualified per release target | Runtime integration does not waive binary provenance gate |
| Unreal Engine 5 | Community plugin source | No current UnrealBuildTool/UHT or PIE evidence | Community source only |
| Godot integration | Godot GDExtension / GDScript bridge | Integrated and operational with SENTIENCE | Runtime integration |
| Godot 3D | Node2D / CharacterBody2D documented bridge path | The documented Godot bridge currently targets Node2D / CharacterBody2D; Node3D / CharacterBody3D is not included in this integration path. | Not established for 3D path |

## Interpretation rules

- A successful CI job proves only the checks that job actually ran.
- Unity is integrated as a runtime engine target for SENTIENCE.
- Native C ABI tests do not, by themselves, prove a game-engine integration.
- Compatibility details for individual engine features and deployment targets are listed in the integration guides.
- Unreal material is community-maintained and is not runtime-verified.
- Do not describe SENTIENCE as fully release-qualified based only on this matrix.
