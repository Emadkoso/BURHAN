# BURHAN Go-to-Market Plan

**Initial product:** BURHAN Portable Memory & Evidence SDK  
**Initial buyer:** Python developers and small teams building AI assistants or agents  
**Status:** Private technical preview; controlled evaluations only

## Positioning

Persistent memory and explicit fact revision for Python AI applications.

Primary message:

> Keep application memory and correction history when the process restarts or the host replaces its model callable.

Do not lead with broad claims about AGI, universal intelligence, universal provider support, or changing the world. Sell the observable workflow.

## Initial market wedge

Start with developers who already have a Python AI application and can identify a concrete memory failure:

- context must survive process restarts;
- facts need explicit correction and retained history;
- the host wants to replace its model callable without discarding the configured memory state.

Avoid targeting all AI users at once. Do not build a new chat platform as a prerequisite.

## Proof before promotion

Use one reproducible demonstration:

1. Save a synthetic fact.
2. Recreate the SDK instance with the same agent identity and storage path.
3. Recall the fact.
4. Correct it.
5. Show the superseded history.
6. Show untrusted input is not promoted through the canonical fact-writing API.
7. Export and inspect the audit snapshot.

Publish only test results tied to a specific source revision and environment.

## Customer discovery

Contact a small number of relevant Python AI developers for feedback, not a mass campaign. Ask them to describe their current persistence and correction workflow, what it costs them, and what evidence they would require before adopting a library.

Do not treat positive feedback, downloads, or demo attendance as revenue or product-market fit.

## Evaluation funnel

1. Qualified conversation.
2. Written use case and success criteria.
3. Offline technical evaluation with synthetic data.
4. Optional provider adapter evaluation.
5. Documented result and limitations.
6. Commercial discussion only after successful evaluation and rights review.

## Commercial model to validate

Potential models—not approved price commitments:

- paid integration assistance;
- support and maintenance;
- private deployment assistance;
- a separately defined commercial service where licensing and rights permit.

The current repository license is MIT for project-owned material, with third-party terms preserved. Review contributor rights and every included component before making exclusivity, ownership, or alternate-license promises.

## Release gates

Do not declare general availability until the following are evidenced:

- clean wheel and source-distribution build from a clean checkout;
- clean installation and tests against the installed artifact;
- persistence and correction across process restarts;
- documented concurrency and crash-recovery behavior;
- supported Python/OS matrix;
- threat model, data handling, backup, restore, deletion, and retention documentation;
- review of secrets/logging and tenant boundaries;
- third-party license and contributor-rights review;
- support and compatibility policy;
- at least one completed customer evaluation with measurable results.

## Operating safeguards

- Keep the repository private.
- Do not put secrets in source, docs, screenshots, logs, or demo artifacts.
- Do not make paid provider calls without explicit approval.
- Do not change the core architecture as part of marketing work.
- Do not publish a package or make legal/financial commitments until the appropriate authorization and review are complete.
