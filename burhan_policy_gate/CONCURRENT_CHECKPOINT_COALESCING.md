# Concurrent checkpoint commit coalescing

The Policy Gate synchronous external commit protocol can optionally use a short
admission window to let concurrently arriving requests persist their receipts
before one request acquires the existing cross-process SQLite write reservation
and publishes the shared ledger head.

## Configuration

Set `BURHAN_CHECKPOINT_COALESCE_WINDOW_MS` to an integer from `0` through
`250`. The default is `0`, which preserves the previous no-delay behavior.
A deployment may begin with a small value (for example, 25–50 ms) and measure
its own workload before choosing a setting. Values outside the supported range
fail closed with `invalid_checkpoint_coalesce_window`.

## Commit guarantee

The window is only an admission optimization. It does not acknowledge a
receipt, weaken SQLite serialization, or make the anchor optional. After the
window, each caller must still:

1. Acquire the existing SQLite `BEGIN IMMEDIATE` reservation.
2. Observe the complete local receipt-ledger head.
3. Publish with the external anchor's atomic compare-and-set contract when
   required.
4. Read the anchor back and verify the exact store identity, sequence, and
   head hash.
5. Return from the commit protocol only when the confirmed head includes that
   caller's durable receipt.

A caller whose receipt is appended after a prior checkpoint is confirmed must
cause a later checkpoint to advance the anchor before that caller can be
acknowledged. Anchor outage, ambiguous acknowledgement, malformed
configuration, and CAS conflicts remain fail-closed.

## Operational trade-off

The admission window adds up to the configured delay to each commit attempt.
It can reduce duplicate checkpoint publications during bursts, but does not
guarantee a throughput improvement for low-volume or already serialized
traffic. Benchmark latency percentiles, throughput, anchor request counts,
and failure recovery under the actual deployment topology before enabling it.
The included multiprocess test uses an in-process shared-state anchor test
double; it is not evidence of independent-host network performance or a
production deployment.
