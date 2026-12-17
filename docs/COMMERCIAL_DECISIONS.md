# SENTIENCE — Adopted Commercial and Product Decisions

**Decision date:** 2026-12-18  
**Status:** adopted direction; implementation remains subject to evidence and rights clearance.  
**Model:** open source + paid services.  
**Commercial readiness:** NOT CLEARED.

This record captures the project owner's selected recommendations. It is a product and operating direction, not a legal opinion, proof of ownership, launch authorization, or permission to transfer customer materials.

## 1. Licensing direction

- Keep the repository-root MIT license for project-owned materials within its actual scope.
- Adopt MIT as the intended future license for the Unity package, but only after file-level authorship, contributor/assignment, historical distribution, and relicensing authority are established and qualified legal review confirms the change is valid.
- Until those conditions are met, do not change the Unity package's current LICENSE, NOTICE, package metadata, or source headers. Its current package-level proprietary notice and historical Apache-2.0 grants remain an unresolved boundary.
- Preserve all rights already granted to prior recipients. A later commit cannot be treated as retroactively withdrawing those rights.
- Do not claim uniform repository-wide licensing or clear a customer transfer before the exact files and rights are reviewed.

## 2. Product architecture and packaging

- Keep NPC Brain and Universal Agent Brain under the SENTIENCE project identity.
- Maintain separate product documentation, claims, validation evidence, and distributable package boundaries. The repository may remain unified while the products are packaged independently.
- NPC Brain is the primary product and first distribution priority.
- Universal Agent Brain remains a development preview: middleware around a host-supplied model, not a foundation model.
- AL-MIZAN remains an evidence-assessment component, not a universal truth verifier.

## 3. Engine support claims

- Unity: primary official target. Record owner-reported Editor/Play Mode completion as owner-reported; do not represent it as independent validation. Built-player and target-platform qualification remain separate.
- Godot: recognize the existing integration and its documented 2D bridge scope; do not claim 3D support or release qualification until verified on named engine/platform versions.
- Unreal: source/community material only; no runtime support claim.

## 4. Services and commercial posture

The intended service catalogue comprises:
- Unity/game integration and onboarding.
- Custom observation/action adapters.
- Engineering, debugging, profiling, and customization.
- Maintenance and compatibility support.
- Technical consulting and developer training.
- Agent Brain model-provider/tool integration consulting.

These are future service categories, not a claim that a staffed operation is currently available.

- Price each engagement from its agreed scope, effort, risks, deliverables, and acceptance criteria; do not publish fixed rates yet.
- Any support is project-specific and defined in the agreement; do not claim a standing SLA.
- No checkout, payment collection, invoicing, public paid offer, or customer contract is established by this decision.
- No paid proprietary software release, exclusive license, or source-exclusion promise is authorized.

## 5. Release order

1. Prioritize an NPC Brain developer package after its specific release gates close.
2. Keep Agent Brain preview separate and clearly labelled.
3. Keep release v1.0.1 available only as a historical release pending archive and rights review; do not represent it as currently cleared for customer distribution.
4. Do not publish a new customer-ready or paid package until the exact package passes rights, dependency, provenance, clean-build, target-validation, and documentation gates.

## 6. Mandatory blockers

The following remain open until supported by evidence:
- Unity package chain-of-title, contributor rights, historical Apache-2.0 distributions, and legal confirmation of the intended future MIT grant.
- Provenance and licensing of bundled native binaries, including `libsentience_core.so`.
- Resolved SBOMs and license review for Python, native, Unity, and customer-specific deliverables.
- Exact source/archive inventory, checksums, reproducible builds, and target-platform installation tests.
- Operational readiness, including an appropriately authorized operator, legal/accounting review, secure customer handling, delivery capacity, and support boundaries.
- Evidence for every public product and compatibility claim.

Passing CI does not close legal, ownership, operational, or customer-transfer gates. No release, merge, or customer distribution is authorized merely by this decision record.
