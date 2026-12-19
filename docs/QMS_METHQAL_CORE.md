# QMS-METHQAL in the BURHAN Core

`burhan.qms_methqal.QMSMethqal` is an optional, deterministic, pure-Python temporal monitor.
It has no third-party runtime dependencies and does not require an LLM or GPU.

## Contract

- Inputs are **standardized signed deviations** supplied by the host. Raw sensor/source normalization is outside this class.
- The graph is fixed at construction; weights are finite, non-negative, and row-normalized.
- Per tick, the monitor updates the bounded linear recurrence with soft thresholding, then updates Mithqal EWMA memory using the newly computed state.
- `S_rank = ||p||₂ + lambda_pm * ||m||₂` is a global magnitude readout.
- `S_max` is the maximum configured component contribution `|b_i| + lambda_p|p_i| + lambda_m|m_i|`.
- `dominant_component` identifies the largest configured contribution. It is a diagnostic ranking, **not a causal root-cause finding** and not proof of deception.
- Scores are not calibrated probabilities, forecasts, or action recommendations.

## Default parameters

| Parameter | Default | Meaning |
|---|---:|---|
| `alpha` | 0.70 | Local previous-state retention |
| `beta` | 0.25 | Propagated-state coefficient |
| `gamma` | 0.50 | Current deviation gain |
| `tau` | 0.0 | Soft-threshold dead zone |
| `eta` | 0.97 | Mithqal EWMA decay |
| `lambda_pm` | 1.0 | Mithqal-memory weight in `S_rank` |
| `lambda_max` | 2.0 | State contribution weight in `S_max` |
| `kappa_max` | 1.0 | Memory contribution weight in `S_max` |

The adapter exposes `lambda_max` and `kappa_max`. The core still accepts
`lambda_p` and `lambda_m` as compatibility aliases; new integrations should
use the canonical names. Supplying both names for the same coefficient is rejected.

The default `eta=0.97` is retained as the existing API default, not claimed as
an empirically optimal value. At a one-step sampling interval, its EWMA
half-life is about 22.8 steps; `eta=0.95` gives about 13.5 steps. Select
between them only through a predeclared evaluation on the target sampling rate
and workload; changing the value changes temporal persistence.

## Stability scope

For non-negative row-normalized weights, the induced infinity norm of the propagation matrix is at most one. With non-negative alpha/beta and `alpha + beta < 1`, the homogeneous linear recurrence is contractive in infinity norm; soft-thresholding is non-expansive. This does not bound arbitrary unbounded external inputs: bounded-state claims require bounded deviations and external inputs.

## Lifecycle

Use one monitor instance per independent entity/episode. Call `reset()` when beginning an independent episode. The class is deterministic and synchronous; callers own scheduling, persistence, and thread-safety.

## Example

```python
from burhan.qms_methqal import QMSMethqal

monitor = QMSMethqal(
    ["source_a", "source_b"],
    [[0.0, 0.0], [0.6, 0.0]],
)
result = monitor.observe({"source_a": 1.2, "source_b": -0.1})
print(result["S_rank"], result["S_max"], result["dominant_component"])
```

## Reproducible synthetic comparison

From the repository root, run:

```bash
python benchmarks/qms_methqal_vs_cim_v1.py
```

The benchmark feeds identical deterministic synthetic observations and identical
recurrent-state dynamics to CIM v1 and QMS-METHQAL. It reports pooled average
precision for a sustained low-amplitude signal and an isolated spike, and
compares QMS-METHQAL at `eta=0.97` and `eta=0.95`. The generator, seed, event
schedule and readouts are emitted in the JSON report. This is a controlled
stress test only: it is not a reproduction of SKAB, has one fixed seed, does
not include confidence intervals, and cannot establish general superiority,
causality, or calibrated probabilities.
