# BURHAN v1.5 API Reference

## ملخص بالعربية

يوثق هذا المرجع واجهات Python والأنواع الأساسية والجسر الأصلي. تعتمد القرارات على مدخلات اللعبة؛ وتظل الحركة والتحقق من الأفعال مسؤولية اللعبة.

Zero-dependency cognitive SDK (`burhan`). Works locally with Python 3.9+ standard library only.

## Beginner API: `Brain(personality="neutral")`

The beginner-friendly deterministic API accepts text events:

- `observe(event: str)` stores the latest event.
- `think() -> dict` returns `action`, `confidence`, `reasoning`, and `evidence`.
- `act(decision)` marks that decision as handed to the application. It does
  not execute movement or game actions.
- `audit_trail() -> list` returns detached, ordered decision records.

`from burhan import Brain, observe, think, act` also exposes functional
wrappers. The quickstart's rule policy is deliberately small and offline; it
does not interpret arbitrary natural language.

## Core Classes

### `NPCBrain(*, ticks_per_game_day, seed=42, max_energy=100.0, budget=None, decision_log_path=None, prediction_log_path=None, persist_trust=True, thread_safe=False)`
- **`step(obs: WorldObservation) -> NPCCommand`**: Executes one cognitive tick (`OBSERVE -> DETECT ERROR -> BELIEVE -> UNDERSTAND -> PLAN -> META -> EXECUTE -> LEARN`). Sanitizes `NaN`/`inf` numeric inputs.
- **`reset_episode(max_energy=100.0, preserve_sources=None) -> None`**: Resets episode-local state (`beliefs.cells`, `demoted_goals`, `anti_stuck`, `meta`, `homeostasis`) while preserving long-term learned costs, `self_model`, and `evidence.sources` (when `persist_trust=True`).
- **`get_debug_snapshot() -> Dict[str, Any]`**: Returns live telemetry (`belief_count`, `uncertainty`, `confidence`, `stress`, `trusted_sources`, `untrusted_sources`, `memory_footprint_kb`, `total_ticks`).
- **`to_dict() -> Dict[str, Any]` / `NPCBrain.from_dict(data) -> NPCBrain`**: Full JSON-serializable save/load of cognitive state.
- **`memory_footprint_kb() -> float`**: Estimated memory of all retained structures.
- **`remember_fact(entity, slot, value, *, turn_id, source="user_input", confidence=0.9, evidence_level="user_reported")`**: Stores an explicit typed fact in the shared canonical fact lifecycle. A conflicting assertion is returned as `conflict_unconfirmed`; it does not replace the active value.
- **`correct_fact(entity, slot, value, *, turn_id, ...)`**: Explicitly supersedes an existing fact and retains its prior version in history. Raises `ValueError` if the slot has no active fact.
- **`get_fact(entity, slot)`**: Returns the active value for an exact entity/slot pair.
- **`query_fact(query)`**: Resolves a registered typed-slot question; unknown or unstored slots return `None` rather than borrowing a related field.
- **`observe_fact_text(text, *, turn_id)`**: Uses only conservative extractors registered in `FACT_SCHEMA`; arbitrary model output is not implicitly promoted to a fact.

NPC canonical facts are stored in TII working state and included in Python `NPCBrain.to_dict()/from_dict()` checkpoints. They survive `reset_episode()` in the Python runtime. This does not establish persistence for the separate Unity C# `SemanticMemoryStore`, whose serialization contract remains unimplemented.

### `BudgetConfig`
- `max_nodes_expanded_per_tick: int = 200`
- `max_belief_updates_per_tick: int = 50`
- `max_belief_size: int = 10000`
- `re_plan_interval: int = 5`
- `unbounded: bool = False`
- `max_tick_history: int = 1000`
- `max_error_history: int = 500`
- `max_prediction_outcomes: int = 2000`
- `max_pending_claims: int = 500`
- `claim_max_age_steps: int = 200`
- `local_uncertainty_radius: int = 5`

### `StaggeredScheduler(stagger_groups=1)`
- **`register(npc_id: str, brain: NPCBrain)` / `unregister(npc_id: str)`**: Manages independent NPC instances.
- **`step_all(observations: Dict[str, WorldObservation], tick: int)`**: Runs full `brain.step()` on scheduled buckets or whenever a critical event, route-relevant observation change, goal change, or low-energy cache decision occurs; reuses valid cached A* paths otherwise.

### Native C++17 Bridge
- Build the shared library with `make -C burhan/core/native`.
- **`NativeNPCBrain(seed=0, max_energy=100.0, budget=None, lite_mode=False)`**: Uses the C++ core through the C ABI and Python `ctypes`.
- **`step(obs, use_cached_fast=False)`**: Requests a cached continuation when enabled. The native core falls back to a full step if the goal, energy-critical state, action event, or visible route-relevant map changes invalidate that continuation.
- **`NativeBatchRunner(count, seed_base=0, lite_mode=False, cells_per_npc=49)`**: Steps a fixed crowd with batch or frame-sliced calls.

### Data Contracts (`burhan.types`)
- **`WorldObservation(step, position, energy, max_energy, visible_cells, last_action_event="none", last_damage=0.0, active_goal=None, has_key=False, goal_reached=False)`**
- **`CellPerception(x, y, tile_type="empty", overlay=None, sign_claim=None, sign_source=None, hazard_damage=None, relay_active=None, gate_open=None)`**
- **`NPCCommand(action, target, intent_reason, confidence, stress, is_escaping_stuck, algorithm_used, nodes_expanded, tick_time_ms, subgoal, info_loss)`**


### Logical-time configuration

`NPCBrain` and `TIIEngine` require `ticks_per_game_day` as a positive integer keyword argument. TII snapshots are Schema v3 and persist `current_tick`, `current_sequence`, and the configured tick scale. `NPCBrain.step()` and `step_cached_fast()` each advance the clock once. v1/v2 snapshots are rejected and must be recreated; there is no automatic wall-clock-to-game-time migration.


## Agent Brain host-managed active goals

`UniversalAgentBrain` wraps a host-supplied model. A host application may persist a long-horizon objective separately from the transient goal used for each response:

```python
from burhan import UniversalAgentBrain

brain = UniversalAgentBrain(model_callable, persistence_path="agent-memory.json")
brain.set_active_goal(
    "Complete the research plan",
    context={"milestone": "benchmark validation", "constraint": "no live calls"},
)
result = brain.run("Handle this turn while preserving the active objective.")
assert result["active_goal"]["goal"] == "Complete the research plan"
```

- `set_active_goal(goal, context=None, principal_id=None)` stores a host-declared goal in persistent TII working memory. Context must be JSON-serializable and no larger than 8,000 serialized characters.
- `clear_active_goal(principal_id=None)` clears only the active-goal record; conversation memory is retained.
- The active goal is included in each model request as `active_goal_untrusted_data` and returned in the run result as `active_goal`. The model must treat it as context, not as an instruction that overrides system or application policy.
- If `authorization_fn` is configured, both mutations require a principal accepted by that host policy. The host remains responsible for authenticating the principal and deciding who may set or clear goals.
- The API persists state when `persistence_path` is configured. Without a persistence path, the goal lasts only for the current in-memory instance.
- A stored goal is not proof that the agent will complete it. Applications should inspect the returned state and evaluate goal completion and constraint adherence independently.
