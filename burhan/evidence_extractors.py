"""Bounded, dependency-optional extractors for evidence source bytes."""
from __future__ import annotations

import io
import json
import zipfile
from typing import Any


class EvidenceExtractionError(ValueError):
    """Raised when source bytes cannot be safely converted to evidence text."""


def _check_input(raw_bytes: bytes, max_bytes: int) -> None:
    if not isinstance(raw_bytes, bytes) or not raw_bytes:
        raise EvidenceExtractionError("source must be non-empty bytes")
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
        raise ValueError("max_bytes must be a positive integer")
    if len(raw_bytes) > max_bytes:
        raise EvidenceExtractionError("source exceeds configured byte limit")


def extract_text(raw_bytes: bytes, media_type: str, *, max_bytes: int = 10 * 1024 * 1024,
                 max_chars: int = 2_000_000) -> str:
    """Extract UTF-8 text, canonical JSON, PDF text, or DOCX text.

    PDF and DOCX dependencies are imported lazily and are installed through
    the optional `ingestion` extra. Parsers run in-process; hosts processing
    hostile documents should additionally isolate parsing at the OS level.
    """
    _check_input(raw_bytes, max_bytes)
    if isinstance(max_chars, bool) or not isinstance(max_chars, int) or max_chars < 1:
        raise ValueError("max_chars must be a positive integer")
    if not isinstance(media_type, str):
        raise EvidenceExtractionError("media_type must be a string")
    normalized = media_type.split(";", 1)[0].strip().lower()

    if normalized in ("text/plain", "text/markdown", "text/csv", "text/html", "text/xml"):
        try:
            value = raw_bytes.decode("utf-8-sig", errors="strict")
        except UnicodeDecodeError as exc:
            raise EvidenceExtractionError("text source is not valid UTF-8") from exc
    elif normalized == "application/json" or normalized.endswith("+json"):
        def reject_duplicates(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise EvidenceExtractionError("JSON source contains duplicate object keys")
                result[key] = value
            return result

        try:
            parsed = json.loads(
                raw_bytes.decode("utf-8-sig", errors="strict"),
                object_pairs_hook=reject_duplicates,
                parse_constant=lambda value: (_ for _ in ()).throw(
                    EvidenceExtractionError("JSON source contains a non-finite number")
                ),
            )
            value = json.dumps(parsed, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        except EvidenceExtractionError:
            raise
        except (UnicodeDecodeError, ValueError, TypeError) as exc:
            raise EvidenceExtractionError("JSON source is invalid or not UTF-8") from exc
    elif normalized == "application/pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise EvidenceExtractionError("PDF extraction requires the optional 'ingestion' dependencies") from exc
        try:
            reader = PdfReader(io.BytesIO(raw_bytes), strict=True)
            if reader.is_encrypted:
                raise EvidenceExtractionError("encrypted PDF documents are not accepted")
            if len(reader.pages) > 500:
                raise EvidenceExtractionError("PDF exceeds the 500-page extraction limit")
            chunks = []
            total = 0
            for page in reader.pages:
                page_text = page.extract_text() or ""
                total += len(page_text)
                if total > max_chars:
                    raise EvidenceExtractionError("extracted PDF text exceeds configured character limit")
                chunks.append(page_text)
            value = "\n".join(chunks).strip()
        except EvidenceExtractionError:
            raise
        except Exception as exc:
            raise EvidenceExtractionError("PDF parsing failed") from exc
        if not value:
            raise EvidenceExtractionError("PDF contains no extractable text")
    elif normalized == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        try:
            with zipfile.ZipFile(io.BytesIO(raw_bytes)) as archive:
                infos = archive.infolist()
                if len(infos) > 1000:
                    raise EvidenceExtractionError("DOCX archive contains too many entries")
                expanded = sum(info.file_size for info in infos)
                if expanded > 50 * 1024 * 1024:
                    raise EvidenceExtractionError("DOCX expanded size exceeds 50 MiB")
                if any(info.file_size > 0 and info.file_size / max(info.compress_size, 1) > 200 for info in infos):
                    raise EvidenceExtractionError("DOCX compression ratio exceeds safety limit")
                names = set(archive.namelist())
                if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                    raise EvidenceExtractionError("DOCX package is missing required Word parts")
            from docx import Document
        except EvidenceExtractionError:
            raise
        except ImportError as exc:
            raise EvidenceExtractionError("DOCX extraction requires the optional 'ingestion' dependencies") from exc
        except Exception as exc:
            raise EvidenceExtractionError("DOCX package validation failed") from exc
        try:
            document = Document(io.BytesIO(raw_bytes))
            chunks = [paragraph.text for paragraph in document.paragraphs if paragraph.text]
            for table in document.tables:
                for row in table.rows:
                    chunks.append(" | ".join(cell.text for cell in row.cells))
            value = "\n".join(chunks).strip()
        except Exception as exc:
            raise EvidenceExtractionError("DOCX parsing failed") from exc
        if not value:
            raise EvidenceExtractionError("DOCX contains no extractable text")
    else:
        raise EvidenceExtractionError("unsupported evidence media type: " + normalized)

    if len(value) > max_chars:
        raise EvidenceExtractionError("extracted text exceeds configured character limit")
    return value
