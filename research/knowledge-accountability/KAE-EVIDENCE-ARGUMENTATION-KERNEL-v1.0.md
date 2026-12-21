# KAE Evidence–Argumentation Kernel v1.0

**Status:** Research specification and isolated executable prototype  
**Implementation module:** `burhan/kae_evidence_kernel.py`  
**Tests:** `tests/test_kae_evidence_kernel.py`  
**Compatibility:** Does not replace or modify KAE v0.1, BURHAN production retrieval, or `burhan/knowledge_accountability.py`.

## 1. Design objective

KAE must account for the lifecycle of a claim, not merely store a current status. A claim's admissibility is recomputed from its evidence, source lineage, justification paths, scope, and revision events. The system must preserve contradictory information, distinguish source authentication from content verification, avoid double-counting copied sources, and retain viable alternative support after one path is revoked.

The intended separation is:

`Evidence -> Provenance -> Justifications / Challenges -> Epistemic evaluation -> Revision history`

## 2. Core invariants

1. **Provenance is not trust; trust is not truth.** Source authentication and content verification are separate inputs. Both are required for an evidence item to ground a proof path in this prototype.
2. **AND within a path; OR across paths.** All premises and evidence references inside a justification are required. Distinct justifications for one claim are alternatives.
3. **No unsupported bootstrap.** Evaluation begins with admissible direct evidence and computes a least fixed point. A self-loop or mutual dependency cycle without a grounded seed yields no admissible support.
4. **Selective revocation.** Evidence and source revocation triggers full recomputation. An alternative valid path can preserve the claim; if all paths disappear, the claim becomes `UNKNOWN`.
5. **Four-valued information state.** Support and refutation are tracked independently: `UNKNOWN`, `SUPPORTED`, `REFUTED`, `CONFLICT`. Contradictions are retained, not majority-voted away.
6. **Provenance-aware independence.** Derived evidence inherits root source identities. Two publisher IDs that merely copy the same root do not count as independent support.
7. **Append-only revisions.** Evidence additions, revocations, justifications, attacks, and withdrawals are events in a SHA-256 hash-chained ledger. A tampered event log fails verification.
8. **Scope containment.** A justification's scope must fit within each evidence scope and each premise proof scope. Query APIs also accept an explicit requested scope; a path valid in a narrow context cannot satisfy a broader query.
9. **Polarity integrity.** Evidence referenced by a justification must have the same support/refute polarity as the justification conclusion. Refutation evidence cannot be laundered into support.
10. **Strict ledger typing.** Serialized verifier assessments must be JSON booleans; truthy strings or numbers are rejected even if a caller recomputes the event hash.
11. **Bounded, fail-explicitly evaluation.** Provenance alternatives are never silently truncated; exceeding `max_paths` raises `ProvenanceLimitError`.

## 3. Formal semantics

Let `E(C)` be evidence items about claim `C`, and `J(C)` its alternative justifications. For a justification `j`:

`Valid(j) = all required evidence items are active and verified AND every premise has an admissible support path covering j.scope AND all referenced evidence scopes cover j.scope AND j is not withdrawn or undercut by active challenge evidence.`

All premises and evidence requirements within one justification are conjunctive. Justifications are disjunctive alternatives:

`Support(C) = OR over j in J(C) of Valid(j)`.

A direct evidence item is a base proof path. Derived paths are repeatedly added from already grounded premise paths until no new path appears. This least-fixed-point construction prevents an ungrounded dependency cycle from creating its own foundation.

Each provenance term is a set of root source identities. For a derived evidence item, `derived_from` is conjunctive: the child inherits the union of all parent root identities. Distinct proof terms are alternatives. Minimal terms are returned for a scope-filtered query; unscoped provenance reporting preserves distinct root sets across contexts. Two support paths are called independent by this prototype only when their root identity sets are disjoint and both paths apply in a common requested context. This is a conservative operational criterion, not proof of institutional or causal independence.

For each claim, independently compute:

- `S(C)`: at least one admissible support path;
- `R(C)`: at least one admissible refutation path.

Then:

| S(C) | R(C) | State |
|---:|---:|---|
| 0 | 0 | `UNKNOWN` |
| 1 | 0 | `SUPPORTED` |
| 0 | 1 | `REFUTED` |
| 1 | 1 | `CONFLICT` |

This is a four-valued information state. It is not a probability, confidence score, or assertion of real-world truth.

