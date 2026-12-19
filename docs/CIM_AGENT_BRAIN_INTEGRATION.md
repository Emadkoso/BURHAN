# Experimental CIM ↔ Agent Brain bridge

## Status

This is an optional, read-only integration prototype. It does not modify the
Agent Brain reasoning loop, memory, planner, authorization, or action execution.
The caller supplies a component graph and one current vector of already-
standardized signed deviations. The monitor returns a structured CIM signal
that the Agent Brain can inspect as an allowlisted tool result.

## What it adds

- Maintains recurrent CIM state for a monitoring episode.
- Propagates current signed deviations over a configured directed graph.
- Reports total component impact, the cross-component propagated contribution,
  local deviations, and propagation candidates. A candidate must have both
  sufficient total CIM state and sufficient cross-component contribution while
  its current local deviation remains below the local threshold. Self-decay
  alone is not labeled as propagation.
- Supports explicit reset between independent episodes.

A candidate is a model signal, not proof that an upstream component caused a
downstream problem. The graph, normalization, reference values, scale, and
thresholds are supplied by the integrating application.

## Minimal use

~~~python
from burhan import CIMPropagationMonitor

monitor = CIMPropagationMonitor(
    ["database", "api"],
    [[0.0, 0.0], [1.0, 0.0]],  # database -> api
    alpha=0.30, beta=0.40, gamma=1.0, tau=0.01,
)
cim_tool = monitor.as_agent_tool()
# Pass cim_tool in UniversalAgentBrain(..., tools=[cim_tool]).
# The tool accepts: {"deviations": {"database": 1.0, "api": 0.0}}
~~~

The tool is deterministic and read-only. It is marked as not requiring human
approval because it performs no external action and mutates only its own
episode-local mathematical state. The host application controls observation
submission and episode resets.

## Frozen update and stability

The update mirrors the frozen CIM recurrence:

~~~text
p[t+1] = soft_threshold((alpha I + beta W_tilde) p[t] + gamma b[t] + q[t], tau)
W_tilde[i][j] = W[i][j] / max(1, sum_k W[i][k])
~~~

Rows are receivers and columns are sources. This prototype accepts
non-negative edge weights and requires alpha >= 0, beta >= 0, and
alpha + beta < 1. Since each normalized row sum is at most one, this is a
conservative sufficient infinity-norm contraction bound for the configured
non-negative graph. It is not a universal stability theorem for arbitrary
signed or time-varying systems.

The current input is causal: no future observations or labels are accepted.
The optional q[t] vector must be explicitly supplied; it defaults to zero.

## Test

From the repository root:

~~~bash
python -m pytest -q tests/test_cim_agent_bridge.py
~~~

The deterministic test uses a two-node synthetic directed chain. It checks
that a source deviation at one tick can create a downstream CIM candidate on
the next tick while the downstream local deviation remains below its own
threshold. A no-edge control must not create that downstream signal. The test
also checks parity with research/cim/core.py and verifies that the tool can
be registered in UniversalAgentBrain without an LLM or network request.

## Limits

- The monitor reports cross-component contribution, not proof of physical
  causation or correctness of the configured graph.
- No real-world early-warning performance is established.
- The supplied graph has not been validated against physical documentation.
- No causal attribution or calibrated failure probability is established.
- The test does not demonstrate that an LLM interprets the output correctly.
- It does not show improved task success, fewer errors, or better decisions in
  an end-to-end Agent Brain benchmark.

The next evaluation requires a separate, predeclared multi-component
environment with hidden cascade labels, matched no-CIM and CIM-enabled Agent
Brain runs, episode-level paired uncertainty, and a negative control. Keep the
CIM equation and parameters frozen during that evaluation.
