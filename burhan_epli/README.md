# EPLI v0.1 — independent prototype

Envelope-Preserving Lazy Ingestion stores the exact supplied bytes as the authoritative object and treats manifests, indexes, and extracted spans as supporting/rebuildable metadata.

## Quick start

Run from the repository root (Python standard library only):

```python
from burhan_epli import EPLIEngine, SourceDescriptor

epli = EPLIEngine("./epli-data")
receipt = epli.seal_envelope(
    b"original evidence bytes",
    source=SourceDescriptor(
        source_id="local-import-001",
        authentication_state="UNKNOWN",
    ),
    media_type="application/octet-stream",
)
print(epli.verify_envelope(receipt.envelope_id))
restored = epli.restore_envelope(receipt.envelope_id)
```

Text extraction is opt-in and currently supports UTF-8 text only:

```python
result = epli.lazy_extract(receipt.envelope_id, "evidence")
```

Run tests and the deterministic fixture benchmark:

```sh
python -m unittest discover -s burhan_epli/tests -v
python -m burhan_epli.benchmark
```

## On-disk layout

- `raw/sha256/`: content-addressed original bytes; never automatically deleted.
- `manifests/`: one JSON manifest per envelope. Identical bytes from distinct sources still receive distinct envelope IDs and manifests.
- `indexes/epli.sqlite3`: rebuildable envelope/span index plus audit events.
- `derived/spans/`: disposable extraction output.
- `archive/sha256/`: verified local archive copies.

## Integrity and trust boundaries

- SHA-256 verifies byte equality against the digest recorded in the manifest. It does not authenticate a source, establish provenance truth, or establish that content is true.
- The manifest checksum detects accidental or uncoordinated changes. It is not a digital signature: an attacker able to rewrite the manifest can recompute the checksum. The prototype records manifest authentication as `UNSIGNED`.
- Source authentication is carried as an explicit status supplied by the caller and is never inferred from content hashes.
- `NOT_FOUND_IN_EXTRACTED_VIEW` means only that the current extractor/query found no span. It is not proof that no evidence exists.
- Offsets emitted by the UTF-8 extractor are byte offsets into the exact original byte sequence.
- Archive operation copies and verifies; it does not delete the original. Retention metadata is descriptive in this prototype; no automatic deletion or legal-hold enforcement is implemented.
- The only implemented archive backend is local filesystem. No remote/cloud archive, PDF/Office parser, embeddings, summary generation, or external service is included.
- SQLite metadata/index and audit events are local. Audit records are not cryptographically signed or tamper-evident against an administrator who can rewrite the database.

## Current maturity

This is an isolated prototype, not integrated into Evidence Ingestion, Evidence Pipeline, KAE, or TII. Its benchmark uses a small synthetic fixture and is not representative of production workloads. Do not treat this package as a production retention, compliance, or evidence-authentication system.
