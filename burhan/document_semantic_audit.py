"""Optional semantic analysis over document pages using the existing BURHAN engines.

A host parser is required for semantic interpretation. Without one the engine
abstains. Frame relations are model proposals, not verified facts. Chunking is
bounded and preserves page-local offsets; cross-chunk context is not guaranteed.
"""
from .document_evidence_audit import audit_with_evidence
from .semantic_understanding import UniversalSemanticUnderstanding
from .semantic_reasoning import SemanticReasoner


def analyze_document(pages, *, parser=None, reasoner=None, language_hint=None,
                     chunk_chars=6000, max_chunks=500, max_claims=2000,
                     evidence_by_claim=None, semantic_checker=None):
    if type(chunk_chars) is not int or not 1 <= chunk_chars <= 12000:
        raise ValueError("chunk_chars must be between 1 and 12000")
    if type(max_chunks) is not int or max_chunks < 1:
        raise ValueError("max_chunks must be positive")
    report = audit_with_evidence(pages, evidence_by_claim=evidence_by_claim,
                                 semantic_checker=semantic_checker, max_claims=max_claims)
    # Preflight the limit: never return a silently truncated document.
    chunks = []
    for page, text in enumerate(pages, 1):
        for start in range(0, len(text), chunk_chars):
            part = text[start:start + chunk_chars]
            if part.strip():
                chunks.append((page, start, part))
                if len(chunks) > max_chunks:
                    raise ValueError("document exceeds max_chunks")
    engine = UniversalSemanticUnderstanding(parser=parser)
    frames = []
    for page, start, part in chunks:
        provenance = {"frame_id": "page:%d:offset:%d" % (page, start),
                      "page": page, "start": start, "end": start + len(part)}
        frame = engine.understand(part, language_hint=language_hint,
                                  provenance=provenance)
        frames.append(frame)
    reasoning = (reasoner or SemanticReasoner()).reason(frames)
    report["semantic_frames"] = [f.to_dict() for f in frames]
    report["semantic_reasoning"] = reasoning
    report["semantic_status"] = ("unavailable" if parser is None else
        "partial" if any(f.status != "parsed" for f in frames) else "proposed")
    report["semantic_limitations"] = [
        "Parser output is a proposal, not independently verified evidence.",
        "Chunk boundaries may lose context and split sentences.",
        "Semantic conflicts depend on aligned entity labels, predicates and temporal scope.",
        "No external source retrieval or truth verification is performed.",
    ]
    return report
