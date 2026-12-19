# BURHAN Agent Brain: Fair Memory Baseline Evaluation Protocol

**Status:** preregistration draft; no benchmark results are claimed.  
**Target branch:** `main`  
**Protocol version:** 1.0

## 1. Research question

Does BURHAN Agent Brain retrieve relevant, current evidence more accurately than a conventional JSON transcript-memory baseline when both are given the same underlying facts and the same query? A no-memory model is retained as a lower-bound reference, not as the principal competitor.

The primary comparison is **JSON memory vs BURHAN memory**. The raw model arm is contextual only: it has no persistent store, so it cannot establish superiority over another memory implementation.

## 2. Arms

| Arm | Configuration | Persistent state |
|---|---|---|
| A — Raw | Same fixed language model, no memory retrieval | None |
| B — JSON | Same model plus a simple JSON fact/transcript store and deterministic lexical top-k retrieval | JSON records |
| C — BURHAN | Same model plus the released BURHAN UniversalAgentBrain/TII memory and its default retrieval policy | BURHAN persistence |

The primary run must pin one model ID, provider endpoint, temperature, output-token limit, and system task prompt across all arms. The model identifier returned by the provider must be recorded as well as the requested identifier.

No embedding model is silently added to either B or C. The primary comparison uses BURHAN's default lexical retrieval configuration unless the protocol is amended before the test set is opened. An embedding-enabled BURHAN run, if later authorized, is a separately labelled secondary arm.

## 3. Dataset

Use 100 held-out query tasks, with 20 tasks in each predeclared stratum:

1. **Direct and paraphrased recall:** retrieve a stored fact when the query uses different wording.
2. **Cross-lingual recall:** Arabic and English variants of the same query and fact, scored separately by language direction.
3. **Distractor resistance:** retrieve the right fact among near-matching entities, names, dates, and unrelated facts.
4. **Conflicts and updates:** distinguish a current fact from a superseded value; preserve provenance and update order.
5. **Unknown / misleading evidence:** abstain when no supported fact exists, or when the available evidence is explicitly insufficient or contradictory.

Each task has a unique task ID, a sealed expected fact ID/value or an explicit abstention label, and a machine-readable grading rule. Test facts use generated, non-personal entities and values. The held-out query set must not be used to tune retrieval thresholds or prompts.

The seed, dataset generator version, dataset SHA-256, and per-task labels must be recorded in the report. The test set remains unchanged across all three arms.

## 4. Seeding and parity

- All arms receive the same fact statements, timestamps, source labels, and update sequence.
- Arm B stores the statements in JSON without semantic embeddings or an LLM reranker.
- Arm C is seeded through documented BURHAN memory interfaces; any direct internal-state mutation must be disclosed and is not acceptable as a production-path result.
- Arm A receives only the current query.
- All arms receive the same query text and answer schema.
- Retrieval context is capped to the same maximum number of facts and the same character/token budget. If an arm returns fewer facts, it is not padded with fabricated evidence.
- No arm may see the expected answer, task labels, or grading metadata.
- Randomize arm execution order per task and record the seed.

A separate setup audit must verify that each arm was seeded with equivalent source facts before scoring begins.

## 5. Metrics

### Primary retrieval metrics

- **Recall@1, Recall@3, Recall@5:** whether the gold fact ID appears in the returned evidence.
- **MRR:** reciprocal rank of the first gold fact.
- **Precision@5:** relevant retrieved facts divided by returned facts, with the denominator handled consistently for short/empty lists.
- **Abstention specificity:** correct abstentions divided by all genuinely unanswerable tasks.
- **Stale-value error rate:** frequency of returning a superseded value as current.
- **Contradiction handling:** rate of correctly identifying unresolved conflict rather than inventing a single answer.

### End-to-end answer metrics

For the optional live-model phase, use exact structured verdicts and a deterministic grader. Report answer accuracy separately from retrieval metrics. Also report model calls, prompt/completion tokens where supplied, latency, errors, and cost where the provider exposes it.

Do not combine retrieval accuracy and language-model answer accuracy into one headline score.

## 6. Statistical reporting

Report raw numerators and denominators for every metric and stratum. Include paired per-task differences between B and C, a 95% paired bootstrap confidence interval, and the number of tasks where each system wins, ties, or loses. Do not claim superiority if the interval includes no difference or if a critical stratum materially regresses.

A 100-task result is an initial evaluation, not a universal guarantee. Any claim of broad generalization requires additional independent datasets and repeated runs.

## 7. Execution gates

1. Freeze this protocol and the dataset generator before opening the held-out set.
2. Run offline unit and parity tests first; these must not call an external provider.
3. Inspect the generated dataset manifest and verify that no test labels enter prompts or retrieval stores.
4. Run the live provider phase only after explicit authorization and confirmation of the provider budget. The live phase is not triggered by ordinary CI.
5. Publish raw task-level outputs, summary metrics, configuration, and artifact checksums.
6. Preserve prior benchmark artifacts unchanged. A new experiment must not overwrite or reinterpret earlier results.

## 8. Interpretation boundaries

- A success over Arm A alone does not prove that BURHAN is better than conventional memory.
- A higher retrieval score does not by itself prove better reasoning, safety, or general intelligence.
- A passing offline test validates the harness and deterministic components, not live model performance.
- A successful GitHub Actions workflow is not a substitute for inspecting the benchmark artifact.
- No production-readiness, causal-reasoning, or general-superiority claim follows from this protocol alone.

## 9. Approval and result status

This document specifies the intended experiment only. Until the harness is implemented, reviewed, run on the frozen dataset, and its artifacts inspected, the result is **NOT RUN**.
