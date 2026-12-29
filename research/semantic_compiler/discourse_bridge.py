"""Bounded bridge from explicit discourse to scoped relation evidence.

Experimental: only the grammar accepted by resolve_discourse is supported.
The caller supplies a trusted premise role, scope and evidence ID. A resolved
statement is not independently verified. No inference from reports or questions.
"""
from .bounded_discourse import resolve_discourse, GENDER
from .typed_relations import RelationStore

def add_discourse(store, scope, text, evidence_id):
    if not isinstance(store, RelationStore):
        raise TypeError("RelationStore required")
    if not scope or not evidence_id:
        raise ValueError("scope and evidence_id required")
    r = resolve_discourse(text)
    if r is None:
        return False
    # RelationStore currently supports masculine 'يحب' only. Do not
    # silently change grammatical gender or invent a new predicate.
    if GENDER[r.subject] != "m":
        return False
    sentence = r.subject + (" لا يحب " if r.negated else " يحب ") + r.object
    return store.add(scope, sentence, evidence_id)
