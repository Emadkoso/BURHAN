# BURHAN Portable Memory SDK — Product Brief

**Document status:** Internal product-planning draft  
**Technical baseline reviewed:** `main` at `a4efd596a13b293f3405de8c4ac66205f4a1dff4`  
**Distribution status:** Not approved for a new package release or customer transfer.

## 1. Product in one sentence

A local-first, model-provider-independent memory and evidence layer that helps an AI agent retain user-confirmed facts, preserve correction history, and expose the basis for recalled information when the host application changes models.

## 2. The customer problem

Agent builders commonly keep important context in prompts, application-specific databases, or provider-specific memory features. This can make continuity difficult when they change models, rebuild an agent, or need to inspect why a fact was recalled.

The SDK addresses a narrower, testable problem: **keep an agent's structured memory and fact lifecycle outside the model provider**, so the host can replace its model callable without intentionally discarding the same persisted memory file.

## 3. Initial customer

**Primary:** independent developers and small teams building persistent AI agents or internal assistants.

**Initial use case:** a single-agent application that needs to remember user-confirmed facts, correct them explicitly, preserve superseded values, and inspect provenance.

**Not the initial target:** regulated medical, legal, financial, safety-critical, multi-tenant, or autonomous write-enabled systems.

## 4. What the current SDK does

Based on the current repository implementation and quickstart:

- Provides a `PortableMemorySDK` facade over existing BURHAN components; it is not a separate second memory engine.
- Uses a stable `agent_id` and optional persistent TII snapshot path.
- Supports explicit fact assertions and explicit corrections.
- Preserves bounded superseded history when a correction is recorded.
- Returns active facts with evidence/provenance metadata and an AL-MIZAN assessment.
- Rejects arbitrary untrusted sources from being promoted through the trusted `remember` path.
- Provides an untrusted-input acknowledgement path that does not promote the supplied text.
- Offers bounded compact-context projection and an offline mock-model demo.
- Can be reconstructed with a different model callable while reusing the same agent identity and storage path.

## 5. What it does not claim

The SDK is not, by itself:

- A truth oracle or independent source-authentication service.
- A guarantee of prompt-injection resistance.
- A general semantic search engine or complete replacement for every vector/graph database.
- A multi-tenant hosted memory service.
- A concurrency-safe shared storage service for multiple processes.
- A production-certified system for regulated or safety-critical decisions.
- Proof that a model's answer is correct merely because a stored fact was recalled.

The host application remains responsible for authentication, authorization, user consent, model inference, tool execution, operational security, backups, and deployment controls.

## 6. Product boundary and architecture

The first product boundary is the Python SDK facade and its local persistence workflow. Keep the core cognitive kernel unchanged while preparing this product layer.

The current documented interface is intentionally small:

```python
from burhan import PortableMemorySDK

sdk = PortableMemorySDK(
    model_callable,
    agent_id="support-agent",
    storage_path="./support-agent.json",
)

sdk.remember("customer", "plan", "Standard")
fact = sdk.recall("customer", "plan")
```

Provider switching is performed by constructing another SDK instance with the same `agent_id` and `storage_path`, but a different model callable.

## 7. Known launch blocker

The repository's open Issue #254 documents a defect in query-filtered `compact_context()`: a trailing-`s` normalization can turn `status` into `statu`, omitting an otherwise accepted fact from a filtered projection.

The issue explicitly prohibits modifying files under `burhan/` without owner approval. Until an approved fix and regression tests exist:

- Do not advertise query-filtered compaction as reliable.
- Do not use a filtered compact result as proof that no matching fact exists.
- Keep the MCP adapter's documented workaround distinct from the SDK behavior.
- Treat this defect as a release gate for any product workflow that depends on query-filtered compaction.

## 8. Evidence currently available

The repository quickstart records prior acceptance results, including cross-model acceptance 5/5, feedback transfer 250/250, and fact-revision live recheck 2/2. These are historical repository-recorded results, not fresh independent reruns in this product brief.

The quickstart also explicitly notes that the untrusted-input live report was not a passing scorer result, and that broad live runs include provider/quota errors. Do not turn these into claims of universal provider compatibility, broad prompt-injection resistance, or superiority over competing products.

Before making external performance claims, publish the exact dataset, version pins, scripts, raw outputs, scoring rules, and limitations for a reproducible comparison.

## 9. Distribution and rights boundary

The repository's `docs/RIGHTS_AUDIT.md` is marked **INCOMPLETE**. It records the adopted direction as **open source + paid services**, not a paid proprietary SDK release. It also says no commercial deliverable has yet been cleared for customer transfer.

Accordingly:

- Do not sell exclusive rights to MIT-covered code.
- Do not claim the entire repository has one uniform license.
- Do not distribute a new commercial package or customer source/binary bundle until the exact deliverable has a documented rights basis and the required review is complete.
- Potential revenue should initially be framed around integration, custom adapters, engineering/customization, maintenance/support, training, and consulting, subject to appropriate contracting and authorization.
- Any payment, contract, tax, or legal commitments must be handled by an appropriately authorized operator with qualified review, as the rights audit requires.

## 10. Product acceptance gates

A customer-facing pilot should not be described as ready until all applicable gates pass:

1. **Installability:** clean environment install from documented instructions.
2. **Persistence:** close/recreate process and verify facts survive restart.
3. **Provider switch:** swap the model callable while preserving the same agent identity and storage.
4. **Correction:** explicit correction changes the active value and retains superseded history.
5. **Conflict:** unconfirmed conflicting assertion does not silently replace the active value.
6. **Trust boundary:** untrusted input is not promoted to canonical memory.
7. **Auditability:** exported audit identifies source/evidence metadata and current/history status.
8. **Compaction:** exact behavior and limitations documented; Issue #254 resolved before filtered compaction is sold as a feature.
9. **Security:** storage permissions, backup/restore, deletion, secret handling, and host authorization reviewed.
10. **Rights:** exact customer deliverable and contract cleared under the current rights audit.

## 11. Positioning statement

**BURHAN Portable Memory SDK helps developers keep an agent's structured memory independent of its model provider, with explicit fact correction and inspectable evidence metadata.**

Avoid claims such as "never forgets", "guarantees truth", "immune to prompt injection", "more accurate than Zep", or "production-ready for every agent".

## 12. Next decision

The next technical milestone is a clean-install, offline customer-acceptance suite around the existing public SDK interface, with no changes to `burhan/`. In parallel, complete the rights audit for the precise Python deliverable and define a narrowly scoped integration-service pilot.
