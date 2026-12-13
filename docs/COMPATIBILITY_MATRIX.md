# Compatibility Matrix

**Current baseline:** [Project Status](PROJECT_STATUS.md), main commit 21535e6, CI [run #239](https://github.com/Emadkoso/Npc-brain-/actions/runs/49159843601).

## ملخص بالعربية

هذه المصفوفة تفرق بين نجاح الاختبارات المحمولة وبين دعم محرك لعبة فعلي. Unity هو الهدف الرسمي الوحيد، لكن تشغيله داخل المحرر لم يُتحقق منه في هذا الأساس. Unreal وGodot تكاملات مجتمعية مصدرية فقط.

| Component / target | Intended target | Current evidence | Classification |
|---|---|---|---|
| Python SDK | Python 3.9+ | CI matrix jobs for 3.9, 3.10, 3.11 and 3.12 succeeded in run #239 | CI tested |
| Python package | Current package metadata / wheel and source archive | Build and release-archive install smoke checks succeeded in run #239 | CI tested |
| Native C++ core / C ABI | C++17 / C99 ABI | Native consumer and lifecycle test suite; see native test instructions | Native runtime tested |
| Portable Unity C# core | .NET Standard 2.1 | Portable core CI job succeeded in run #239 | Portable build/test only |
| Unity Editor / Play Mode | Unity 2021.3+ project sources | No current Unity Editor or Play Mode result recorded | Not runtime-verified |
| Unity native binary | Linux x86_64 artifact | Portable managed interop check is not proof of loading in a Unity player/editor | Target-engine verification pending |
| Unreal Engine 5 | Community plugin source | No current UnrealBuildTool/UHT or PIE evidence | Community source only |
| Godot 4 demo | Community demo project | Project owner reports successful Godot 4 demo execution; not independently reproduced; no verified GDExtension build/CI result | Owner-reported demo runtime; broader integration unverified |
| Godot 3D | Node3D / CharacterBody3D | Not implemented in the documented adapter path | Not implemented |

## Godot evidence note

The project owner reports a successful run of the Godot 4 demo and supplied screenshots of three agents reaching their targets; the owner also reports observing different routes. This is useful runtime evidence for that demo in the owner's environment, but it is not an independent reproduction, a verified GDExtension build, or proof of a reusable production-ready Godot plugin. The Godot 3D path remains unimplemented as documented below.

## Interpretation rules

- A successful CI job proves only the checks that job actually ran.
- Portable .NET compilation does not equal Unity Editor compilation or Play Mode execution.
- Native C ABI tests do not prove a game-engine integration.
- Source files and tutorials do not prove that an engine plugin builds or runs.
- Unreal and Godot material is community-maintained and is not officially supported.
- Do not describe SENTIENCE as production-ready based only on this matrix.
