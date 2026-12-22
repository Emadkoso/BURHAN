# BURHAN SDK — Pilot Support Boundaries and Limitations

**Release status:** Private technical preview, version 2.0.0.

## Supported evaluation surface

The current public SDK facade includes:
- `PortableMemorySDK` construction with a host-provided model callable;
- `remember(...)` for fact assertions and explicit updates;
- `recall(...)` with optional history;
- `ingest_untrusted(...)` with a non-promotion boundary;
- `compact_context(...)` for bounded context projection;
- `run(...)` delegation to the configured agent brain;
- `audit_snapshot_html()` for an HTML audit snapshot.

Exact behavior must be checked against the delivered artifact and its versioned API documentation.

## Environment statement

Package metadata declares Python `>=3.9`. The reported release verification and customer ZIP smoke test were run using Python 3.14. Do not claim that all declared Python versions, operating systems, or deployment configurations have been validated.

## Host-application responsibilities

The integrating application is responsible for:
- model provider credentials and secure secret storage;
- model-specific request and response adapters;
- authentication and authorization;
- tenant and user separation;
- tool execution permissions;
- storage permissions and filesystem security;
- backups, restore, retention, and deletion;
- monitoring, incident response, and operational controls.

## Explicit non-claims

The current preview does not claim:
- encryption at rest;
- security certification or independent penetration-test approval;
- multi-tenant isolation;
- managed cloud hosting or a hosted control plane;
- source authenticity merely from provenance metadata;
- guaranteed factual truth;
- universal compatibility with every model provider;
- concurrency safety or crash-recovery guarantees beyond specifically tested cases;
- production readiness for arbitrary workloads;
- service-level agreements or guaranteed support response times.

## Pilot support scope

A bounded pilot may include:
- installation guidance for the supplied artifact;
- help reproducing a defect using synthetic data;
- clarification of documented SDK interfaces;
- review of a completed acceptance report.

Unless separately agreed in writing, it does not include:
- 24/7 support;
- uptime or response-time guarantees;
- custom integrations;
- security remediation commitments;
- production incident response;
- managed operation or data hosting;
- legal, regulatory, or compliance advice.

## Safe defect reports

Include the SDK version, Python version, operating system, minimal synthetic reproduction, expected behavior, observed behavior, and a redacted traceback.

Never include API keys, passwords, access tokens, private keys, customer memory files, or sensitive personal data.

## Licensing and commercial terms

The repository currently identifies the project license as MIT for project-owned material, while third-party components remain subject to their own terms. Do not promise exclusive rights, proprietary licensing, transfer of ownership, indemnity, or commercial restrictions without a qualified rights review and authorized written agreement.
