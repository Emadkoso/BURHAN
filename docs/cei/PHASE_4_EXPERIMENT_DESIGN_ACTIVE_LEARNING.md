# CEI Phase 4 — Experiment Design & Active Learning

## Scope
This phase adds immutable experiment-design records, a completeness review gate,
and deterministic prioritization of candidate experiments. It is additive and
does not modify BURHAN's epistemic kernel, memory, causal model, or execution
runtime.

## Experiment design
An `ExperimentDesign` records the hypothesis, objective, target population,
intervention, comparator, primary outcome, measurement method, independent and
controlled variables, potential confounders with corresponding mitigations,
success and failure criteria, sample-size rationale, stopping rule, risk
assessment, and UTC preregistration timestamp.

The design contract requires explicit success and failure criteria, at least one
independent variable, and a mitigation for each listed potential confounder.
The sample size is a declared design input, not a claim that statistical power
has been established. The caller must preserve the preregistered record and its
timestamp through an appropriate immutable audit mechanism.

## Review gate
Eight dimensions are reviewed: control/comparison, outcome measurement,
confounders, sample size, success/failure criteria, stopping rule, risk
assessment, and preregistration. Contradictions take precedence; incomplete
reviews remain insufficient. A complete review yields only
`READY_FOR_INDEPENDENT_REVIEW`. It is not approval to run the experiment.

## Active-learning prioritization
Candidates provide normalized values in [0, 1] for expected information gain,
estimated cost, risk, and feasibility. The deterministic heuristic is:

`score = information_gain * feasibility - cost_weight * cost - risk_weight * risk`

Weights are explicit inputs (default cost weight 0.25; risk weight 0.5).
Ties are resolved by candidate ID. This is a prioritization heuristic, not a
probability, causal estimate, validated utility function, safety certification,
or claim that the top-ranked experiment should automatically be executed.

## Safety and epistemic boundaries
- Approval is mandatory and cannot be disabled in the design contract.
- This phase does not execute experiments, contact services, or call APIs.
- No automatic hypothesis, prediction, causal-link, or knowledge-state updates.
- No result is inferred from a plan or a review-completeness decision.
- Independent review and explicit authorization remain separate gates.
- Real-world studies involving people, sensitive data, or consequential systems
  require appropriate domain-specific ethical, privacy, and safety review;
  this module does not provide that review.

## Acceptance
Run: `python -m unittest discover -s tests/cei -v`
