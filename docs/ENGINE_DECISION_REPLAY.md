# Engine-Level Native Decision Replay

Status: implemented on this branch; CI evidence is required before calling the gate PASS.

The harness in `benchmarks/head_to_head/decision_replay.py` now runs the actual prefix/checkpoint/restore/continuation protocol for SENTIENCE and Thespis.

- SENTIENCE: `NPCBrain.to_dict()` → JSON round-trip → fresh `NPCBrain.from_dict()`; native `NPCCommand` records are captured after each suffix step with TII logical tick and sequence.
- Thespis 0.6.0: `Session.snapshot()` → JSON round-trip → fresh `Session.restore(game, snapshot)`; the native `Line` returned by `Session.decide()` supplies the recorded native action, actor and reason. The native decision id preserves decision order.
- Both traces are compared exactly with the strict comparator. No action, target, reason, or confidence normalization is performed.
- Thespis model voice must remain inactive. Network and subprocess guards wrap the tests.
- The CLI writes raw control/restored traces, checkpoint hashes and trace fingerprints to a JSON report.

Run:

```bash
python -m pytest tests/test_decision_replay.py -q
python -m benchmarks.head_to_head.decision_replay --output decision-replay-report.json
```

A PASS is emitted only when both engines produce exact matching native continuation traces. A successful comparator unit test alone is not sufficient.
