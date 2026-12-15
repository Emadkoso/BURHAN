# Head-to-head native adapter contract

Status: first native adapter implementation; benchmark outcomes remain unmeasured.

## Canonical scenario

All adapters accept the same JSON-compatible scenario:

- scenario_id, liar, listener
- proposition: subject, predicate, asserted, actual, and a 2D coord
- report_confidence in [0,1]
- optional seed, tick, thespis_trust, and host_action / host_target

The fixture represents a false report that a tile is a hazard, followed by direct evidence that the tile is empty. The same neutral proposition is translated into each system's native epistemic vocabulary; it does not imply that the three engines have identical belief mathematics.

## Output

Every adapter emits schema version 1.0 with:

- decision_trace: tick, action, target, confidence, source_trust
- state_snapshot_1: state before the report
- state_snapshot_2: state after the report and correction
- belief_state: native beliefs, evidence and source information without scale conversion, including an after_report stage before contradictory evidence
- metrics: exactly the nine result slots from HEAD_TO_HEAD_PROTOCOL.md
- native_metadata: version and native-only fields

The smoke adapters set measurement results to not_verified. They do not claim to have completed the Liar's Test or the nine comparative measurements.

## System-specific audit

### SENTIENCE

- Pinned API: sentience.brain.NPCBrain, WorldObservation, CellPerception, SignClaim.
- The false statement is represented as a sign claim; the correction is a direct observation of the same coordinate.
- Source trust remains the native SourceTrust.trust_score in [0,1].
- NPCCommand.confidence, nodes_expanded, and tick_time_ms are preserved as native metadata.

### Thespis

- Pinned API: thespis.api.Game, Session, and Claim; tested against package version 0.6.0.
- Belief.conf is the projected probability (subjective-logic belief mass); the full opinion triple b/d/u is preserved.
- Each Evidence record exposes source, conf, against, and event ID. Source evidence confidence is not the same as trust_in.
- trust_in remains an integer on the native [-5,+5] scale. Thespis maps this to testimony credence internally; the adapter never normalizes the integer. The canonical tile proposition is translated to a native actor/place/time claim because Thespis Claim.a and Claim.b are actor identities, not arbitrary entity strings.
- Decision.reason is a string; native Decision does not expose a numeric confidence field, so canonical confidence is null.

### Ghost

- Pinned API: ghost.GhostAPI / ghost.EpistemicRuntime, package version 1.12.0 from the active GhoCentric-CMI repository. The previous ghost-prototype repository is legacy.
- The adapter records objective fact, observation/report, evidence and actor-owned belief revisions.
- Provenance records identify sources and evidence history, but the audited API does not expose a universal numeric per-source trust/confidence scalar. The canonical source map therefore uses null values and explicitly labels this limitation.
- Ghost does not choose NPC actions. decision_trace.action remains null unless a host action is supplied in the canonical scenario. decision_replay is out_of_scope, not not_verified.
- No Ghost host decision is synthesized by this adapter.

## Offline guarantees and limits

test_adapter_loads imports each pinned engine under the Python network and subprocess guards, checks forbidden model/provider modules, and requires an explicit zero model-call counter. The round-trip test runs each real engine twice from fresh deterministic state and compares canonical snapshots, beliefs and decision traces.

PyPI 1.12.0 currently has no publisher provenance attestation. CI verifies the published wheel SHA-256 before installation; this verifies the exact artifact bytes, not publisher identity. This is a load/round-trip gate only. It is not a Liar's Test result. SENTIENCE replay snapshots remove only documented wall-clock audit keys (created_at, updated_at, ingested_at, recorded_at, superseded_at); logical observation ticks and all behavioral numeric state remain untouched. The test environment must install the pinned optional competitor packages before running; Thespis 0.6.0 requires Python 3.12+, so the dedicated adapter CI lane runs on Python 3.12. The existing Python 3.9–3.12 SDK matrix remains unchanged.


### Ghost SR-2 source audit and test boundary

- Audited the upstream `GhoCentric/GhoCentric-CMI` tag `v1.12.0`, matching the pinned `ghocentric-ghost-engine==1.12.0` dependency; no Ghost source or package files are modified.
- Public restoration contract: `GhostAPI.snapshot()` returns a JSON-safe complete API snapshot; `GhostAPI.from_snapshot(snapshot, episode_store=None)` creates a fresh API instance and validates/restores its engine, world, and epistemic runtime.
- The adapter's tested path does not create durable continuity episodes, so its checkpoint has no external episode-archive dependency. Snapshots that do contain a continuity archive require the matching episode store and are deliberately outside this fixture.
- `GhostAPI.tick()` advances engine/world time and calls `EpistemicRuntime.tick()`. The epistemic snapshot persists both logical `tick` and `sequence`; epistemic tick records elapsed time but deliberately applies no generic confidence decay.
- The public GhostAPI path exposes no seed parameter. This fixture uses deterministic fact/report/evidence/belief operations and does not invent a seed or normalize state.
- The SR-2 test applies the same report prefix to independent control/checkpoint instances, JSON-round-trips the snapshot, restores a fresh API with `from_snapshot`, then applies the same direct-observation/evidence/belief-revision suffix. It compares the complete intermediate and final public snapshots and returned records exactly.
- Ghost SR-2 remains `not_verified` until the pinned-SDK adapter job and OS-level offline audit pass. This is state replay only; Ghost still does not own an NPC decision policy.
