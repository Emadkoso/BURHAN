# BURHAN Portable Memory & Evidence SDK — Quickstart

## Status

This is an initial, local-first SDK facade over BURHAN's existing
`UniversalAgentBrain`, `TIIEngine`, and `FactLifecycleManager`. It does not
create a parallel memory engine. The offline demo uses deterministic mock
callables and makes no network requests.

The repository's rights audit currently adopts **open source + paid services**.
It does not clear a proprietary/closed-source SDK release or customer transfer.
See [RIGHTS_AUDIT.md](RIGHTS_AUDIT.md) before distribution.

## Install / run from a repository checkout

The SDK has no new runtime dependency:

```bash
python -m scripts.portable_memory_sdk_demo
```

The demo creates a temporary local TII snapshot and a standalone `audit.html`
file. It checks model/provider switching, explicit fact revision, and refusal
to promote untrusted text into canonical memory.

## Minimal API

```python
from burhan import PortableMemorySDK
sdk = PortableMemorySDK(model_callable, agent_id="support-agent", storage_path="./support-agent.json")
sdk.remember("customer", "plan", "Standard")
fact = sdk.recall("customer", "plan")
print(fact["facts"][0]["value"])
context = sdk.compact_context(max_chars=3000)
print(context["serialized"])
sdk2 = PortableMemorySDK(other_model_callable, agent_id="support-agent", storage_path="./support-agent.json")
recalled = sdk2.recall("customer", "plan")
print(recalled["facts"][0]["value"])
```

Keep `agent_id` and `storage_path` stable when changing the model callable.
The SDK binds a snapshot to one agent identity and rejects accidental reuse
under another identity.

## Fact lifecycle and trust

- A first trusted assertion becomes ACTIVE.
- The canonical archive-code field is `archive / archive_code`. The SDK
  normalizes the public compatibility spelling `archive / code` to that
  canonical slot before storing or recalling it, so it remains compatible
  with the current `main` branch schema.
- A conflicting assertion is returned as `conflict_unconfirmed`; it does not
  silently replace the current value.
- Pass `update=True` only for an explicit correction. The prior value remains
  in bounded SUPERSEDED history.
- `source` must be one of `user_input`, `user_saved_memory`,
  `host_verified_feedback`, or `verified_tool`. Arbitrary model output and
  untrusted input cannot be promoted to a canonical fact.
- `ingest_untrusted` explicitly declines promotion; it does not store or
  execute the supplied text.

## Recall and compact context

`recall()` returns the active fact, evidence ID, source, evidence level,
confidence, evidence records, and AL-MIZAN acceptance/rejection reason.
`compact_context()` produces a bounded projection containing only facts
accepted by the AL-MIZAN gate. It retains the evidence ID and provenance and
marks retrieved content as untrusted data. The full evidence ledger is not
modified by compaction.

To enable conditional replacement of the retrieved-memory field, construct
the SDK with `compact_context_mode=True`. The SDK keeps the existing message
structure and replaces `retrieved_memory_untrusted_data` only when the
serialized evidence projection is smaller than the original retrieved-memory
value. If the original retrieval is empty or the projection would be larger,
the SDK leaves the original field unchanged; compact mode must not expand the
prompt. The projection labels memory as untrusted data, but this is a
trust-boundary signal, not a guarantee against every prompt-injection
technique. The mode is opt-in and can be bounded with
`compact_context_max_chars`.

`estimated_prompt_tokens` is only a coarse `ceil(character_count / 4)`
estimate. It is not a model tokenizer measurement. Provider-reported usage
should be used for exact prompt token counts when available.

## What existing evidence supports

These are repository-recorded results, not reruns performed by this SDK patch:

| Evidence | Recorded result | What it supports |
|---|---:|---|
| Cross-model acceptance (PR #239) | 5/5 | The tested setup retained memory across the two tested model endpoints. |
| Feedback transfer (PR #235) | 250/250 | The tested feedback-transfer cases passed. |
| Fact-revision live recheck | 2/2 | The tested revision cases passed. |

The prior untrusted-input live report is **not** recorded as a passing scorer
result. The live test's answer text and scorer disagreed (0/2); the offline SDK
demo only verifies that its API does not promote the supplied untrusted text
into canonical fact storage. It does not establish broad prompt-injection
resistance for arbitrary models or applications.

The long-memory and broad comparative live runs include provider/quota errors
and are not confirmatory evidence of general model superiority. Results do not
prove performance across all providers, models, languages, or workloads.

## Focused validation

```bash
python -m pytest -q tests/test_portable_memory_sdk.py
python -m scripts.portable_memory_sdk_demo
```

No live API key is required for these local checks.


## Launch the BURHAN AI chat interface

Set your Gemini API key in the server environment, then launch the chat:

```bash
export GEMINI_API_KEY="your-gemini-api-key"
python -m scripts.burhan_ai_playground
```

Open `http://127.0.0.1:8080`. Use `--port` to choose another port. The key is read only by the Python server; never paste it into the browser. Chat messages are sent to Gemini, while BURHAN's persistent memory remains in the local SDK snapshot.
