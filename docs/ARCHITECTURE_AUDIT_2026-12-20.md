# BURHAN Architecture Audit — 2026-12-20

## Scope and method

This is a source-level architecture review of the active research branch after PR #233. It inspected the Python language/semantic pipeline, symbolic reasoner, TII persistence, canonical fact lifecycle, Universal Agent orchestration, evidence governance, and the repository's documented NPC/Agent/Embodied boundaries. It is not a full runtime qualification of Unity, Godot, Unreal, native C++, or external model providers.

Audit base: `research/v4-free-model-pilot-dimension-filter` at `e077803144a6fd28ca323775c48dc641b11fd5bf` before this audit branch. At review time this branch was 109 commits ahead of `main` and zero commits behind it. PR #233 was merged into this research branch, not into `main`.

## Executive finding

BURHAN should not be rewritten from scratch. Its current architecture already has useful safety boundaries, bounded components, explicit evidence provenance, and documented distinctions between simulation, model middleware, and host-owned execution. The central weakness is that shared cognitive concepts are implemented in adjacent stores and runtimes rather than one common lifecycle.

The target is a shared evidence, identity, memory, policy, decision, and feedback kernel with specialized NPC planners, LLM providers, and embodied controllers. The repository's `docs/UNIVERSAL_COGNITIVE_ENGINE.md` correctly describes this as a target architecture, not a completed implementation.

## Findings

### P1 — Canonical facts were coupled to episode working memory

`FactLifecycleManager` kept the current fact projection in `TIIEngine.working_memory`, while separately creating knowledge nodes. `TIIEngine.reset_episode()` clears working memory. That could leave historical nodes behind while losing the canonical current-value index. The previous 100-version projection cap also made the current API an incomplete history view.

**Addressed in this change:** TII snapshot schema v4 adds a dedicated bounded `fact_ledger`, separate from episode working memory. Assertions and corrections are recorded as append-only events with `valid_from`, `valid_until`, `recorded_at`, and a monotonic TII `recorded_sequence`; current facts are projections over those events. The ledger survives `reset_episode()`, schema v3 snapshots remain readable, legacy projections migrate, and evictions are counted in `fact_ledger_dropped`.

### P1 — Semantic reasoning did not yet have cross-turn knowledge

`UniversalAgentBrain` invokes the semantic reasoner with the current turn's semantic frame only. The frame and its derived reasoning are returned to the caller and model but are not accumulated as a durable semantic timeline.

**Not yet addressed:** the new ledger stores registered canonical entity/slot facts, not every semantic frame. Cross-turn inference needs a stable entity identity and explicit coreference contract first. Frame-local IDs and similar display labels must not be merged as proof of identity.

### P1 — Entity identity is not yet shared across semantic frames

`SemanticEntity.entity_id` is frame-local. `SemanticContextResolver` deliberately resolves only explicit context references. Automatically joining entities by surface label would create false identity merges.

**Required next:** introduce host-supplied canonical entity IDs or a separately reviewed entity-resolution service with provenance, ambiguity, and merge/split history. Only then may semantic facts from separate turns participate in one temporal reasoning graph.

### P1 — The project is not yet one shared cognitive kernel

NPC Brain, Universal Agent Brain, and Universal Embodied Adapter remain separate execution paths. Native C++, Unity, Godot, and Unreal integrations have different qualification levels. The current docs correctly warn against claiming parity.

**Required next:** extract versioned shared contracts and services additively, then prove parity with cross-runtime contract tests. Keep domain planners, language-model adapters, and actuator controllers specialized.

### P2 — Reasoner validation and proof aggregation had audit gaps

An already-constructed `InferenceRule` object could bypass mapping-based validation. When different rules derived the same conclusion in one pass, the additions map could overwrite one proof path with another. The max-facts check also occurred after insertion and could exceed the configured limit by one fact.

**Addressed in this change:** direct rule objects are normalized through the same validation path; duplicate conclusions merge distinct proof paths, source IDs, and evidence, with a bounded maximum of 32 retained derivation records per fact; and the max-facts budget is checked before insertion.

### P2 — Confidence and source trust must remain calibrated externally

Semantic parser confidence and reasoner path confidence are metadata, not calibrated probabilities. AL-MIZAN evaluates supplied provenance under policy; it does not authenticate sources or prove objective truth. User reports, parser output, model output, and verified host feedback must remain distinct.

**Required next:** define calibration datasets and source-verification contracts per domain. Never promote model output or similarity scores into verified facts by default.

### P2 — Persistence and tool execution have host-specific limits

TII snapshots use atomic file replacement and Agent Brain uses cooperating local file locks. Those locks are not distributed transactions. External tool side effects cannot be guaranteed exactly once; a crash after a side effect but before recording completion requires host reconciliation.

**Required next:** expose an explicit indeterminate execution state and a host reconciliation protocol for tools with external side effects. Do not auto-replay an uncertain action.

### P2 — Runtime copies and public naming need drift control

The repository contains a small `runtime_vendor/burhan` subset alongside the primary `burhan` package, plus historical SENTIENCE names and aliases. Their presence is not by itself a defect, but without a declared generation/synchronization process it creates a risk of behavioral drift.

**Required next:** identify each vendored copy's purpose, document its source revision, and add a parity or regeneration check where it is intended to mirror core modules. Preserve public aliases until a compatibility plan permits deprecation.

## Changes made by this audit branch

- Added `TIIEngine.fact_ledger`, an append-only and bounded event collection that is persisted in snapshot schema v4 and survives episode reset.
- Added idempotent and validated fact-event append semantics, valid-time and recorded-time queries, explicit correction links, and bounded-retention accounting.
- Rebased `FactLifecycleManager` current-value lookup on the durable ledger while retaining its legacy projection and UserFact node compatibility.
- Added migration from legacy `fact_lifecycle_v1` working-memory records and backward reading of TII schema v3 snapshots.
- Hardened direct `InferenceRule` object validation and preserved multiple proof paths for identical conclusions.
- Added focused regression tests and API/architecture documentation.
- Extended the Agent test target with ledger/TII/NPC regressions and enabled the full BURHAN CI workflow for the research base branch; the PR now receives the repository's full CI matrix.

## Explicitly not claimed

- This does not make BURHAN a universal language-understanding model.
- This does not yet persist every semantic frame or provide cross-turn semantic reasoning.
- This does not unify NPC Brain, Agent Brain, native core, and embodied adapters into one runtime.
- This does not calibrate confidence or authenticate sources.
- This does not provide an unbounded archive or distributed database.
- No live-provider, engine-editor, exported-player, hardware, or cross-runtime qualification was performed by this source-level audit.

## Recommended sequence after this branch

1. Validate this durable fact ledger and its schema migration in Codespaces.
2. Add canonical entity identity and explicit merge/split provenance.
3. Persist validated semantic frames as evidence events, separate from model-generated prose.
4. Connect temporal reasoning to those frames only when identity and temporal scope are explicit; preserve abstention on ambiguity.
5. Extract common lifecycle, evidence, memory, policy, decision, and feedback contracts for NPC/Agent/Embodied adapters.
6. Add cross-runtime replay and failure-injection tests before migrating any existing runtime.
