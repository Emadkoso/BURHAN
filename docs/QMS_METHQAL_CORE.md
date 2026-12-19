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
