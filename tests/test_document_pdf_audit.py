import unittest
try:
    from pypdf import PdfWriter
except ImportError:
    PdfWriter = None
from burhan.document_pdf_audit import analyze_pdf, pdf_pages
from burhan.evidence_extractors import EvidenceExtractionError
import io

@unittest.skipIf(PdfWriter is None, "optional pypdf dependency")
class DocumentPdfAuditTests(unittest.TestCase):
    def test_blank_pages_are_reported_not_claimed_understood(self):
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        writer.add_blank_page(width=100, height=100)
        out = io.BytesIO()
        writer.write(out)
        report = analyze_pdf(out.getvalue())
        self.assertEqual(report["pages_without_text"], [1, 2])
        self.assertEqual(report["semantic_status"], "unavailable")
        self.assertEqual(report["claims"], [])
        with self.assertRaises(EvidenceExtractionError):
            pdf_pages(out.getvalue(), max_pages=1)

if __name__ == "__main__":
    unittest.main()
