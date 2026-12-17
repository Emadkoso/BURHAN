# SENTIENCE Service Intake Checklist

**Purpose:** technical qualification before estimating a possible integration or engineering engagement.  
**Status:** planning template only; not an offer, contract, or confirmation of service availability.

## 1. Customer and project context

- Customer organization and authorized technical contact:
- Project type and current development stage:
- Engine and exact version:
- Target platform(s) and architecture:
- Build environment and CI setup:
- Relevant source-control/reproduction access:
- Confidentiality or data-handling constraints:

Do not request credentials, private signing keys, production secrets, or unnecessary personal data through an intake form. Use an approved secure channel for any access that is genuinely required.

## 2. NPC Brain technical fit

- Is the project a new NPC prototype or an existing NPC controller integration?
- Which NPC archetype and gameplay scenario are in scope?
- What observations can the host game provide on each decision tick?
- What actions may be proposed, and which game subsystem validates and executes them?
- How are action acceptance, rejection, cancellation, completion, interruption, and failure reported?
- What navigation, physics, animation, combat, or inventory systems remain authoritative?
- What are the expected NPC count, decision frequency, and performance budget?
- Which target platform has a verified compatible native runtime?

Do not assume the starter keyword-based Brain API provides general natural-language understanding. Do not promise that SENTIENCE replaces behavior trees, GOAP, navigation, physics, animation, or action-authority systems.

## 3. Agent Brain fit (only if requested)

- Which host model/provider and exact model identifier will be used?
- Which tools are available and which require human approval?
- What memory persistence and data-retention requirements apply?
- What happens when the provider, network, tool, or memory store fails?
- What evaluation tasks and acceptance thresholds will be agreed?
- What latency, token, and cost budgets apply?

Agent Brain is middleware around a host-supplied model; it is not a foundation model. Do not promise model-independent quality improvements without evaluation on the customer's task set.

## 4. Success criteria

Define measurable acceptance criteria before estimating:
- Successful import/build in the named environment.
- Reproducible test scenario and expected outcomes.
- Decision correctness and action-feedback behavior.
- p50/p95 decision latency under a declared workload.
- CPU and memory measurement method.
- Error, timeout, cancellation, and recovery behavior.
- Handover documentation and known limitations.

## 5. Rights and delivery screening

Before access, modification, or transfer:
- Identify who owns the customer's code, assets, and test data.
- Identify the exact SENTIENCE files, binaries, and dependencies that might be included.
- Review applicable licenses and third-party notices.
- Verify native binary provenance and target compatibility.
- Decide whether deliverables are advice, patches, source, binaries, or documentation.
- Obtain qualified legal review for confidentiality, IP, liability, and data terms.

The repository's Unity package currently has a separate proprietary notice whose relationship to root MIT and historical grants is unresolved. Do not promise to transfer or sublicense that package until the exact rights position is reviewed.

## 6. Go / no-go

Proceed to a written scope estimate only when:
- Technical fit and target platform are understood.
- A reproducible acceptance test can be defined.
- Required access is proportionate and can be handled securely.
- Deliverable rights and third-party terms can be established.
- An adult legally authorized operator can handle any contract, payment, invoicing, tax, and customer obligations.

Otherwise, defer or decline the request without promising a delivery date.
