# BURHAN Portable Memory & Evidence SDK

**Positioning:** Persistent memory and evidence-aware fact lifecycle for Python AI applications.

**Status:** Private technical preview. Not general availability.

## The problem

AI applications often lose useful project context when a process restarts, a model callable changes, or facts are corrected. Teams then rebuild context, repeat work, or struggle to understand which value is current and why it changed.

## What BURHAN provides today

The current SDK exposes a Python facade over BURHAN's existing agent and memory components. The host application supplies a model callable; BURHAN manages the configured agent identity and memory state.

Implemented SDK capabilities include:

- Persistent memory using a host-selected storage path.
- Fact assertions and explicit corrections with superseded history.
- Provenance metadata for remembered facts.
- A boundary that prevents untrusted input from being promoted through the SDK's canonical fact-writing API.
- Fact recall with an AL-MIZAN assessment within the implemented scope.
- Optional bounded compact-context projection.
- HTML audit snapshot export.
- Reuse of the same logical agent identity and storage path with a replacement model callable.

## What customers integrate

The host application provides a callable matching:

`model(messages) -> text`

The application remains responsible for provider authentication, model-specific request/response translation, user authorization, tool execution, tenant separation, secrets, backups, retention, and monitoring.

Changing a model callable while retaining the same `agent_id` and `storage_path` is the SDK's provider-portability pattern. Compatibility with each named provider must be demonstrated by the customer's adapter and an acceptance test; universal provider compatibility is not claimed.

## Best initial use cases

1. Long-running Python AI assistants that need durable project memory.
2. Developer tools that need explicit fact correction and history.
3. Internal research or operations assistants that need inspectable memory records.

## Important boundaries

BURHAN memory metadata does not independently authenticate external sources or guarantee that a remembered claim is true. The current SDK does not provide encryption at rest, multi-tenant isolation, security certification, or a managed cloud service. Concurrency, crash recovery, operating-system compatibility, and deployment-specific security require validation before production use.

## Evaluation path

Start with synthetic or non-sensitive data. Agree on a bounded workflow and measurable acceptance criteria before evaluating. A successful technical demo is not, by itself, proof of production readiness or willingness to pay.

## Distribution and licensing

The current project distribution is named `burhan`, version `2.0.0`, and is installed from an authorized source checkout. It is not currently a separately published PyPI SDK package. The repository's current license is MIT for project-owned material, with third-party terms preserved. No exclusivity or proprietary-license claim is made here.
