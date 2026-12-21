# Commercial release gates — Portable Memory & Evidence SDK

**Current disposition: NOT CLEARED FOR GENERAL AVAILABILITY.**

This checklist distinguishes implemented behavior from work that still needs evidence. A checkbox is not considered complete without a retained artifact and a reproducible procedure.

## A. Source and package identity

- [x] SDK facade exists at `burhan.portable_memory.PortableMemorySDK`.
- [x] Public import is exposed from `burhan`.
- [x] Historical SDK milestone tag exists: `portable-memory-sdk-v1.0.1`.
- [x] Current project metadata and package module both report `2.0.0`.
- [ ] Decide and document the commercial product version independently from the core distribution version.
- [ ] Build an actual wheel and source distribution from a clean checkout.
- [ ] Inspect wheel contents; confirm required modules and metadata are present.
- [ ] Install wheel into a clean Python 3.9+ environment with no repository on `PYTHONPATH`.
- [ ] Run offline acceptance tests against the installed artifact, not the source tree.
- [ ] Publish checksums and a reproducible build record.

## B. Functional acceptance

- [x] Repository tests cover provider-callable replacement with the same agent identity and storage path.
- [x] Tests cover explicit fact revision and superseded history.
- [x] Tests cover untrusted content not being promoted to a canonical fact.
- [x] Tests cover conflicting assertions not silently replacing the active fact.
- [x] Tests cover bounded compact context and provenance fields.
- [ ] Run the full SDK test suite from a clean environment and preserve raw output.
- [ ] Verify process restart persistence in a separate process.
- [ ] Test interrupted writes, malformed snapshots, and recovery behavior.
- [ ] Test concurrent writers/readers or explicitly document single-writer limits.
- [ ] Test supported Python versions and operating systems.

## C. Security and operations

- [ ] Document data-at-rest format, permissions, backup, restore, and retention.
- [ ] Conduct threat modeling for prompt injection, untrusted memory, tenant isolation, and local file access.
- [ ] Verify no secrets are written to logs, snapshots, or audit exports.
- [ ] Define deletion/export behavior and operational ownership.
- [ ] Conduct an independent security review before production claims.
- [ ] Define support, versioning, vulnerability reporting, and compatibility policy.

The SDK tests demonstrate selected logic; they are not a security certification.

## D. Licensing and rights

- [x] Current repository LICENSE is MIT for project-owned material, with third-party license terms preserved.
- [ ] Review every dependency and third-party component included in the distribution.
- [ ] Verify contributor ownership, assignments, and permission to distribute all included code.
- [ ] Decide whether the product is sold under the existing MIT terms, a separate lawful commercial service/support model, or another rights-cleared structure.
- [ ] Have qualified counsel review the proposed commercial terms and all ownership claims.

Do not replace or contradict the current LICENSE as part of this checklist.

## E. Customer validation

- [ ] Identify one design partner and document the use case.
- [ ] Execute a bounded evaluation agreement through an authorized adult/legal representative where required.
- [ ] Use synthetic or non-sensitive data for the first pilot.
- [ ] Agree measurable acceptance criteria before the pilot.
- [ ] Record independent results, limitations, and customer permission for any quotation or case study.
- [ ] Validate willingness to pay; do not treat prospect interest as revenue.

## Release decision

General availability requires all mandatory A–D gates to be evidenced, plus at least one completed customer evaluation for the target use case. Until then, describe the product as a private technical preview and do not promise production readiness, security certification, universal provider compatibility, or exclusive ownership.
