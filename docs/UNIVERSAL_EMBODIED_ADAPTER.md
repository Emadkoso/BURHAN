# Universal Embodied Adapter v1

## Purpose

The Python adapter provides a transport-neutral Observe -> Decide -> Feedback
contract for simulated or embodied agents. It is intended as a common boundary
for ground-robot, drone-mission, game and other host integrations.

It is an interface primitive, not a robotics stack, planner, driver, flight
controller or safety certification.

## Ownership boundary

- SENTIENCE receives a bounded JSON-compatible observation.
- SENTIENCE emits a bounded descriptive intent with a decision ID tied to the
  observation sequence.
- The host validates the intent against its own state, permissions and safety
  policy, then independently decides whether and how to execute it.
- The host reports the actual outcome through feedback and supplies subsequent
  observations as the authoritative world state.

The adapter does not move actuators, send ROS messages, arm vehicles, control
motors, or connect to hardware. It has no network or simulator dependency.
Safety-critical low-level control remains with the dedicated controller.

## Contract

1. observe(sequence, state) requires a non-negative, strictly increasing
   sequence and a finite JSON-compatible state payload.
2. decide(intent) requires a prior observation and permits one decision per
   observation. The returned intent is descriptive data, not an instruction
   to execute without host validation.
3. feedback(id, status) accepts accepted as a nonterminal acknowledgement;
   rejected, completed, interrupted and failed are terminal.
4. A newer observation immediately invalidates the previous decision. Unknown/stale
   decision IDs, duplicate acknowledgements and feedback after a terminal result
   are rejected.
5. Observation and intent payloads are exposed through recursively read-only
   mappings/tuples so callers cannot mutate recorded state after submission.
6. Payloads and feedback detail are bounded by max_payload_bytes (default 64 KiB).
   Only the latest decision and its feedback are retained; prior feedback is
   discarded when a new observation arrives, keeping lifecycle state bounded.

Calls on one adapter instance are serialized. This v1 Python contract is
in-memory only: persistence, transport bindings, sensor schemas, multi-agent
routing, cancellation negotiation and real-time guarantees are out of scope.

## Ground-robot simulation milestone

The next integration should be a deterministic, offline simulator harness
that feeds synthetic observations into this contract and checks:
- monotonic observation sequencing;
- decision-to-observation attribution;
- host-side rejection of invalid intents;
- feedback lifecycle and stale-ID rejection;
- deterministic replay of the same input trace.

No physical robot or drone is required for this milestone. PX4 integration
remains a separate SITL-only workstream and must not bypass PX4 safety controls.

## Example

    from sentience.embodied import UniversalEmbodiedAdapter

    adapter = UniversalEmbodiedAdapter("ground_robot_sim")
    adapter.observe(1, {"pose": [0.0, 0.0], "obstacles": []})
    decision = adapter.decide({"goal": "inspect_waypoint", "waypoint_id": "wp-1"})
    # Host validates and handles the intent; this module does not execute it.
    adapter.feedback(decision.decision_id, "rejected", "host policy declined")
