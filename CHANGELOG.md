## Unreleased — NPC Brain independent CI baseline

- Add a dedicated C++17/C ABI build-and-test matrix for Linux, Windows, and macOS.
- Add Python 3.9 and 3.12 native ctypes, NPC core regression, and fact-lifecycle/persistence checks bound to the exact pull-request head SHA.

## Unreleased — Adversarial async checkpoint performance validation

- Add repeated 2/4/8-caller asynchronous HTTPS checkpoint benchmarks with per-run P50/P95/P99, throughput, publication counts, and dispersion; retain strict per-repeat performance assertions.
- Add deterministic latency jitter, repeated CAS conflicts, pre-CAS outage, lost acknowledgement after remote commit, missing read-back, restart recovery, receipt-signature checks, and checkpoint-head verification.

## Unreleased — Optimistic concurrent checkpoint commit

- Replace the network-held SQLite write lock with optimistic external compare-and-set and bounded conflict retries; no fixed coalescing delay is introduced.
- Refresh the receipt-ledger snapshot after the anchor read so receipts committed during network latency can share one checkpoint naturally.
- Accept a concurrent winner only after validating the exact local ledger prefix and reading back the confirmed external head; preserve fail-closed rollback, fork, outage, and ambiguous-read behavior.
- Add multiprocess 2/4/8 acceptance against a separate SQLite HTTPS anchor, signed receipt verification, latency percentiles, throughput, and successful checkpoint-publication counts; require P95 and throughput improvement over the frozen serialized baseline.

## Unreleased — Independent adversarial checkpoint acceptance

- Add independent two-process Policy Gate acceptance against one shared receipt SQLite database and a separate HTTPS anchor database; verify signed receipts, fail-closed retries at publish/read-back boundaries, and report baseline versus concurrent-load latency percentiles and throughput.

## Unreleased — Synchronous external checkpoint commit

- Require an authenticated external checkpoint acknowledgement and read-back verification before returning completed decisions or stored receipts when checkpoint-required mode is enabled.
- Serialize snapshot-and-anchor operations across processes with a SQLite write reservation; require idempotency keys and a stable receipt-signing secret, re-confirm pending receipts on retries, and reject divergent restored-ledger prefixes.
- Keep commit status in an HTTP response header so the signed receipt remains byte-for-byte verifiable; fail closed on anchor outage, ambiguous acknowledgement, conflicting heads, or local rollback.
- Add HTTPS integration coverage for acknowledgement loss, retry, outage, concurrent commit callers, stale restore, and the HTTP 503-to-200 idempotent recovery path.
## Unreleased — End-to-end checkpoint recovery regression

- Exercise the production HTTPS checkpoint client against the SQLite reference service using separate receipt and anchor databases.
- Verify checkpoint persistence across anchor service restart and fail-closed detection when restoring a consistent but older receipt-database backup after a newer external checkpoint.

## Unreleased — Independent checkpoint service reference implementation

- Add a stdlib HTTP service backed by SQLite WAL with durable transactional compare-and-set, append-only checkpoint history, per-tenant bearer-token isolation, bounded request parsing, and sanitized responses.
- Add real loopback HTTP integration tests for concurrent CAS, restart durability, tenant isolation, authentication, rollback, idempotency, malformed requests, and body limits.
- Bind only to loopback and document external TLS termination, separate-host trust requirements, operational release gates, and the fact that this reference service