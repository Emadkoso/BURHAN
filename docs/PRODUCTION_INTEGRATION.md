# BURHAN Production Integration Guide

BURHAN was previously named SENTIENCE. Legacy package, namespace, and source-path identifiers may remain for compatibility.

## ملخص بالعربية

يوضح الدليل حدود دمج BURHAN مع NPC موجود مع إبقاء التحقق من الأفعال وتنفيذها داخل اللعبة. وجود كود التكامل وعرض تشغيل لا يعني اعتماداً إنتاجياً لكل إصدار أو منصة.

## Current status

| Integration | Current evidence | Classification |
|---|---|---|
| Native C ABI | External C consumer and lifecycle tests | Native runtime tests; target-specific packaging and host integration remain separate |
| Unity | Package, runtime bridge, existing-NPC sample, portable C# tests; owner-provided Unity 2021.3.45f1 15-NPC demo screenshot | Demonstrated implementation; clean Editor/Play Mode and exported-player qualification still required |
| Godot | GDExtension/GDScript bridge and owner-provided Godot 4 three-NPC demo screenshot | Demonstrated 2D-oriented integration path; exact version/platform/export qualification required |
| Unreal | Community source/tutorial | Source-only; no engine build/runtime qualification established |

## Host integration contract

```text
Game-owned observation
    -> BURHAN adapter
    -> proposed decision
    -> host validation / permission checks
    -> existing game controller / executor
    -> truthful terminal feedback
```

The host application remains the authority for movement, physics, collision, animation, permissions, external side effects, and action execution. A proposed decision is not an instruction to bypass host policy.

## Required integration behavior

- Map game state into explicit, bounded observations.
- Validate every proposed action against current game state and permissions.
- Preserve one authoritative movement/action executor.
- Return accepted status only after the host accepts the action.
- Return terminal status only after the host observes the actual outcome.
- Treat cancellation as a request until the host confirms the terminal state.
- Handle stale, duplicate, malformed, and late feedback safely.
- Keep engine API calls on the engine's owning thread unless thread safety is explicitly established.
- Define behavior when native components are missing or incompatible; the host NPC must remain under its original controller.

## Production qualification

Production readiness is scoped to an exact engine version, OS, architecture, and export target. For Unity, require clean package installation, Edit Mode and Play Mode logs, native plugin load/fallback, existing-NPC integration, and exported-player execution. For Godot, require clean import, headless and graphical execution, GDExtension loading, exported-project execution, and the same host-executor lifecycle checks.

For each qualified target retain:
- source commit and release artifact identity;
- engine/editor version and export template version;
- OS, architecture, compiler/toolchain, and native dependency versions;
- complete test logs and exit codes;
- binary hashes and dependency/SBOM inventory;
- reproducible performance/memory measurements.

## Evidence labels

- **Source implemented:** integration source and interfaces exist.
- **Demo demonstrated:** a specific owner-run demo was shown.
- **CI tested:** named automated jobs passed for a specific commit.
- **Engine qualified:** the declared editor and exported-player matrix passed with retained evidence.
- **Production ready:** all technical, distribution, support, and rights gates are closed for the explicitly declared scope.

Do not collapse these labels. See [Project Status](PROJECT_STATUS.md), [Compatibility Matrix](COMPATIBILITY_MATRIX.md), and [Known Limitations](KNOWN_LIMITATIONS.md).
