# BURHAN Unity Quickstart, Performance & Troubleshooting

BURHAN was previously named SENTIENCE. The Unity package, C# namespaces, and repository paths still contain legacy `Sentience` identifiers.

**Demo evidence:** the project owner supplied a Unity 2021.3.45f1 screenshot showing a 15-NPC stress test reporting 15/15 goals, 15/15 keys, zero failures, and 0.28 ms total frame tick for 15 brains. This is one owner-reported demo run, not an independently reproduced benchmark or universal performance guarantee.

## 1. Python quickstart

The Python package quickstart is documented in [Python Quickstart](PYTHON_QUICKSTART.md). Do not use this Unity guide as the authoritative Python API reference.

## 2. Unity 2021.3 LTS quickstart

1. Open `examples/unity/SentienceDemo/` in Unity Hub.
2. Use Unity 2021.3.45f1 or a compatible Unity 2021.3 LTS editor.
3. Allow the local UPM dependency to resolve from `sentience/bridges/unity/SentienceCognitiveAI/`.
4. Open `Assets/Scenes/SentienceDemo.unity`.
5. Run the Edit Mode tests through **Window → General → Test Runner**.
6. Press **Play** and inspect the Console for initialization, native-library loading, and runtime errors.
7. For an existing NPC, follow [Unity Developer Onboarding](UNITY_DEVELOPER_ONBOARDING.md) and retain the host controller as the only movement/action executor.

## 3. Portable C# checks (not Unity tests)

To compile-check the portable C# core and native ABI bindings without Unity:

```sh
dotnet build sentience/bridges/unity/portable_build_check/Sentience.PortableBuildCheck.csproj
```

The portable harness can exercise the managed/native ABI and fallback checks. It does **not** compile the full Unity MonoBehaviour integration, open Unity Editor, execute Play Mode, or validate an exported player.

## 4. Performance interpretation

The screenshot's 0.28 ms value is the total frame tick reported by that particular 15-brain demo run. It is not a per-NPC guarantee, a benchmark across hardware, or a guarantee at another NPC count, scene complexity, tick cadence, or build configuration.

For a reproducible performance claim, publish:
- CPU, GPU, memory, OS, Unity version, and build configuration;
- NPC count, scene geometry, observation size, and tick cadence;
- warm-up duration, number of samples, and percentile methodology;
- main-thread and worker-thread costs, memory use, and worst-case spikes.

Historical Python throughput figures belong to their original benchmark context and should not be interpreted as Unity FPS.

## 5. Troubleshooting

- **Native library not found:** verify the exact OS/architecture plugin path and Unity import settings; test the Editor and exported player separately.
- **Package resolution fails:** confirm the local UPM path in `Packages/manifest.json` is correct relative to the demo project.
- **NPC does not move:** inspect the game-owned `ISentienceActionExecutor`; BURHAN proposes decisions but does not replace the NPC's controller.
- **Unexpected grid observations:** verify cell size, grid origin, world X/Z mapping, and obstacle/hazard layer masks.
- **No terminal outcome:** ensure the executor reports actual completion, rejection, interruption, or failure for the matching decision ID.
- **Fallback issue:** remove or rename the native library in a test build and verify the host NPC remains controlled by its original game systems.

## العربية

الصورة المقدمة توثق عرضاً تجريبياً على Unity 2021.3.45f1، لكنها لا تغني عن اختبار نسخة نظيفة، وEdit Mode، وPlay Mode، وبناء لعبة مستقلة. اختبارات .NET المحمولة لا تُعد بديلاً عن اختبارات Unity نفسها.
