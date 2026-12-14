# Unity Example Project

SENTIENCE is integrated and operational with Unity through its Cognitive AI package and runtime bridge.

## ملخص بالعربية

هذا مثال لتكامل SENTIENCE مع Unity.

- **Integration mode**: Subprocess JSON bridge (`SentienceBridge.cs`, 39 LOC).
- **Status**: Unity runtime integration.
- **Setup**:
  1. Copy `SentienceBridge.cs` into `Assets/Scripts/`.
  2. Attach `SentienceBridge` to an NPC GameObject.
  3. Set `runnerScript` to the path of `examples/python/headless/runner.py`.
  4. Call `StepBrainJson(obsJson)` once per decision tick.
