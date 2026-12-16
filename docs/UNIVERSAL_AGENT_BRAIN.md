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
    # Enable stable tenant/agent storage isolation when serving multiple tenants.
    tenant_id="tenant-from-authenticated-session",
    agent_id="stable-agent-id",
    # Optional: isolates memory/approvals per authenticated user.
    user_id="user-from-authenticated-session",
    max_requests_per_minute=30,
    max_estimated_tokens_per_run=12000,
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

The pending request stores the suspended model context. After a successful
approval, SENTIENCE sends the bounded tool result back to the model and returns
a `resumed_response` when the model completes the turn. If the model requests
another tool, the outcome reports `continuation_status="additional_tool_requested"`
and the application must handle that follow-up explicitly. A failed continuation
is reported as `continuation_status="resume_failed"`; it does not undo an
already completed external side effect.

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

## Runtime controls and deployment boundaries

- Retrieval remains deterministic lexical ranking by default. Pass an
  `embedding_fn(text) -> sequence[float]` callback to enable optional cosine
  similarity ranking combined with lexical relevance, confidence, and recency.
  SENTIENCE does not bundle or host an embedding model; the application owns
  its latency, cost, privacy, and vector-dimension consistency.
- Set `tenant_id` together with an explicit stable `agent_id` and
  `persistence_path` to derive an opaque, separate local storage namespace
  for each tenant/agent pair. Optionally set `user_id` to isolate each
  authenticated user within that tenant/agent namespace. The caller must derive tenant IDs from a trusted
  authenticated identity, never from model output or untrusted request data.
  If `user_id` is used, derive it from the authenticated principal in the same way.
  Pass `authorization_fn(tenant_id, agent_id, principal_id, action) -> bool`
  to delegate run/approval/rejection authorization to the host application's
  policy. The callback is supplied by the host application. It must use authenticated principal IDs and return exactly
  `True` to allow an action. Without the callback, SENTIENCE provides storage
  namespacing only; it does not authenticate users or authorize access.
- Local persistence uses an advisory OS file lock around a complete run or
  approval operation, reloads the latest snapshot while holding the lock, and
  writes snapshots atomically. This coordinates cooperating processes on a
  local filesystem. It is not a distributed lock, does not promise correctness
  on network filesystems, and does not replace a transactional database for
  horizontally scaled deployments.
- `max_requests_per_minute` enforces a persisted rolling per-agent request
  limit. `max_estimated_tokens_per_run` limits estimated prompt plus output
  tokens. `max_daily_cost_usd` can be paired with
  `input_cost_per_1k_tokens` and `output_cost_per_1k_tokens` to enforce a
  conservative daily cost estimate. Estimates use approximately four
  characters per token; they are not provider billing data. For exact billing
  controls, integrate provider usage metadata and enforce limits at the
  application/provider gateway.
- Pending approvals expire after the configured TTL and are bound to the
  registered tool version. Changing the handler version invalidates an
  outstanding approval. `max_pending_approvals` limits active requests;
  `max_approval_history` bounds the persisted lookup history (default 1,024,
  and never lower than the active-request limit). The oldest terminal records
  are evicted first. Pending and indeterminate executing records are retained;
  if they fill the history cap, new approval requests are rejected until space
  becomes available. Execution outcomes also enter TII's bounded history.
  A successful approval resumes the model once with the tool result, subject
  to the configured estimated token and daily cost budgets. A subsequent tool
  request is surfaced to the application rather than silently executed.
- TII persistence applies its configured `memory_limit` to structured
  collections (knowledge nodes, relationships, evidence, predictions,
  decisions, procedures, and per-node evidence history). Oldest records are
  evicted by update/creation time; this is bounded working-state retention, not
  an archival store. The application-owned `working_memory` dictionary and
  individual property payload sizes are not capped by this policy; hosts must
  keep those values bounded. Export or archive records externally when full
  historical retention is required. The Agent Brain turn sequence is stored
  separately from retained conversation nodes so memory eviction does not
  recycle turn IDs.
- The HTTP adapter caps response bytes. Configure trusted model endpoints and
  protect credentials in the host application. The adapter currently does not
  expose provider usage metadata or implement provider retries.
- Tool output is recorded as returned; the runtime cannot independently prove
  that arbitrary tool output is true. Run tools with least privilege and
  validate arguments in each handler.
- The Agent Brain feature remains a development feature and is not included in
  the published `1.5.0` package. No production certification or comprehensive
  cross-provider benchmark is claimed.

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

### Recorded live run (pre-hardening baseline)

The recorded three-repetition run `49089585816` reported SENTIENCE success on
6/6 probes (100%) versus 3/6 (50%) for the raw-model baseline. Mean response
latency was 3.959 s versus 6.676 s; median 3.453 s versus 5.566 s; and P95
7.179 s versus 14.564 s. This run covered only the two configured memory/tool
probes and predates the tenant, file-lock, embedding, budget, and approval-
continuation changes in this branch. It is not evidence that those new controls
improve model reasoning or that SENTIENCE outperforms competing frameworks.

Run details: https://github.com/Emadkoso/Npc-brain-/actions/runs/49089585816

