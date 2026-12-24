# CEI Data Contracts

The Phase 0 contracts are immutable Python dataclasses. Collection fields use tuples to avoid accidental mutation and to keep values compatible with Python 3.9.

## ProblemSpec

Defines objective, inputs, constraints, assumptions, success criteria, allowed actions, risk level, and optional deadline. The host remains responsible for authorization and identity.

## KnowledgeStateUnit

Represents a scoped claim with valid-time metadata, observation time, provenance references, supporting and contradicting evidence, dependencies, and revision lineage.

A `VERIFIED` unit must carry provenance and supporting-evidence references. This is a structural minimum, not an assertion that those references are independently valid. Existing BURHAN epistemic components remain authoritative for actual evaluation.

## Hypothesis and Prediction

Hypotheses are candidate explanations, not facts. Predictions identify expected observations and evaluation criteria. Probabilities are optional and bounded to [0, 1]; the contract does not imply calibration.

## ExperimentPlan

Describes a proposed information-gathering procedure, its target hypotheses, expected information gain, estimated cost, risk, and approval requirement. It does not execute the experiment.

## ExecutionEvidence

Records whether an action was executed, failed, or blocked. A blocked or failed action cannot be marked as verified execution.

## VerificationReport

Completion requires a report for the same task, status `VERIFIED`, success criteria met, and at least one evidence reference.

## LearningUpdate

Learning changes are proposals. Marking an update accepted requires evidence references. Persistence, review, and policy enforcement belong to a later evolution service.
