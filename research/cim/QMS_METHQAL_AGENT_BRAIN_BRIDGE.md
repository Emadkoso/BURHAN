# QMS-METHQAL Agent Brain Bridge (Experimental)

This change adds a separate optional `QMSMethqalMonitor` to `UniversalAgentBrain` as a read-only tool. It does not replace the existing CIM monitor and is not enabled by default.

## Interface

Create one monitor per independent episode or stream. Supply already-standardized signed deviations for the exact configured component names. The monitor does not estimate training means/scales, learn a graph, or prove graph edges causal. Use `reset=True` at each new independent episode.

## Frozen equations

```text
W_tilde[i,j] = W[i,j] / max(1, sum_k W[i,k])
A = alpha I + beta W_tilde
p(t) = soft_threshold(A p(t-1) + gamma b(t) + q(t), tau)
m(t) = eta m(t-1) + (1-eta) p(t)
```

The Mithqal update uses the newly computed `p(t)`. Both states initialize to zero. Defaults: alpha=0.70, beta=0.25, gamma=0.50, tau=0, eta=0.97, lambda_pm=1, lambda_max=2, kappa_max=1.

Readouts:
- `score_p_l2 = ||p||_2`
- `score_pm = ||p||_2 + lambda_pm ||m||_2`
- `score_max = max_i(|b_i| + lambda_max |p_i| + kappa_max |m_i|)`

## Safety and scope

The tool is read-only and cannot trigger external actions. Scores are not calibrated probabilities, diagnoses, causal attributions, or action recommendations. It is opt-in; no default prompt, planner, memory, or action path is changed. A stateful monitor must not be shared across unrelated episodes or concurrent streams.

This implementation bridge is not evidence that QMS improves general agent reasoning. A separate paired evaluation is required to measure task quality, false-alert behavior, latency, and tool-call overhead against baseline and CIM-only variants.