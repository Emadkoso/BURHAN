import io
import zipfile
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from docx import Document

from burhan.evidence_extractors import EvidenceExtractionError, extract_text
from burhan.evidence_ingestion import EvidenceIngestionGateway
from burhan.evidence_sources import EvidenceSourceError, HTTPJSONSourceConnector
from burhan.evidence_store import SQLiteEvidenceStore
from burhan_warrant.evidence_attestation import HMACEvidenceRegistryVerifier


ISSUER = "source-connector-test"
KEY = b"connector-test-key"
JSON_BODY = b'{"status":"active","policy":"refund"}'


def make_pdf(text="Approved policy"):
    stream = ("BT /F1 12 Tf 20 100 Td (" + text + ") Tj ET").encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 144] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    data = b"%PDF-1.4\n"
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data += str(index).encode("ascii") + b" 0 obj\n" + obj + b"\nendobj\n"
    xref_offset = len(data)
    data += b"xref\n0 6\n0000000000 65535 f \n"
    for offset in offsets[1:]:
        data += ("%010d 00000 n \n" % offset).encode("ascii")
    data += b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n"
    data += str(xref_offset).encode("ascii") + b"\n%%EOF\n"
    return data


def make_docx():
    document = Document()
    document.add_paragraph("Approved policy is 14 days.")
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Region"
    table.rows[0].cells[1].text = "Jordan"
    output = io.BytesIO()
    document.save(output)
    return output.getvalue()


def test_extract_plain_text_and_canonical_json():
    assert extract_text(b"Hello evidence", "text/plain") == "Hello evidence"
    assert extract_text(JSON_BODY, "application/json") == '{"policy":"refund","status":"active"}'


def test_json_rejects_duplicate_keys_and_non_finite_numbers():
    with pytest.raises(EvidenceExtractionError, match="duplicate"):
        extract_text(b'{"status":"old","status":"active"}', "application/json")
    with pytest.raises(EvidenceExtractionError, match="non-finite"):
        extract_text(b'{"score":NaN}', "application/json")


def test_pdf_extraction_and_invalid_pdf_rejection():
    assert "Approved policy" in extract_text(make_pdf(), "application/pdf")
    with pytest.raises(EvidenceExtractionError, match="PDF parsing failed"):
        extract_text(b"not a pdf", "application/pdf")


def test_docx_extraction_and_archive_validation():
    extracted = extract_text(make_docx(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    assert "Approved policy is 14 days." in extracted
    assert "Region | Jordan" in extracted
    with pytest.raises(EvidenceExtractionError, match="package validation"):
        extract_text(b"not a zip package", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")


def test_extractor_enforces_byte_and_character_limits():
    with pytest.raises(EvidenceExtractionError, match="byte limit"):
        extract_text(b"12345", "text/plain", max_bytes=4)
    with pytest.raises(EvidenceExtractionError, match="character limit"):
        extract_text(b"12345", "text/plain", max_chars=4)


def make_connector(handler, *, max_bytes=1024):
    transport = httpx.MockTransport(handler)
    return HTTPJSONSourceConnector(
        source_id="publisher-api",
        allowed_hosts=["api.publisher.example"],
        headers={"Authorization": "Bearer test-secret"},
        max_bytes=max_bytes,
        client_factory=lambda **kwargs: httpx.Client(transport=transport, **kwargs),
    )


def test_api_connector_fetches_allowlisted_json_without_persisting_query_or_headers():
    def handler(request):
        assert request.headers["authorization"] == "Bearer test-secret"
        return httpx.Response(200, headers={"content-type": "application/json"}, content=JSON_BODY)

    connector = make_connector(handler)
    payload = connector.fetch("https://api.publisher.example/v1/policy?token=do-not-persist")
    assert payload.raw_bytes == JSON_BODY
    assert payload.source["source_id"] == "publisher-api"
    assert payload.source["media_type"] == "application/json"
    assert "token" not in payload.source["source_uri"]
    assert "test-secret" not in repr(dict(payload.source))
    assert payload.source["source_event_id"].startswith("sha256:")


def test_api_connector_rejects_non_allowlisted_http_and_embedded_credentials():
    connector = make_connector(lambda request: httpx.Response(200, json={"ok": True}))
    with pytest.raises(EvidenceSourceError, match="allowlist"):
        connector.fetch("https://evil.example/data")
    with pytest.raises(EvidenceSourceError, match="HTTPS"):
        connector.fetch("http://api.publisher.example/data")
    with pytest.raises(EvidenceSourceError, match="credentials"):
        connector.fetch("https://user:pass@api.publisher.example/data")
    with pytest.raises(EvidenceSourceError, match="IP-literal"):
        connector.fetch("https://127.0.0.1/data")


def test_api_connector_rejects_redirect_non_json_and_oversized_responses():
    redirect = make_connector(lambda request: httpx.Response(302, headers={"location": "https://evil.example"}))
    with pytest.raises(EvidenceSourceError, match="HTTP status 302"):
        redirect.fetch("https://api.publisher.example/data")

    non_json = make_connector(lambda request: httpx.Response(200, headers={"content-type": "text/html"}, content=b"<html/>"))
    with pytest.raises(EvidenceSourceError, match="JSON media type"):
        non_json.fetch("https://api.publisher.example/data")

    oversized = make_connector(lambda request: httpx.Response(200, headers={"content-type": "application/json"}, content=b"x" * 20), max_bytes=10)
    with pytest.raises(EvidenceSourceError, match="byte limit"):
        oversized.fetch("https://api.publisher.example/data")


def test_api_json_payload_flows_through_gateway_and_native_attestation(tmp_path):
    connector = make_connector(
        lambda request: httpx.Response(200, headers={"content-type": "application/json"}, content=JSON_BODY)
    )
    payload = connector.fetch("https://api.publisher.example/v1/policy?region=jo")
    store = SQLiteEvidenceStore(str(tmp_path / "sources.sqlite3"))
    gateway = EvidenceIngestionGateway(
        store=store,
        issuer_key_id=ISSUER,
        signing_key=KEY,
        source_authenticator=lambda source: {
            "authenticated": source["source_id"] == "publisher-api",
            "source_id": source["source_id"],
        },
        content_extractor=extract_text,
    )
    expiry = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat().replace("+00:00", "Z")
    result = gateway.ingest(
        payload.raw_bytes,
        evidence_id="api-evidence-1",
        premise_id="api-premise-1",
        source=payload.source,
        evidence_span='"status":"active"',
        scope=["refund-policy"],
        polarity="support",
        expires_at=expiry,
        context_binding={"policy_id": "refund-v1"},
    )
    record = store.get_many(["api-evidence-1"])[0]
    report = HMACEvidenceRegistryVerifier({ISSUER: KEY}).verify_request({
        "premises": [{
            "premise_id": record["premise_id"],
            "source_id": record["source_id"],
            "evidence_span": record["evidence_span"],
            "verified": True,
        }],
        "evidence_registry": [record],
        "decision": {"context_binding": {"policy_id": "refund-v1"}},
    })
    assert result["persisted"] is True
    assert report.valid is True
    assert report.verified_evidence_ids == ("api-evidence-1",)
    assert store.audit()["ingestion_event_count"] == 1


def test_api_connector_rejects_invalid_content_length():
    def handler(request):
        return httpx.Response(
            200,
            headers={"content-type": "application/json", "content-length": "not-a-number"},
            content=JSON_BODY,
        )
    with pytest.raises(EvidenceSourceError, match="Content-Length is invalid"):
        make_connector(handler).fetch("https://api.publisher.example/data")
