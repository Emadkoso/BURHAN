# SENTIENCE Universal Agent Brain

## Scope

Universal Agent Brain is a model-agnostic middleware prototype. It wraps a
callable chat model and adds TII-backed persistent memory, lexical retrieval,
a bounded tool loop, an allowlisted tool registry, explicit approval requests,
and execution records.

It does not contain, train, or replace an LLM. It does not prove that a model
reasons better. That claim requires paired evaluation using the same model,
prompts, tools, and task set with and without SENTIENCE.

## Minimal integration

```python
from sentience import AgentTool, OpenAICompatibleChatAdapter, UniversalAgentBrain

model = OpenAICompatibleChatAdapter(
    base_url="http://localhost:8000/v1",
    model="your-model",
    api_key=None,  # use a server-side secret for hosted providers
)

brain = UniversalAgentBrain(
    model=model,
    persistence_path="agent-memory.json",
    tools=[
        AgentTool(
            name="lookup_status",
            description="Read the status of a task",
            handler=lambda args: {"status": "ready", "task": args["task"]},
            requires_approval=False,  # only for operations safe to run automatically
        )
    ],
)

result = brain.run("Check task alpha")
print(result["response"])
```

The adapter speaks the OpenAI-compatible chat-completions HTTP contract. A
provider must expose that contract; provider-specific APIs may need a separate
adapter. The API key is supplied by the application and is not bundled.

## Tool approval lifecycle

Tools are allowlisted. By default, a registered tool requires approval. When
the model requests one, `run()` returns a tool event with
`status="approval_required"` and an `approval_id`. The handler has not run.

The application must present the proposed tool and arguments to an authorized
human, then call one of:

- `brain.approve_tool_call(approval_id)` to execute the pending request.
- `brain.reject_tool_call(approval_id, reason)` to reject it.

Approval requests are stored in TII working memory and survive a save/reload.
A request can be approved or rejected only while pending. The runtime persists
an `executing` state before invoking a handler; if the process stops during an
external side effect, it does not automatically replay that request. Arbitrary
external tools cannot be guaranteed exactly-once by this wrapper.

After approval, the application receives the tool result. If the model needs to
interpret that result and continue the conversation, the application should
pass the result into a subsequent agent turn. The current prototype does not
automatically resume the suspended model turn.

Set `requires_approval=False` only when the application deliberately trusts
that operation to run automatically. Do not use that setting for irreversible,
external, financial, account, or otherwise sensitive operations.

## Model response contract

Preferred model response:

```json
{
  "response": "I will inspect the task.",
  "tool_call": {
    "name": "lookup_status",
    "arguments": {"task": "alpha"}
  }
}
```

A final response sets `"tool_call": null`. Plain-text responses are accepted
as final answers but cannot request tools. Tool arguments should be JSON
objects. Unknown tools and malformed arguments are rejected.

## Current limitations

- Retrieval is deterministic lexical ranking using token overlap, evidence confidence, and recency; it is not embedding-based semantic search.
- Input, model response, tool argument, tool result, and pending approval budgets are configurable independently. In particular, `max_tool_argument_chars` limits serialized arguments while `max_tool_result_chars` limits serialized tool outputs. Defaults are conservative starting points, not universal production limits.
- Pending approvals expire after the configured TTL and are bound to the registered tool version. Changing the handler version invalidates an outstanding approval.
- The HTTP adapter caps response bytes. Configure trusted model endpoints and protect credentials in the host application.
- A persistence file should have one active writer. The current local-file persistence implementation does not provide distributed locking or multi-process transaction guarantees.
- The HTTP adapter has been tested against a local HTTP stub, not a live
  external model provider.
- No live-model paired benchmark has established an improvement in reasoning,
  task success, or factuality.
- Tool output is recorded as returned; the runtime cannot independently prove
  that arbitrary tool output is true.
- The current prototype has no built-in tenant isolation, per-user authorization
  model, rate limiting, token/cost budget enforcement, or provider retry policy.
  Applications must enforce access control and isolate persistence per agent.
- The tool loop is bounded, but that alone is not a complete production safety
  boundary. Run tools with least privilege and validate arguments in each
  handler. The host application remains responsible for user identity,
  authorization, tenant isolation, and secure deployment.
- The package version is unchanged on this development branch. This feature
  has not been released to the package index.

## Required validation before production claims

Run the same held-out tasks with the same model, context, tools, and budgets in
two conditions: raw model and model plus Universal Agent Brain. Use blinded
scoring and report per-task outcomes, confidence intervals, latency, token and
cost overhead, memory recall after restart, tool-call accuracy, and unsafe
tool-attempt rates. Include adversarial memory and prompt-injection scenarios.


## Paired live-model benchmark

Run `benchmarks/agent_brain_paired.py` against an OpenAI-compatible model
endpoint. The same endpoint and deterministic local tool handlers are used for
the raw-model baseline and the SENTIENCE Agent Brain condition. The benchmark
includes tool-use and persistent-memory-after-reload probes, reports success
rates and latency, and writes a JSON artifact.

The manual GitHub Actions workflow
`.github/workflows/agent-brain-paired-benchmark.yml` requires the repository
Actions secret `OPENAI_API_KEY` and a model ID supplied at dispatch time.
Never put API keys in source files, workflow inputs, or chat messages.

This is an initial, small paired capability probe, not a comprehensive agent
benchmark or statistical certification. It intentionally does not claim
token/cost measurements because the current adapter does not expose provider
usage metadata. Run more repetitions and a broader held-out task suite before
drawing general conclusions. The baseline has no persistent memory; that
difference is the feature under test in the memory scenario.
