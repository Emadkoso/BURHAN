# BURHAN Universal Agent Brain

**Provider-neutral cognitive middleware for model-driven agents.**

Universal Agent Brain adds a structured cognitive runtime around a model supplied by the host application. It brings persistent memory, contextual retrieval, bounded tool orchestration, approval workflows, and auditable execution records into one integration layer.

## Core capabilities

- **Persistent memory:** TII-backed memory with local snapshot persistence.
- **Contextual retrieval:** retrieve relevant prior knowledge and episodes for an agent turn.
- **Bounded orchestration:** controlled tool-use loop with explicit input, response, argument, and result limits.
- **Flexible retrieval:** lexical retrieval by default, with optional embedding-assisted ranking through a host-configured callback.
- **Approval workflows:** expiring approval requests bound to tool versions.
- **Tool governance:** explicit tool allowlists and approval requests.
- **Auditability:** records of tool outcomes and agent turns.
- **Provider integration:** OpenAI-compatible HTTP adapter without a provider SDK dependency.

## Architecture

Agent Brain is middleware, not a foundation model. The host application supplies model inference and retains control of credentials, identity, authorization, tool handlers, and external side effects.

This separation lets teams organize memory and orchestration independently from the model provider while keeping application policy and execution authority in the host.

## Quick start

See the [Universal Agent Brain integration guide](docs/UNIVERSAL_AGENT_BRAIN.md) for installation, model adapter setup, tool registration, approval handling, persistence, and runtime configuration.

## Runtime and evaluation

The BURHAN main branch includes the Agent Brain runtime and its integration tests. The maintained evaluation suite includes offline runtime and contract tests, a deterministic 1,000-task scripted suite, verified-feedback transfer workflows using a controlled test harness, and live-provider benchmark tooling for configured evaluation environments.

For exact test configurations, provider runs, and measured outcomes, see the repository evaluation reports and CI records.

## Integration responsibilities

The host application provides the model, credentials, tool handlers, identity, authorization, approval interface, and controls for external side effects. Agent Brain supplies the memory, retrieval, orchestration, persistence, and audit components around that host environment.

## Product direction

Universal Agent Brain is designed as a provider-neutral cognitive middleware layer combining memory, retrieval, evidence-aware context, bounded planning and tool orchestration, feedback capture, and evaluation. It gives application developers a structured foundation for building agents whose memory and tool workflows can be inspected, integrated, and improved.
