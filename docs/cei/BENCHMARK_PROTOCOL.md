# BURHAN-CEI Benchmark Protocol

No superiority claim is permitted from architecture diagrams, smoke tests, or curated examples.

## Comparison arms

1. A single model with a fixed prompt and the same allowed information.
2. A conventional model-plus-tools agent.
3. BURHAN CEI with the same task budget and permitted tools.

## Evaluation domains

- evidence-grounded knowledge and temporal revision;
- causal hypothesis discrimination;
- prediction accuracy and probabilistic calibration;
- experiment selection and information value;
- tool execution and verified task completion;
- generalization to held-out problem families;
- adversarial contradiction and abstention.

## Experimental controls

- Pre-register tasks, metrics, exclusions, and thresholds.
- Separate development, validation, and held-out test sets.
- Match model versions, tool access, context limits, budgets, and time limits where possible.
- Use hidden ground truth for diagnostic tasks.
- Repeat stochastic trials and report confidence intervals.
- Record failures, abstentions, latency, token/API cost, and tool errors.
- Use independent evaluation for claims that materially affect product positioning.

## Primary metrics

Task success, factual error rate, unsupported-claim rate, evidence completeness, calibration error, causal discrimination accuracy, prediction loss, experiment utility, cost per verified task, and held-out generalization.

Thresholds must be set before final evaluation based on a measured baseline. Do not invent pass rates after observing results.
