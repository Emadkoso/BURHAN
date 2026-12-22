# BURHAN Private Pilot — Operator Checklist

**Purpose:** Run a bounded design-partner evaluation with a clear record. This checklist is not a contract, security approval, or production-readiness certificate.

## A. Before inviting a participant

- [ ] Confirm the participant is building or maintaining a Python AI application.
- [ ] Identify one concrete memory/persistence problem.
- [ ] Agree on one workflow and measurable acceptance criteria in writing.
- [ ] Confirm the evaluation uses synthetic or non-sensitive data.
- [ ] Confirm no production secrets or paid model API calls are needed for the offline path.
- [ ] Provide only the customer ZIP and public SDK interface documentation.
- [ ] Do not provide repository access, source archives, internal architecture notes, or credentials by default.
- [ ] Confirm the participant understands the product is a private technical preview.
- [ ] Obtain any required adult/organizational authorization before commitments, data processing, or commercial terms.

## B. Package identity

Record before delivery:

- Product: BURHAN Portable Memory SDK
- Version: 2.0.0
- Wheel: `burhan-2.0.0-py3-none-any.whl`
- Wheel SHA-256: `a2c85142cab3239a429cc9f2f71d0efecf157e551cab27cee1e1cc6b779ac4bf`
- Pilot ZIP: `BURHAN_Portable_Memory_SDK_2.0.0_PILOT.zip`
- Pilot ZIP SHA-256: `566986e721489987bb09e89f8c43302a218406704164a696c312a090847af65f`
- Reported test environment: Python 3.14
- Source revision: record the exact commit used to build the delivered artifact before making any further build.

These hashes identify the artifacts reported for this pilot package. Recompute hashes on the actual delivered files before distribution.

## C. Kickoff

- [ ] Explain the SDK's scope: persistent memory, explicit correction/history, provenance metadata, and host-supplied model callable.
- [ ] Explain the host application's responsibilities.
- [ ] Explain that provenance metadata does not prove source authenticity or factual truth.
- [ ] Explain current exclusions: no encryption-at-rest claim, security certification, tenant isolation, managed cloud, or universal provider compatibility.
- [ ] Agree who controls the test environment and who can access its storage and audit output.
- [ ] Agree retention and deletion of test data before the test begins.

## D. Run the acceptance workflow

- [ ] Install the supplied wheel in a clean virtual environment.
- [ ] Verify `from burhan import PortableMemorySDK`.
- [ ] Save a synthetic fact.
- [ ] Recreate the SDK instance with the same `agent_id` and `storage_path`.
- [ ] Retrieve the saved fact.
- [ ] Correct the fact explicitly.
- [ ] Verify the previous value remains in history when requested.
- [ ] Verify untrusted input is not promoted through the canonical fact-writing API.
- [ ] Generate and inspect an HTML audit snapshot.
- [ ] Record failures, warnings, manual workarounds, and environment details.

## E. Closeout

- [ ] Mark each criterion PASS, FAIL, BLOCKED, or NOT TESTED.
- [ ] Capture participant feedback and the actual workflow impact without inventing ROI.
- [ ] Record all defects and unresolved risks.
- [ ] Confirm test data has been retained or deleted according to the agreed plan.
- [ ] Do not describe the participant as a customer, reference, or endorser without permission.
- [ ] Discuss paid work only after scope, rights, pricing, support, and required authorization have been reviewed.

## F. Stop conditions

Stop the evaluation and preserve logs if:
- data appears across unrelated agent identities;
- a correction unexpectedly destroys required history;
- untrusted input is promoted contrary to the documented behavior;
- data is exposed to an unauthorized party;
- storage corruption or repeatable crash behavior occurs;
- the participant attempts to use sensitive production data before controls are reviewed.

Never ask a participant to send credentials, API keys, memory-store contents, or sensitive records through ordinary chat or email.
