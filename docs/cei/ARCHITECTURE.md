# BURHAN-CEI-001 — Causal Executable Intelligence

**Status:** CEI Phases 0–6 are implemented; evidence-gated learning lifecycle v1 is added on this branch.  
**Compatibility:** Python >=3.9; standard library only.  
**Core boundary:** additive package under `burhan.cei`; existing epistemic, memory, NPC, Agent Brain, and tool-runtime components remain unchanged.

## 1. Design objective

CEI coordinates a model-independent problem-solving lifecycle around existing BURHAN capabilities. It is not a replacement LLM, a claim of human-level intelligence, or proof of superiority over other systems.

The system distinguishes:
- observations from interpretations;
- provenance from trust and truth;
- correlation from causation;
- prediction from observed outcome;
- proposed action from executed action;
- execution from verified completion;
- knowledge revision from strategy learning.

## 2. Hybrid intelligence

The architecture combines deterministic contracts and state transitions, formal or statistical methods where their assumptions hold, and model adapters for language understanding and candidate generation. Models are replaceable providers, not owners of canonical memory or truth status.

## 3. Logical components

1. **Intent and Problem Compiler** — converts user intent into a bounded `ProblemSpec`.
2. **World Model** — represents entities, states, temporal validity, relations, constraints, and explicitly qualified causal edges.
3. **Epistemic Boundary** — adapts existing BURHAN provenance, evidence, truth, and temporal components without duplicating their policies.
4. **Hypothesis Engine** — records competing explanations and their assumptions.
5. **Predictive Engine** — emits falsifiable predictions with scope and optional calibrated probability.
6. **Active Experiment Engine** — ranks candidate information-gathering actions by expected decision value, cost, and risk.
7. **Meta-Reasoner** — selects a strategy based on task class, evidence state, prior measured performance, and resource budget.
8. **Execution Fabric** — invokes host-approved tools and records outcomes; host retains execution authority.
9. **Independent Verification** — evaluates explicit success criteria using evidence independent of the generator where feasible.
10. **Evolution Engine** — proposes knowledge or strategy updates; accepted changes require evidence and policy checks.

## 4. Task lifecycle

`RECEIVED -> UNDERSTANDING -> MODELING -> REASONING -> PLANNING`

Planning may enter `AWAITING_APPROVAL` before an external or sensitive action. The Phase 0 state machine defaults to requiring approval before execution; the host must validate approval references rather than trusting caller-supplied strings. Execution proceeds to verification. Completion is evidence-gated; partial, failed, and abstained outcomes remain explicit.

Simple retrieval tasks may use a shorter future path, but must not bypass applicable epistemic and execution controls.

## 5. Phase 0 implementation

This change introduces:
- immutable standard-library data contracts;
- a deterministic task state machine;
- explicit verification-gated completion;
- tests for contract invariants and additive compatibility.

It does **not** implement causal discovery, simulation, model routing, web search, tool execution, persistent CEI storage, or autonomous learning. Those are later phases and must not be advertised as available capabilities.

## 6. Non-goals

- No changes to existing BURHAN core modules.
- No migration or rewrite of memory storage.
- No provider API calls.
- No autonomous external side effects.
- No new runtime dependencies.
- No claims of benchmark superiority before controlled evaluation.
