"""Page-preserving PDF entry point for the experimental document audit."""
import io
from .document_semantic_audit import analyze_document
from .evidence_extractors import EvidenceExtractionError


def pdf_pages(raw, *, max_bytes=10 * 1024 * 1024, max_pages=500,
              max_chars=2_000_000):
    if not isinstance(raw, bytes) or not raw:
        raise EvidenceExtractionError("source must be non-empty bytes")
    for value in (max_bytes, max_pages, max_chars):
        if type(value) is not int or value < 1:
            raise ValueError("limits must be positive integers")
    if len(raw) > max_bytes:
        raise EvidenceExtractionError("source exceeds byte limit")
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise EvidenceExtractionError("PDF extraction requires ingestion extra") from exc
    try:
        reader = PdfReader(io.BytesIO(raw), strict=True)
        if reader.is_encrypted:
            raise EvidenceExtractionError("encrypted PDF not accepted")
        if len(reader.pages) > max_pages:
            raise EvidenceExtractionError("PDF exceeds page limit")
        pages, total = [], 0
        for page in reader.pages:
            text = page.extract_text() or ""
            total += len(text)
            if total > max_chars:
                raise EvidenceExtractionError("PDF exceeds character limit")
            pages.append(text)
        return pages
    except EvidenceExtractionError:
        raise
    except Exception as exc:
        raise EvidenceExtractionError("PDF parsing failed") from exc


def analyze_pdf(raw, *, max_bytes=10 * 1024 * 1024, max_pages=500,
                max_chars=2_000_000, **analysis_options):
    pages = pdf_pages(raw, max_bytes=max_bytes, max_pages=max_pages, max_chars=max_chars)
    report = analyze_document(pages, **analysis_options)
    report["source_type"] = "application/pdf"
    report["pages_without_text"] = [i for i, p in enumerate(pages, 1) if not p.strip()]
    report["coverage_note"] = (
        "Text extraction only; images, diagrams, layout and scanned text are not analyzed. "
        "A page with text may still contain unprocessed visual content."
    )
    return report
