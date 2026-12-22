# BURHAN Design-Partner Evaluation

**Offer type:** Bounded technical evaluation  
**Product status:** Private technical preview  
**Data policy:** Synthetic or non-sensitive data only for the initial evaluation

## Intended participant

A developer or small team building a Python AI application that needs persistent memory across process restarts and explicit correction history.

## Evaluation objective

Determine whether BURHAN can meet one clearly defined memory workflow in the participant's application, without requiring a rewrite of the host application or a change of foundation model.

## Proposed evaluation scope

- One application.
- One logical agent identity.
- One configured local storage path.
- One host-provided model callable (offline fake model is acceptable for the first technical check).
- A small synthetic dataset.
- Assertions, explicit correction, recall, process restart, and audit snapshot review.

## Acceptance criteria to agree before the pilot

1. A remembered fact is retrievable after creating a fresh SDK instance with the same identity and storage path.
2. An explicit correction becomes the active value.
3. The superseded value remains visible when history is requested.
4. Untrusted input is not promoted through the SDK's canonical fact-writing API.
5. The participant can inspect the resulting audit snapshot.
6. Any failure, limitation, and manual step is recorded rather than hidden.

Provider switching is an optional separate test. It requires a provider-specific adapter and should be marked passed only after a real, repeatable integration test. No paid model API calls are required for the offline acceptance path.

## Exclusions

This evaluation does not certify security, provide encryption at rest, prove multi-tenant isolation, guarantee source authenticity, guarantee truth, or establish compatibility with every model provider. Do not use production secrets, payment data, health data, or other sensitive personal information.

## Commercial discussion

Pricing, support scope, service levels, deployment commitments, and any contract must be agreed separately after the evaluation and reviewed by an authorized adult and qualified professional where required. No revenue or customer commitment is implied by participation in an evaluation.
