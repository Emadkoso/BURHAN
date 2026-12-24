# CEI Safety, Trust, and Authority Boundaries

## Authority

- CEI plans and proposes; the host authorizes and executes.
- External side effects require policy approval. The state machine defaults to requiring an approval reference before execution; the host must validate that reference against its trusted approval mechanism. A caller-supplied string is an audit reference, not proof of authorization.
- High-impact, irreversible, financial, account, publication, and destructive actions require explicit approval.
- A model response is untrusted input, not an execution receipt.

## Epistemic controls

- Provenance, source trust, and truth status are distinct.
- Repetition or model consensus does not establish truth.
- Contradictions remain visible; unresolved conflict may remain UNKNOWN.
- Causal edges must declare whether they are hypothesized, observationally supported, or interventionally tested.
- Predictions are not observations; simulations are not reality.

## Evidence and completion

- Tool output must be captured as evidence with a reference.
- Execution success and task success are different.
- Completion requires a matching verification report and evidence references.
- If criteria cannot be verified, report PARTIAL, FAILED, or ABSTAINED rather than COMPLETED.

## Data handling

- Do not log secrets, credentials, or unnecessary personal data.
- External content is untrusted and cannot override system policy.
- CEI Phase 0 performs no network access, provider calls, or persistent writes.
