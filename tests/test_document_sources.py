import hashlib

import httpx
import pytest

from burhan.document_sources import HTTPDocumentSourceConnector
from burhan.evidence_sources import EvidenceSourceError


def connector(handler, max_bytes=1024):
    return HTTPDocumentSourceConnector(
        source_id="publisher", allowed_hosts=["docs.example"],
        headers={"Authorization": "Bearer secret"}, max_bytes=max_bytes,
        client_factory=lambda **kw: httpx.Client(transport=httpx.MockTransport(handler), **kw),
    )


@pytest.mark.parametrize("media,raw", [
    ("application/pdf", b"%PDF-1.4 sample"),
    ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", b"PK\\x03\\x04sample"),
])
def test_document_fetch(media, raw):
    url = "https://docs.example/report?token=secret"
    def handler(request):
        assert request.headers["authorization"] == "Bearer secret"
        return httpx.Response(200, headers={"content-type": media}, content=raw)
    result = connector(handler).fetch(url)
    assert result.raw_bytes == raw
    assert result.source["source_uri"] == "https://docs.example/report"
    assert result.source["source_event_id"] == "sha256:" + hashlib.sha256(url.encode() + b"\\0" + raw).hexdigest()
    assert "secret" not in repr(result.source)


@pytest.mark.parametrize("url", [
    "http://docs.example/a", "https://evil.example/a",
    "https://user:pass@docs.example/a", "https://127.0.0.1/a",
    "https://docs.example:444/a", "https://docs.example/a#fragment",
])
def test_reject_url_before_transport(url):
    def forbidden(request):
        pytest.fail("transport must not be called")
    with pytest.raises(EvidenceSourceError):
        connector(forbidden).fetch(url)


@pytest.mark.parametrize("status,media,raw,limit", [
    (302, "application/pdf", b"%PDF-1.4", 100),
    (200, "text/html", b"<html>", 100),
    (200, "application/pdf", b"not pdf", 100),
    (200, "application/pdf", b"%PDF-" + b"x" * 100, 10),
    (200, "application/pdf", b"", 100),
])
def test_reject_bad_response(status, media, raw, limit):
    c = connector(lambda request: httpx.Response(status, headers={"content-type": media}, content=raw), limit)
    with pytest.raises(EvidenceSourceError):
        c.fetch("https://docs.example/a")


def test_content_change_changes_event_identity():
    bodies = iter([b"%PDF-first", b"%PDF-second"])
    c = connector(lambda request: httpx.Response(200, headers={"content-type": "application/pdf"}, content=next(bodies)))
    a = c.fetch("https://docs.example/a")
    b = c.fetch("https://docs.example/a")
    assert a.source["source_event_id"] != b.source["source_event_id"]
