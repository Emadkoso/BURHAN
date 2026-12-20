# Temporal Knowledge Ledger

## Purpose

BURHAN's canonical typed facts need to survive episode resets and distinguish two different times:

- **Valid time**: when the fact applies in the represented world.
- **Recorded time**: when BURHAN learned or recorded the fact.

`TemporalKnowledgeLedger` stores append-only assertion and correction events in `TIIEngine.fact_ledger`. This state is serialized in TII snapshot schema v4 and is independent of episode `working_memory`.

## API

```python
import time
from burhan import TIIEngine, TemporalKnowledgeLedger
from burhan.fact_lifecycle import FactLifecycleManager

memory = TIIEngine(ticks_per_game_day=86400)
facts = FactLifecycleManager(memory)
effective_at = time.time() - 100.0

facts.observe_fact(
    "project", "status", "draft", "turn:1",
    valid_from=effective_at,
)
facts.observe_fact(
    "project", "status", "approved", "turn:2",
    change_type="correction",
    valid_from=effective_at + 10.0,
)

ledger = TemporalKnowledgeLedger(memory)
result = ledger.query(
    "project", "status",
    as_of=effective_at + 15.0,
    known_at=time.time(),
)
```

`as_of` selects the represented-world time. `known_at` limits the query to events BURHAN had recorded by that time. `known_sequence` adds a monotonic TII sequence cutoff, so two events recorded at effectively the same wall-clock time can still be ordered deterministically. Omitting the cutoffs uses the current time.

## Event rules

- An initial assertion creates an assertion event.
- A different value does not silently overwrite an active fact. It returns `conflict_unconfirmed`.
- An explicit correction creates a new correction event linked to the superseded event.
- A correction's `valid_from` is its effective time; the previous value remains queryable before that time.
- New fact events cannot be recorded with a future `valid_from` yet. Future scheduling requires a separate cancellation/rescheduling lifecycle and is intentionally rejected rather than creating overlapping versions.
- Repeating an identical event ID is idempotent while that event remains retained. Reusing a retained ID for different event content is rejected; after eviction, idempotency history is no longer available.
- Each event receives a monotonic TII `recorded_sequence` for deterministic ordering and precise knowledge-time cutoffs.
- Only configured source classes can be promoted to canonical facts. Model output is not an allowed source.

## Persistence and bounds

- The ledger is part of TII snapshot schema v4.
- Schema v3 snapshots remain readable; they restore with an empty ledger. Existing legacy `fact_lifecycle_v1` projections are migrated when the fact manager is initialized.
- `reset_episode()` clears transient episode state but does not clear the fact ledger.
- The ledger is bounded by `TIIEngine.memory_limit`. Oldest events are evicted first and the cumulative `fact_ledger_dropped` counter records those evictions. Queries conservatively expose `history_may_be_truncated` after any eviction rather than pretending the retained history is complete.
- This is durable bounded local state, not a distributed database or an infinite archive. The host remains responsible for backups, encryption, and retention policy.

## Important boundary

The ledger currently covers schema-extracted canonical facts. Semantic frames from the optional language parser are still per-turn data, and the symbolic reasoner currently reasons over the supplied frame set. Cross-turn semantic inference must wait for an explicit global entity-resolution contract: frame-local entity IDs and matching display labels are not proof that two mentions refer to the same real-world entity.
