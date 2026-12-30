# Azwaj Pairing Protocol (APP) v0.1.0

APP is a standalone, standard-library-only prototype for deciding whether two
components are valid complements under an explicit interface and declared
failure-mode coverage contract.

## Usage

```python
from burhan_app import ComponentSpec, evaluate_pairing

generator = ComponentSpec(
    component_id="generator",
    interface_signature="request->response",
    failure_modes={"hallucination", "unsafe_output"},
    role="generator",
)
verifier = ComponentSpec(
    component_id="verifier",
    interface_signature="request->response",
    covered_failure_modes={"hallucination", "unsafe_output"},
    role="verifier",
)

decision = evaluate_pairing(
    generator,
    [verifier],
    lambda entity, candidate: {
        "stability_gain": 0.8,
        "novelty_produced": 0.6,
        "imbalance_cost": 0.1,
    },
    min_generativity=0.5,
    max_imbalance=0.4,
)
print(decision.state)
```

## Invariants

- A component cannot pair with itself.
- A complement must have the same non-empty interface signature.
- A complement must explicitly cover at least one failure mode declared by
  the entity being complemented.
- No valid candidate produces `UNPAIRED_HOLD`; APP never invents a fallback.
- Pairing states are exactly `PAIRED`, `IMBALANCED`, and `UNPAIRED_HOLD`.
- Normalized inputs are clipped to `[0.0, 1.0]`; generativity uses a strictly
  positive epsilon in its denominator.
- The package uses only the Python standard library.

## Scope limits

APP v0.1.0 is a prototype framework. Its scores depend on declared metadata and
the caller-supplied interaction function. It does not independently verify
component behavior, establish that declared coverage is true, measure general
AI safety, or prove that pairing improves real-world outcomes. The benchmark
is a deterministic synthetic fixture, not empirical evidence.
