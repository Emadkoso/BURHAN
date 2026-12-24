# Epistemic Retrieval Kernel (ERK) — isolated v1

## Purpose

ERK is an isolated orchestration layer for retrieving knowledge according to
the epistemic kind requested. It does not replace or mutate TII,
FactLifecycle, EntityIdentityLedger, Isnad, Tabayyun, or AL-MIZAN.

The central invariant is:

> A query is routed to one epistemic lane. Candidates from different lanes
> are not merged into one similarity-ranked competition.

## Current implementation

`burhan/epistemic_retrieval.py` provides:

- `KnowledgeQuery`: a validated, language-neutral query contract.
- `KnowledgeQueryCompiler`: an explicit host resolver interface. Without a resolver,
  it accepts only patterns already declared by `FactLifecycle` and abstains on other wording.
- `EpistemicRetrievalKernel`: direct current-fact retrieval from the existing
  FactLifecycle ledger, evidence reconstruction from the existing TII node,
  and a call to the existing host AL-MIZAN assessor.
- A completeness certificate distinguishing inspected scope from scope not
  inspected.

## Routing contract

| Intent | Owner | ERK v1 behavior |
|---|---|---|
| `direct_fact` | FactLifecycle + TII evidence + AL-MIZAN | Implemented for current facts |
| `episodic` | TII episodic adapter | Adapter contract only |
| `evidence` | Isnad / evidence adapter | Adapter contract only |
| `reasoning` | SemanticReasoner / reasoning adapter | Adapter contract only |

The adapter lanes are deliberately not implemented by guessing at internal
storage formats. Until an explicit adapter is supplied, ERK returns `UNKNOWN`
with an incomplete certificate.

## Query interpretation

A host resolver has the contract:

```python
resolver(text: str, context: Mapping[str, Any]) -> KnowledgeQuery | Mapping
```

The resolver proposes routing metadata; it does not establish truth. It must
return `resolution_status="ambiguous"` or `"abstained"` if entity, predicate,
temporal scope, or intent cannot be grounded. Similarity alone must never
auto-merge entity identities.

Without a configured resolver, only existing canonical `FACT_SCHEMA` query
patterns are recognized. This is intentional fail-closed behavior, not a
claim of broad multilingual understanding.

## AL-MIZAN boundary

For a direct fact query, ERK retrieves exactly one FactLifecycle record by its
resolved entity/predicate address. Unrelated episodic or conversational nodes
are not supplied as competing candidates. The evidence node and its provenance
are then passed to the existing `answerability_assessor` callback, normally
`UniversalAgentBrain._assess_with_al_mizan`.

ERK does not change Al-Mizan thresholds, synthesize evidence, mark sources as
verified, or override abstention/conflict. Missing evidence or a failed
assessment returns `INSUFFICIENT_EVIDENCE`.

## Result states

- `FOUND`: the requested lane returned an item and, for direct facts,
  AL-MIZAN accepted its evidence.
- `NOT_FOUND`: the resolved current entity/predicate address has no active fact.
- `UNKNOWN`: the query/lane/scope could not be completely evaluated.
- `CONFLICT`: the FactLifecycle ledger or lane explicitly reports conflict.
- `INSUFFICIENT_EVIDENCE`: a candidate exists but evidence governance abstained.
- `AMBIGUOUS`: query interpretation did not resolve safely.

These states are not interchangeable. In particular, `NOT_FOUND` is scoped to
the resolved FactLifecycle address; it does not mean the information is absent
from every memory store.

## Explicit v1 limitations

1. The natural-language resolver is an injected host dependency. ERK does not
   call a paid API or silently use a model.
2. Current direct facts are implemented. Historical fact projection is not yet
   routed; it returns `UNKNOWN` until a temporal adapter is added.
3. Episodic, evidence, and reasoning lanes expose adapter contracts only.
4. This branch does not wire ERK into `UniversalAgentBrain.run()`. The legacy path
   remains unchanged for comparison and rollback.
5. A completeness certificate describes the requested lane/scope actually
   checked; it is not a global proof that every possible store was searched.

## Integration and acceptance gates

Do not wire ERK into production retrieval until all of the following are met:

- Unit tests pass on the target local checkout.
- The Arabic mixed-query regression resolves to the intended entity/predicate
  using a deterministic offline resolver.
- Large numbers of semantically similar episodic memories do not enter the
  direct-fact candidate set.
- Current, historical, missing, ambiguous, and conflicting cases remain
  distinguishable.
- The existing AL-MIZAN assessor's decisions are preserved exactly.
- Legacy retrieval and ERK are run in shadow mode on the same offline corpus;
  disagreements are recorded, not silently resolved.
- No changes are made to the main execution path until separately approved.
