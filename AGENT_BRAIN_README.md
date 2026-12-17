# SENTIENCE Universal Agent Brain — Development Preview

**Persistent cognitive middleware for model-driven agents.**

Universal Agent Brain wraps a chat model supplied by the host application. It does not contain, train, or replace the model.

## Current capabilities

- TII-backed structured memory with local snapshot persistence and reload.
- Lexical retrieval with confidence and recency signals; optional embedding-assisted ranking when the host supplies an embedding callback.
- Bounded model/tool orchestration with limits on requests, estimated tokens, and payload sizes.
- Explicit tool allowlist; registered tools require human approval by default.
- Approval lifecycle with expiry and tool-version binding.
- Execution records, feedback capture, and auditable agent turns.
- Tenant/agent/user storage namespacing hooks. The host application remains responsible for authentication and authorization.
- OpenAI-compatible chat-completions adapter without a bundled provider SDK.

## Important distinction

Agent Brain is middleware, not a foundation model. It cannot be described as GPT/Claude/Gemini-equivalent. No general improvement in reasoning or task success is established without a controlled paired evaluation against the same raw model.

## Current development status

The Agent Brain prototype and its current hardening changes are present in `main`. It remains a development preview, not a production-certified or separately released Agent product. The package metadata and distribution name still target the SENTIENCE SDK; a distinct Agent package/release strategy is not yet implemented.

## Current automated evidence

The latest inspected main CI run is [#961](https://github.com/Emadkoso/Npc-brain-/actions/runs/50116556470), on commit `f4a88f338222b75896f88c523aa60b43e2dbc2a9`. Its four Python matrix jobs passed the Agent Brain focused suite, credential-free paired probe, deterministic 1,000-task runtime suite, and verified-feedback transfer benchmark. Package build and release-archive checks also passed. The live GPT acceptance job was skipped.

These checks validate deterministic runtime behavior and harness operation; they do not execute a live paired-model capability evaluation. No broad held-out live-model result or independent provider qualification is established by this CI run.

## Evaluation boundary

The live paired benchmark harness is available at `benchmarks/agent_brain_paired.py`. Its scope is a bounded comparison using the same model and deterministic local tool handlers. The 1,000-task offline suite is a separate deterministic runtime test, not 1,000 live LLM tasks.

See [Universal Agent Brain integration guide](docs/UNIVERSAL_AGENT_BRAIN.md), [evaluation protocol](docs/AGENT_BRAIN_EVALUATION_PROTOCOL.md), and [Project Status](docs/PROJECT_STATUS.md).

## Production gates still open

Production suitability requires held-out live-model paired evaluation, adversarial security testing, operational and cost measurements, deployment-grade tenant isolation and authorization, resilience testing, and release-specific integration evidence.
