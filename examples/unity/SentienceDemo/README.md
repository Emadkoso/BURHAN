# SENTIENCE Unity Demo Project (v1.1)

The repository includes a Unity 2021.3 LTS demo project, package source, and runtime bridge. The project owner reports Editor/Play Mode issues resolved; independent logs and built-player/platform qualification are not attached to this README.

## ملخص بالعربية

هذا مشروع تكامل SENTIENCE مع Unity 2021.3 LTS والإصدارات الأحدث.

## Setup Instructions (Unity 2021.3 LTS or Newer)
1. Open **Unity Hub** → **Add** → select `examples/unity/SentienceDemo/`.
2. Unity resolves `com.entity8.sentience-cognitive-ai` automatically from `Packages/manifest.json`.
3. Open `Assets/Scenes/SentienceDemo.unity`.
4. Attach `SentienceDemoController` and `SentienceDebugHUD` to `SentienceDemoRoot` (if not already bound by GUID in your local Unity version).
5. Press **Play** to observe 3 autonomous NPCs (`Guard_Alpha`, `Scout_Beta`, `Runner_Gamma`) navigating the dynamic 15×15 world, handling the lying sign, collecting key/cache, and replanning when the gate closes at step 12.
6. Run **Window → General → Test Runner → EditMode → Run All** to execute `SentienceDemoTests.cs`.

## Attach SENTIENCE to an existing NPC

The demo above uses the original `SentienceAgent` and its own demonstration
movement code; it is not evidence that an existing game's movement system has
been preserved. For an existing NPC, add `SentienceExistingNpcBridge` to its
GameObject, assign components implementing `ISentienceObservationSource` and
`ISentienceActionExecutor`, and keep the existing controller/`NavMeshAgent`
responsible for validation and movement. The bridge only publishes action
requests and forwards actual feedback; it never changes the transform.

The repository tree carries the Linux x86_64 native adapter binary. The
`Native core cross-platform builds` workflow builds `libsentience_core` for
Linux x86_64, Windows x86_64 and macOS (universal arm64 + x86_64) from source
and publishes an installable package with all three as the
`sentience-unity-package` artifact. Other platforms (Android, iOS, consoles)
still need their own build of `libsentience_core`; an absent
library or old library without adapter symbols is reported and leaves the
existing NPC under its original systems. The Unity bridge preserves the existing NPC movement controller and forwards validated action requests and execution feedback.

Source examples for an existing NavMesh NPC are provided in:

- `Assets/Scripts/SentienceExistingNpcObservationSource.cs`
- `Assets/Scripts/SentienceExistingNpcNavMeshExecutor.cs`

The bridge source also exposes `PendingDecisionCount`, `PendingDecisions`, and
`DetachCognitiveLayer()` for visibility and shutdown interruption. These components provide the existing-NPC observation and NavMesh action-execution integration.
