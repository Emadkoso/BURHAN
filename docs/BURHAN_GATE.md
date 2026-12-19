# BURHAN Deterministic Verification & Audit Gate

## Contract

`BurhanGate.check(claim, evidence, *, signals=None, action=None)` is a synchronous, deterministic facade over the existing Al-Mizan evidence policy and optional QMS-METHQAL monitor. It returns exactly one of `ACCEPT`, `ABSTAIN`, `CONFLICT`, or `BLOCK_DRIFT`.

- `ACCEPT` means the configured Al-Mizan metadata policy accepted the supplied evidence. It is not proof of objective truth or source authenticity.
- `ABSTAIN` means evidence is missing, ineligible, unsupported, or an input/configuration check failed.
- `CONFLICT` means Al-Mizan identified explicitly conflicting verified stances or its conservative legacy margin policy returned conflict.
- `BLOCK_DRIFT` takes precedence when either QMS-METHQAL `S_rank` or `S_max` is greater than the configured threshold.
- Evidence stance is trusted host metadata (`support`, `contradict`, `unknown`). The gate does not infer semantic agreement from quote text.
- A supplied `action` is receipt metadata only. This package does not execute, authorize, or dispatch actions.
- `dominant_component` is diagnostic only: it identifies the largest configured component score, not a causal root cause. QMS scores are not probabilities.

## Quickstart

```python
from burhan import BurhanGate, EvidenceItem
item = EvidenceItem("e1", "registry", "approved", 0.95, True, claim="release approved", stance="support")
gate = BurhanGate()
verdict = gate.check("release approved", [item])
print(verdict.decision.value, verdict.audit_hash)
```

## Audit receipt scope

Each verdict includes an SHA-256 digest over canonical decision metadata, a digest of the supplied evidence records, and a link to the preceding verdict hash. The chain is deterministic for identical inputs and history. It is held in process memory only. It detects accidental or partial modification when the earlier chain head is trusted, but it is not tamper-proof: a party able to rewrite the complete in-memory history can recompute the chain. It is not authenticated, encrypted, externally anchored, or durable across process restarts. Raw evidence and raw signal payloads are not retained by the receipt.

`reset()` clears only QMS-METHQAL temporal state. It does not clear or restart the audit sequence.

## Validation

### Verified results (GitHub Actions run 1549, 2026-12-19)

At PR #197 head `6576088510321e2fbe4989e3bc1b2d6aac337698`:

- `tests/test_gate.py`: **12 passed** on Python 3.9 and **12 passed** on Python 3.12.
- `examples/gate_demo.py`: completed successfully on both Python versions; all four scenarios produced the expected verdicts and the audit chain verified.
- Measured median latency over 100 checks: **0.033615 ms/check** on Python 3.9 and **0.055690 ms/check** on Python 3.12.
- All required CI jobs passed; the optional live-model acceptance job was skipped and is not claimed as a live-model test.

These latency figures are measurements from that GitHub Actions run only; they are not performance guarantees.

Run locally:

```bash
python -m pytest -q tests/test_gate.py
python examples/gate_demo.py
```

The included script is designed for a short 30-second walkthrough; it runs directly without a timed pause. It prints a fresh measured median `ms/check` from its own run; that value is environment- and workload-specific.

## Limitations

- Verification is limited to caller-supplied evidence metadata and exact normalized claim binding; no source retrieval, authentication, entailment model, or independent fact-checking is performed.
- The caller owns the correctness of `verified`, `stance`, signal calibration, and the drift threshold.
- QMS-METHQAL consumes standardized deviations; it does not convert raw telemetry into calibrated risk.
- The gate and in-memory audit chain are synchronous and not thread-safe or durable.
- A threshold breach is a deterministic policy event, not a diagnosis or causal explanation.
