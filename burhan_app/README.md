# Azwaj Pairing Protocol (APP) v0.1.1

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
- Numeric inputs, weights, and thresholds must be finite; weights cannot be
  negative, epsilon must be positive, and imbalance thresholds stay in [0, 1].
- Equal-scoring valid candidates are resolved by lexicographically smallest
  component ID, independent of candidate-pool order.
- The package uses only the Python standard library.

## Benchmark scope

`python -m burhan_app.benchmark` exercises one fixed synthetic pairing path
and reports its selected pairing state and local elapsed time. It does not
report error-detection, unsafe-allow, or false-block rates because no proposal
validator is implemented in APP. These synthetic fixture measurements are
not empirical model evaluations or evidence of general AI safety.

## Scope limits

APP's scores depend on declared metadata and the caller-supplied interaction
function. It does not independently verify component behavior, establish that
declared coverage is true, measure general AI safety, or prove that pairing
improves real-world outcomes.
