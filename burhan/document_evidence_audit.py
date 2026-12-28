"""Document audit integration with the existing evidence verifier.

The host supplies independently checked evidence, keyed by candidate claim ID.
Document text and citation markers never confer verified status. This adapter
does not retrieve sources or prove truth; the optional semantic checker judges
only the relation between a claim and a supplied quote.
"""
from .document_audit import audit_pages
from .verification import verify


def audit_with_evidence(pages, evidence_by_claim=None, *, semantic_checker=None,
                        max_claims=2000):
    """Audit all supplied pages; preserve missing evidence and lexical conflicts.

    Evidence must be supplied by a trusted host, not inferred from the document.
    IDs are local to this exact audit; callers must bind them to the source
    document before supplying evidence. No evidence is fetched automatically.
    """
    report = audit_pages(pages, max_claims=max_claims)
    supplied = {} if evidence_by_claim is None else evidence_by_claim
    if not isinstance(supplied, dict):
        raise TypeError("evidence_by_claim must be a dict")
    ids = {claim["id"] for claim in report["claims"]}
    if set(supplied) - ids:
        raise ValueError("evidence refers to unknown claim IDs")
    results = []
    for claim in report["claims"]:
        items = supplied.get(claim["id"], ())
        verdict = verify(claim["text"], items, semantic_checker=semantic_checker)
        results.append({"claim_id": claim["id"], "verification": verdict})
    report["claim_verifications"] = results
    report["evidence_status"] = "host_evidence_assessed" if supplied else "not_verified"
    report["verification_limitations"] = [
        "Evidence source authenticity must be checked independently by the host.",
        "A semantic verdict concerns the supplied quote, not objective truth.",
        "Candidate extraction and conflict detection remain heuristic.",
    ]
    return report
