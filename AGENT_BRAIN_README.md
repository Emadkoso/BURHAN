# SENTIENCE Universal Agent Brain — Development Preview

**Persistent cognitive middleware for model-driven agents.**

Universal Agent Brain wraps a chat model supplied by the host application; it does not contain, train, or replace that model. It adds:

- TII-backed persistent memory and local snapshot persistence.
- Retrieval of relevant prior knowledge and episodes.
- A bounded tool-use loop with input, response, argument, and result limits.
- Lexical retrieval by default, with optional embedding-assisted ranking through a host-configured embedding callback.
- Expiring approval requests bound to a tool version.
- Explicit tool allowlists and human approval requests by default.
- Auditable records of tool outcomes and agent turns.
- An OpenAI-compatible HTTP adapter without a provider SDK dependency.

## Important distinction

Agent Brain is middleware, not a foundation model. It does not establish general intelligence, objective truth, or a guaranteed improvement in the host model's reasoning or task success.

A capability-uplift claim requires a preregistered, held-out paired evaluation using the same base model, tasks, provider conditions, and repetitions, with failures, latency, token/cost overhead, and uncertainty reported. Offline scripted tests validate runtime contracts; they are not live-model evaluations.

## Quick start

See [Universal Agent Brain integration guide](docs/UNIVERSAL_AGENT_BRAIN.md) for installation, model adapter setup, tool registration, approval handling, persistence, and limitations.

## Current status

- The Agent Brain runtime is present on `main` as part of SENTIENCE.
- It remains a development-preview component, not a separately released Agent product or production-certified service.
- The existing Python distribution is the SENTIENCE package; an independent Agent distribution is not published.
- The host application supplies the model, credentials, tool handlers, identity, authorization, and external side-effect controls.

## Evidence and limitations

- Main CI baseline documented for commit `58472eb84d92f772373a1c30055d22475f56ab60`: eight executable jobs passed; live GPT acceptance was skipped. A skipped live-provider job is not a pass.
- The CI suite includes offline runtime tests, a deterministic 1,000-task scripted suite, and a verified-feedback transfer benchmark using a scripted test double. These do not prove autonomous learning or live-LLM reasoning uplift.
- Live paired benchmark tooling is present, but broad held-out live-model capability improvement is not established by the cited main CI.
- Lexical retrieval is the default. Embedding-assisted ranking is optional and requires a configured provider/callback; no embedding model is bundled or hosted by SENTIENCE.
- Local persistence and file locking do not provide distributed transactions or distributed locks.
- Storage namespacing does not authenticate users or authorize tenant access. The host must enforce both.
- Tool allowlists and approval workflows do not make unsafe handlers safe. The host owns handler design, identity, authorization, approval UI, credentials, and external side effects.
- Interrupted external side effects may be indeterminate; exactly-once execution is not guaranteed for arbitrary tools.

## Product direction

The intended capability is a provider-neutral cognitive middleware layer: memory, retrieval, evidence-aware context, bounded planning/tool orchestration, feedback capture, and evaluation. Production readiness requires appropriate live-provider evaluation, security and tenant-isolation testing, operational budgets, deployment integration, and an explicit support model.
