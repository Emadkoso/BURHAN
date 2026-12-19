# BURHAN Unreal Engine 5 Plugin (`BurhanUE5`)

Community-maintained source only; this project has no runtime verification and
is not officially supported. Unity is the only officially supported engine.

## ملخص بالعربية

هذه إضافة Unreal مجتمعية ومصدرية فقط، ولم يُتحقق من تشغيلها ولا تحظى بدعم رسمي. Unity هو المحرك المدعوم رسميًا الوحيد.

Zero-dependency C++17 cognitive AI plugin for Unreal Engine 5 (5.1+).

## Features
- **Direct C++17 Compilation**: `BurhanCoreBridge.cpp` compiles `burhan/core/native/src/burhan_core.cpp` directly into your UE5 module with zero external dependencies.
- **`UBurhanBrainComponent`**: Blueprint-callable `UActorComponent` exposing `StepBrain`, `ResetEpisode`, `bLiteMode`, and `bUseCachedFast`.
- **`UBurhanSubsystem`**: `UTickableWorldSubsystem` supporting synchronous batch stepping, microsecond time-slicing (`MaxFrameBudgetMicroseconds`), and background thread execution (`bRunAsync` via `Async(EAsyncExecution::ThreadPool)`).
- **`UBurhanUniversalNpcComponent`**: Additive C ABI adapter component for an existing actor. It publishes action/cancel requests but never moves, animates, or changes physics on the owning actor.

## Existing NPC adapter contract

Attach `UBurhanUniversalNpcComponent` to an existing `AActor` or
`ACharacter`. The game's perception/controller code builds an
`FBurhanNpcObservation` and calls `ObserveAndRequestAction`. Bind
`OnActionRequested` to the existing action validator and movement/behavior
system. Report `Accepted` only after validation; report the actual terminal
outcome through `ReportExecutionFeedback`. Bind `OnCancelRequested` to the
existing system's interruption mechanism. Save/restore cognitive state with
the component's persistence methods; the game still saves its physical and
controller state itself.

The existing `UBurhanBrainComponent` remains available for compatibility.
The universal component is additive.

## Setup
1. Copy `burhan/community/unreal/BurhanUE5/` into `<YourUE5Project>/Plugins/BurhanUE5/` (ensuring `burhan/core/native/` is accessible or copied into `Source/ThirdParty/burhan/`).
2. Regenerate Visual Studio / Xcode / Rider project files and compile.
3. Attach `BurhanBrainComponent` to any `AActor` or `ACharacter`, or register handles with `UBurhanSubsystem` for 1,000+ NPC crowds.

> **Verification Note**: UE5 Editor/UnrealBuildTool is not installed in this Linux CI container, so UE5 compilation has not yet been executed in-engine.
