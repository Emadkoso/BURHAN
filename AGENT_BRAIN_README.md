# SENTIENCE Universal Agent Brain — Development Preview

**Persistent cognitive middleware for model-driven agents.**

Universal Agent Brain wraps a chat model without replacing it. It adds:

- Persistent TII memory across application restarts.
- Lightweight retrieval of relevant prior knowledge and episodes.
- A bounded tool-use loop with input, response, argument, and result limits.
- Confidence- and recency-aware lexical memory retrieval.
- Expiring approval requests bound to a tool version.
- An explicit allowlist for tools.
- Human approval requests for tools by default.
- Auditable records of tool outcomes and agent turns.
- An OpenAI-compatible HTTP adapter with no provider SDK dependency.

## Important distinction

SENTIENCE does not contain or train a language model. It is a cognitive
middleware layer. No improvement in model reasoning or task success is claimed
until a paired evaluation against the same raw model demonstrates it.

## Quick start

See [Universal Agent Brain integration guide](docs/UNIVERSAL_AGENT_BRAIN.md)
for installation, model adapter setup, tool registration, approval handling,
and limitations.

## Current development status

The Universal Agent Brain prototype and its hardening changes are merged into
the repository's `main` branch. This remains a development preview, not a
production certification or a separately released Agent product. The existing
package metadata and distribution name still target the SENTIENCE NPC SDK.
A separate Agent product/distribution strategy is required before publishing
an Agent-specific package.

## Current evidence

- CI covers the Python SDK matrix, package build/install checks, and the
  portable Unity core workflow.
- Unit tests cover the adapter contract using a local HTTP stub.
- Unit tests cover memory persistence and reload.
- Unit tests cover allowlisted tool execution, default approval, approval
  persistence, rejection, and duplicate execution prevention.
- No live-model paired benchmark has yet established a capability improvement.
- Retrieval is lexical rather than embedding-based.
- No live external model provider has yet been independently validated.

## Product direction

The intended product is a provider-neutral cognitive layer for AI agents:
memory, evidence-aware context, planning hooks, controlled tool execution,
feedback capture, and evaluation. Production readiness requires real-model
paired benchmarks, security testing, tenant isolation, operational budgets,
and deployment integration work.
