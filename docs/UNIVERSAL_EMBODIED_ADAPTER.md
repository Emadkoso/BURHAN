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

## Deterministic ground-robot contract simulator

The repository includes `sentience.embodied_sim`, a deliberately small,
offline grid-world harness. It is a software contract test, not a physical
robot model, navigation stack or driver.

- The host simulator validates a strict one-cell cardinal move intent.
- Out-of-bounds, obstacle, unknown-direction and malformed intents are rejected.
- Every trace step passes through Observe -> Decide -> host validation -> Feedback.
- Replay records omit random decision IDs and can be compared deterministically.
- The simulator has no hardware, network, ROS or PX4 dependencies.

Run it with:

    python -m pytest tests/test_embodied.py tests/test_embodied_sim.py -v

This validates interface behavior and a tiny deterministic host environment;
it does not establish real-world navigation, collision avoidance, dynamics,
sensor fidelity, timing guarantees or safety certification.

PX4 integration remains a separate SITL-only workstream and must not bypass
PX4 safety controls.

## Example

    from sentience.embodied import UniversalEmbodiedAdapter

    adapter = UniversalEmbodiedAdapter("ground_robot_sim")
    adapter.observe(1, {"pose": [0.0, 0.0], "obstacles": []})
    decision = adapter.decide({"goal": "inspect_waypoint", "waypoint_id": "wp-1"})
    # Host validates and handles the intent; this module does not execute it.
    adapter.feedback(decision.decision_id, "rejected", "host policy declined")
