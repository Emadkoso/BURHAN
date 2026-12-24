# Retrieval Shadow Mode — isolated v1

## Purpose

Compare the legacy retrieval callback and the ERK callback on the same query
without selecting either result as the production answer.

## Safety properties

- Both callbacks are injected; this module does not know or modify runtime wiring.
- No memory writes, persistent logs, network calls, or model/API calls.
- Query text, callback reason strings, fact values, and evidence text are not returned.
- Stable evidence identities are represented only by one-way SHA-256 fingerprints.
- Only allowlisted statuses, opaque identity fingerprints, and fixed reason codes are compared.
- The production result is explicitly marked `UNCHANGED`.
- Exceptions are reduced to exception type; exception messages are not exposed.
- The aggregator retains only allowlisted classification counts and agreement rate.

## Host contract

The host supplies two callables with signature
`retriever(query_text, context_mapping) -> mapping`. The ERK callback should
compile and retrieve through the isolated ERK instance. The legacy callback
should invoke the existing read-only retrieval path. The host is responsible
for ensuring both callbacks are read-only and use the same immutable snapshot.

Example:

```python
comparator = RetrievalShadowComparator(
    legacy_retriever=legacy_read_only,
    erk_retriever=erk_read_only,
)
report = comparator.compare(query_text, context)
# Keep report in process memory or pass only its aggregate to a test harness.
# Do not use it to choose or replace the user-facing production answer.
```

## Classification

- `AGREEMENT`: same allowlisted status and same identity fingerprints.
- `LEGACY_ONLY`: legacy reports FOUND while ERK does not.
- `ERK_ONLY`: ERK reports FOUND while legacy does not.
- `DISAGREEMENT`: other status or identity mismatch.
- `ERROR`: either callback raises or returns an invalid payload.

A matching status without a matching identity is not agreement.

## Limitations and acceptance

This is a comparison harness, not runtime integration. It does not itself
instantiate the legacy or ERK retrievers, snapshot a real user's memory, or
prove that host callbacks are side-effect free. Begin with synthetic fixtures.
Any real-memory trial must be explicitly authorized and performed on a
read-only snapshot, with no query text, fact values, raw evidence, or callback
reason strings persisted.
