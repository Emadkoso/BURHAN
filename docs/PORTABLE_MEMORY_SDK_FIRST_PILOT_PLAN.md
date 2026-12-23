# BURHAN Portable Memory SDK — First Pilot Plan

**Status:** Internal execution plan; not a customer commitment.  
**Goal:** validate one paid integration-service use case before pursuing investment or a hosted product.

## 1. Pilot offer

**Working name:** Persistent Agent Memory Integration Pilot

**Customer profile:** a developer or small team that already has an AI agent and needs user-confirmed facts to persist across process restarts and model-provider changes.

**Customer outcome:** a working, locally operated proof of concept showing that one agent can:
- store a small set of user-confirmed structured facts;
- retrieve the active fact with source/evidence metadata;
- apply an explicit correction while preserving the previous value;
- reject untrusted text as authority to overwrite canonical memory;
- restart and continue using the same memory file;
- switch the supplied model callable without changing the agent identity or memory file.

## 2. Strict scope

Included:
- One agent identity.
- One local persistence location.
- One existing customer application integration point.
- One model callable supplied by the customer.
- Synthetic or customer-approved non-sensitive test records.
- A repeatable acceptance script and a short results report.
- A handover explaining the trust boundary and known limitations.

Excluded:
- Hosted multi-tenant memory service.
- Shared concurrent writes from multiple processes.
- Autonomous memory writes without host authorization.
- Remote MCP deployment or production infrastructure management.
- Regulated or safety-critical workloads.
- Claims of independent truth verification or comprehensive prompt-injection resistance.
- Custom changes to BURHAN core or changes to the repository's main branch.

## 3. Acceptance criteria

The pilot is successful only if the customer can reproduce all of the following in their own environment:

| Scenario | Pass condition |
|---|---|
| Initial write | User-confirmed fact is persisted |
| Process restart | Same active fact is recalled after reconstruction |
| Provider swap | New model callable reads the same fact using the same agent identity and storage path |
| Explicit correction | New value becomes active; prior value remains marked superseded |
| Unconfirmed conflict | Existing active value is not silently overwritten |
| Untrusted input | Supplied untrusted text is not promoted to a canonical fact |
| Audit | Evidence/provenance metadata is inspectable |
| Failure reporting | Unsupported cases and errors are recorded, not hidden |

Use deterministic mock models for the SDK acceptance checks. If a customer wants a live provider test, the customer supplies and authorizes the provider account and budget; no paid API call is implied by this plan.

## 4. Delivery sequence

1. Discovery: map the customer's existing agent, persistence boundary, model adapter, and data sensitivity.
2. Fit check: verify that the requested use case is within the current SDK's documented capabilities.
3. Rights/security check: confirm the exact code, configuration, data, and documentation that would be handled or transferred.
4. Integration: connect the SDK facade without modifying BURHAN core.
5. Acceptance: run the scenarios above in a clean environment and preserve logs/results.
6. Handover: deliver integration notes, limitations, and reproducible acceptance instructions.

Stop before integration if the use case requires multi-tenancy, concurrent writers, regulated data, a core change, or a rights grant that has not been cleared.

## 5. Commercial validation

Do not quote a universal price before understanding integration effort, support burden, data sensitivity, and the exact deliverable. Estimate the work from a written scope, then have an appropriately authorized operator review and approve any proposal, contract, payment, tax, and legal obligations.

The first commercial milestone is not a large enterprise contract. It is one narrowly scoped, paid integration engagement with:
- a named business problem;
- an authorized customer contact;
- a written acceptance test;
- a documented delivery boundary;
- permission to publish only the specific anonymized results the customer approves.

No customer, revenue, or purchase intent is claimed by this plan.

## 6. Customer discovery questions

Ask only what is needed to determine fit:

1. What facts must the agent remember between sessions?
2. What happens today when the agent or model provider is changed?
3. Which facts can only be written after explicit user confirmation?
4. Must the customer keep memory local, or is an existing database required?
5. What would count as a successful, observable result after one week?
6. Which data must never enter the pilot?

Do not request secrets, API keys, production personal data, or confidential customer records during initial discovery.

## 7. Proof package

Prepare these items before offering the pilot externally:

- A clean-install script and offline acceptance suite.
- A small synthetic dataset with expected outcomes.
- A sample audit output using synthetic facts.
- A short demo recording with no secrets or personal data.
- A one-page architecture diagram showing model/provider independence and host-owned authorization.
- A limitation sheet that includes Issue #254 and the current rights-audit status.
- A version and checksum manifest for the exact tested source snapshot.

## 8. Go / no-go gates

**Go** only when the pilot fits the current implementation, the customer can use synthetic or approved low-risk data, the acceptance suite passes, and the rights basis for the exact service/deliverable is clear.

**No-go** if success depends on a claim the SDK cannot support, a required core change without explicit approval, unreviewed licensing, unsafe data handling, or a production guarantee that has not been demonstrated.

## 9. First 30-day validation targets

These are internal targets, not forecasts or commitments:

- Complete the clean-install offline acceptance suite.
- Prepare a synthetic end-to-end demonstration.
- Conduct a small number of problem-discovery conversations with agent developers.
- Record objections and integration requirements.
- Secure one explicitly authorized pilot only if a real fit and a lawful operating arrangement are established.

The target is evidence of customer demand and repeatable delivery, not vanity metrics or an unsupported valuation.
