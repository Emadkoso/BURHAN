# Unity Quickstart, Performance & Troubleshooting Guide

Unity package and runtime bridge source are present. The project owner reports Unity Editor/Play Mode issues resolved; independent Editor/Play Mode artifacts and built-player qualification are not attached to this guide.

## 1. Python Quickstart (30 Seconds)
```python
from sentience import NPCBrain
from sentience.types import CellPerception, TileType, WorldObservation

brain = NPCBrain(seed=0, max_energy=100.0)
obs = WorldObservation(
    step=0,
    position=(1, 1),
    energy=100.0,
    max_energy=100.0,
    visible_cells=[CellPerception(x=1, y=1, tile_type=TileType.EMPTY.value)],
    active_goal=(8, 8),
)
cmd = brain.step(obs)
print(cmd.action, cmd.target, cmd.subgoal)
```

## 2. Unity 2021.3 LTS+ Quickstart
1. Open `examples/unity/SentienceDemo/` in Unity Hub (references `sentience/bridges/unity/SentienceCognitiveAI/` via UPM).
2. Open `Assets/Scenes/SentienceDemo.unity` and press **Play**.
3. For custom scenes, add `SentienceAgent` to any GameObject and assign a `SentienceConfig` ScriptableObject.
4. The Unity integration source is present; owner-reported Editor/Play Mode completion is not a substitute for release-specific validation.
5. To compile-check the portable C# core and native ABI bindings without Unity, run `dotnet build sentience/bridges/unity/portable_build_check/Sentience.PortableBuildCheck.csproj`.
6. To run C# regression checks for low-energy cache diversion and hazard-triggered replanning, run `dotnet run --project sentience/bridges/unity/portable_build_check/Sentience.PortableBuildCheck.csproj --framework net11.0`.

## 3. Performance Optimization Guidance
- Keep `BudgetConfig.max_tick_history`, `max_error_history`, and `max_prediction_outcomes` bounded (defaults: `1000 / 500 / 2000`) for long-running servers.
- Set `thread_safe=False` (default) when each NPC is ticked on a single thread; enable `thread_safe=True` only when sharing an `NPCBrain` across threads.
- In pure Python, 100 NPCs run at ~`14–78 FPS` depending on grid/tracing overhead, and 200 NPCs at ~`38.09 FPS` (without `tracemalloc`). For 200+ real-time action NPCs at 60 FPS, use the C# Unity port or frame-slice updates.

## 4. Troubleshooting
- **`ModuleNotFoundError: No module named 'sentience'`**: Run `pip install -e .` or invoke scripts with `python3 -m <module>` from the repo root.
- **NPC keeps exploring instead of trusting a sign**: New sources start at `DEFAULT_TRUST = 0.35` (< `0.45` threshold) until at least one claim is verified (`support_source()`).
- **JSON Bridge errors**: `examples/python/headless/runner.py` returns `{"status": "error", "error_type": "...", "error": "..."}` on malformed lines without terminating the process.

## العربية

تشرح هذه الصفحة إعداد مشروع Unity التجريبي وإرشادات الأداء واستكشاف الأخطاء. وجود الجسر في المصدر وإبلاغ المالك عن حل مشكلات Editor/Play Mode لا يعني اعتماد كل منصة أو إصدار أو بناء نهائي.
