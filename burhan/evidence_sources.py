"""Allowlisted HTTPS JSON API source connector for host-controlled ingestion."""
from __future__ import annotations

import hashlib
import ipaddress
from dataclasses import dataclass
from typing import Any, Callable, Dict, Mapping, Optional
from urllib.parse import urlsplit, urlunsplit


class EvidenceSourceError(ValueError):
    """Raised when an external evidence source cannot be safely retrieved."""


@dataclass(frozen=True)
class EvidenceSourcePayload:
    raw_bytes: bytes
    source: Mapping[str, str]


class HTTPJSONSourceConnector:
    """Fetch JSON only from explicitly allowlisted HTTPS API hosts.

    Authentication headers and the HTTP client are host-injected. Redirects,
    URL credentials, non-HTTPS URLs, non-default ports, IP literals, and
    non-allowlisted hosts are rejected. The query string is never persisted in
    source provenance. Production hosts should also enforce network egress
    policy because DNS resolution and connection establishment are separate.
    """

    _FORBIDDEN_HEADERS = frozenset(("host", "content-length", "connection", "transfer-encoding"))

    def __init__(
        self,
        *,
        source_id: str,
        allowed_hosts: Any,
        headers: Optional[Mapping[str, str]] = None,
        timeout_seconds: float = 10.0,
        max_bytes: int = 5 * 1024 * 1024,
        client_factory: Optional[Callable[..., Any]] = None,
    ) -> None:
        if not isinstance(source_id, str) or not source_id.strip():
            raise ValueError("source_id is required")
        if isinstance(allowed_hosts, str):
            allowed_hosts = (allowed_hosts,)
        hosts = set()
        for host in allowed_hosts:
            if not isinstance(host, str) or not host.strip():
                raise ValueError("allowed_hosts must contain host names")
            normalized = host.strip().lower().rstrip(".")
            try:
                ipaddress.ip_address(normalized)
            except ValueError:
                pass
            else:
                raise ValueError("IP literals are not accepted in allowed_hosts")
            hosts.add(normalized)
        if not hosts:
            raise ValueError("at least one exact allowed API host is required")
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
            raise ValueError("max_bytes must be a positive integer")
        safe_headers: Dict[str, str] = {}
        for key, value in (headers or {}).items():
            if not isinstance(key, str) or not isinstance(value, str):
                raise ValueError("HTTP headers must be string pairs")
            if key.lower() in self._FORBIDDEN_HEADERS:
                raise ValueError("transport-controlled HTTP header is not permitted: " + key)
            safe_headers[key] = value
        self.source_id = source_id
        self.allowed_hosts = frozenset(hosts)
        self._headers = safe_headers
        self.timeout_seconds = float(timeout_seconds)
        self.max_bytes = max_bytes
        self._client_factory = client_factory

    def _validate_url(self, url: str):
        if not isinstance(url, str) or not url:
            raise EvidenceSourceError("API URL is required")
        try:
            parsed = urlsplit(url)
            host = (parsed.hostname or "").lower().rstrip(".")
            port = parsed.port
        except ValueError as exc:
            raise EvidenceSourceError("API URL is malformed") from exc
        if parsed.scheme.lower() != "https":
            raise EvidenceSourceError("API sources must use HTTPS")
        if parsed.username is not None or parsed.password is not None:
            raise EvidenceSourceError("credentials embedded in API URLs are not permitted")
        if parsed.fragment:
            raise EvidenceSourceError("API URL fragments are not permitted")
        if port not in (None, 443):
            raise EvidenceSourceError("only the default HTTPS port is permitted")
        try:
            ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            raise EvidenceSourceError("IP-literal API URLs are not permitted")
        if host not in self.allowed_hosts:
            raise EvidenceSourceError("API host is not in the exact allowlist")
        if not parsed.path.startswith("/"):
            raise EvidenceSourceError("API URL path is invalid")
        canonical_uri = urlunsplit(("https", host, parsed.path or "/", "", ""))
        return parsed, canonical_uri

    def fetch(self, url: str) -> EvidenceSourcePayload:
        parsed, canonical_uri = self._validate_url(url)
        try:
            import httpx
        except ImportError as exc:
            raise EvidenceSourceError("HTTP API retrieval requires the optional 'ingestion' dependencies") from exc

        factory = self._client_factory or httpx.Client
        try:
            with factory(
                timeout=self.timeout_seconds,
                follow_redirects=False,
                trust_env=False,
            ) as client:
                with client.stream("GET", url, headers=dict(self._headers)) as response:
                    if response.status_code != 200:
                        raise EvidenceSourceError("API returned HTTP status " + str(response.status_code))
                    response_host = (response.url.host or "").lower().rstrip(".")
                    if response_host not in self.allowed_hosts:
                        raise EvidenceSourceError("API response host escaped the configured allowlist")
                    content_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                    if content_type != "application/json" and not content_type.endswith("+json"):
                        raise EvidenceSourceError("API response must have a JSON media type")
                    declared = response.headers.get("content-length")
                    if declared is not None:
                        try:
                            declared_size = int(declared)
                        except ValueError as exc:
                            raise EvidenceSourceError("API Content-Length is invalid") from exc
                        if declared_size < 0:
                            raise EvidenceSourceError("API Content-Length is invalid")
                        if declared_size > self.max_bytes:
                            raise EvidenceSourceError("API response exceeds configured byte limit")
                    chunks = []
                    total = 0
                    for chunk in response.iter_bytes():
                        total += len(chunk)
                        if total > self.max_bytes:
                            raise EvidenceSourceError("API response exceeds configured byte limit")
                        chunks.append(chunk)
                    raw_bytes = b"".join(chunks)
        except EvidenceSourceError:
            raise
        except Exception as exc:
            raise EvidenceSourceError("HTTPS API retrieval failed") from exc
        if not raw_bytes:
            raise EvidenceSourceError("API returned an empty response body")
        event_digest = hashlib.sha256(canonical_uri.encode("utf-8") + b"\0" + raw_bytes).hexdigest()
        source = {
            "source_id": self.source_id,
            "source_event_id": "sha256:" + event_digest,
            "source_uri": canonical_uri,
            "media_type": "application/json",
        }
        return EvidenceSourcePayload(raw_bytes=raw_bytes, source=source)