## 4. Evidence, source identity, and lineage

Every evidence item stores:

- evidence ID and claim ID;
- source ID;
- polarity (`support` or `refute`);
- source-authentication result;
- content-verification result;
- explicit scope;
- optional parent evidence IDs.

Authentication answers whether the source identity/chain is accepted by an external verifier. Content verification answers whether the content is actually established under the relevant protocol. One must not be inferred from the other.

`derived_from` means all listed parent records contribute to the derived record. Parent revocation invalidates derived evidence transitively. A root source is the `source_id` of an evidence item with no parent evidence. Evidence with parents inherits root identities from those parents, rather than treating the publisher as a new independent origin.

The prototype receives Boolean authentication and content-verification assessments from its caller. It does not implement cryptographic source authentication, calibration of sensors, truth discovery, or adversarial identity resolution. Callers making contextual decisions should use `state(..., scope=...)`, `is_admissible(..., scope=...)`, and `has_independent_supports(..., scope=...)`; omitting scope asks for aggregate support in any recorded context and is not a substitute for contextual authorization. Unscoped independence only compares paths with overlapping scopes.

## 5. Justifications and attacks

A justification is a distinct argument path with:

- a stable justification ID;
- a conclusion claim and polarity;
- zero or more premise claims;
- zero or more required evidence IDs (at least one premise or evidence item is required);
- a rule ID and explicit scope.

Multiple justifications for the same claim are retained independently. Replacing or revising a claim does not overwrite a prior justification ID.

The v1 prototype supports **evidence-backed undercut edges**: a verified `REFUTE` evidence item can attack one justification. The attack is active only while its evidence remains active. Revoking the challenge source or withdrawing the attack reinstates the original path on recomputation.

**Important limitation:** this prototype does not yet implement full recursive Dung abstract argumentation, counter-attacks against attacks, preferred/stable semantics, or a complete structured-argumentation calculus. Rebuttal is represented by independent refutation evidence. These are explicit research items for the next iteration, not silently claimed capabilities.

## 6. Revision and audit model

The ledger is append-only. Current state is a deterministic materialized view recomputed from the event stream. Revocation changes admissibility; it does not erase historical evidence or justification events. Serialization preserves the complete sequence and hash chain. The hash chain detects accidental or unauthorized payload modification relative to a trusted checkpoint, but by itself does not provide signatures, external timestamping, or protection if an attacker can rewrite the entire log and its checkpoint.

## 7. Relationship to Qur'anic design inspiration

The project may draw ethical and methodological inspiration from:

- Al-Hujurat 49:6: verification before acting on a report;
- Al-Isra 17:36: do not assert what one has no knowledge of;
- Al-Baqarah 2:282: documentation and auditable testimony;
- An-Nisa 4:135: apply justice even when it challenges one's own interests.

These are design inspirations, not claims that scripture specifies this software's data structures, algebra, algorithms, or mathematical semantics.

## 8. What is implemented in this prototype

- separate source authentication and content verification;
- direct support and refutation evidence;
- multiple alternative justification paths;
- conjunction of premises within a path;
- root-source lineage through copied/derived evidence;
- conservative disjoint-root independence check;
- evidence-backed attacks on a selected justification;
- source/evidence/justification/attack revocation or withdrawal;
- four-valued claim states;
- least-fixed-point evaluation for grounded derivations;
- append-only SHA-256 hash-chained event history;
- scope containment and explicit provenance explosion limits.

## 9. Known limitations and next research gates

1. Implement full argument-to-argument attack and defense with formally selected grounded semantics, while preserving premise dependencies.
2. Replace Boolean source-authentication inputs with a pluggable, independently audited verifier contract.
3. Define rule soundness contracts, rule versioning, and proof objects; the current `rule_id` is metadata, not a proof checker.
4. Formalize temporal validity, expiry, and as-of-time replay.
5. Strengthen source independence beyond disjoint root IDs using entity resolution and common-cause/dependency analysis.
6. Add a persistence adapter with transaction and concurrency guarantees; the in-memory kernel is deterministic but not thread-safe or crash-durable.
7. Add property-based, mutation, adversarial, and hidden holdout tests.
8. Compare with canonical or independently verified reference systems before making broad performance or novelty claims.

## 10. Reproduction

```bash
python -m pytest -q tests/test_kae_evidence_kernel.py
```

No network, model calls, paid APIs, or non-standard dependencies are required.
