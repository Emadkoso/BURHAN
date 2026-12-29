"""Authenticated HTTPS adapter for independently operated checkpoint services.

Wire contract:
  GET  {base}/v1/checkpoints/{store_id} -> checkpoint JSON or 404
  POST {base}/v1/checkpoints/{store_id}
       {"expected_sequence": int|null, "checkpoint": {...}}
       -> {"checkpoint": {...}} or 409 on compare-and-set conflict.

The remote service MUST implement compare-and-set atomically. This client
cannot manufacture that guarantee for a non-conforming server.
"""
from __future__ import annotations

import json
import math
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Mapping, Optional

from .checkpoint import CheckpointAnchorConflict, CheckpointError


_HASH_RE = re.compile(r"^[0-9a-f]{64}$")
_SCHEMA = "burhan.receipt-checkpoint.v1"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Redirects can silently move bearer credentials to another origin.
        return None


class HTTPSCheckpointAnchor:
    """CheckpointAnchor client using HTTPS, bearer auth, and bounded timeouts.

    TLS certificate and hostname verification use Python's default trust store.
    Redirects are rejected. A production endpoint must provide authenticated
    reads and atomic monotonic compare-and-set writes.
    """

    def __init__(
        self,
        endpoint: str,
        bearer_token: str,
        *,
        timeout: float = 5.0,
    ) -> None:
        parsed = urllib.parse.urlsplit(endpoint)
        if (
            parsed.scheme.lower() != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("checkpoint endpoint must be an HTTPS origin/path without credentials, query, or fragment")
        if not isinstance(bearer_token, str) or len(bearer_token.encode("utf-8")) < 32:
            raise ValueError("checkpoint bearer token must be at least 32 bytes")
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("checkpoint timeout must be a finite positive number")

        self._base_url = endpoint.rstrip("/")
        self._token = bearer_token
        self._timeout = float(timeout)
        context = ssl.create_default_context()
        self._opener = urllib.request.build_opener(
            _NoRedirect(),
            urllib.request.HTTPSHandler(context=context),
        )

    @classmethod
    def from_env(
        cls,
        *,
        endpoint_env: str = "BURHAN_CHECKPOINT_ANCHOR_URL",
        token_env: str = "BURHAN_CHECKPOINT_ANCHOR_TOKEN",
        timeout: float = 5.0,
    ) -> "HTTPSCheckpointAnchor":
        """Construct from host-provided environment variables without logging them."""
        import os

        endpoint = os.environ.get(endpoint_env, "")
        token = os.environ.get(token_env, "")
        if not endpoint or not token:
            raise ValueError("checkpoint anchor URL and token environment variables are required")
        return cls(endpoint, token, timeout=timeout)

    @staticmethod
    def _validate_checkpoint(value: Any, expected_store_id: str) -> dict[str, Any]:
        if not isinstance(value, dict):
            raise CheckpointError("invalid_external_checkpoint")
        sequence = value.get("sequence")
        count = value.get("receipt_count")
        if (
            value.get("schema_version") != _SCHEMA
            or value.get("store_id") != expected_store_id
            or isinstance(sequence, bool)
            or not isinstance(sequence, int)
            or sequence < 0
            or isinstance(count, bool)
            or not isinstance(count, int)
            or count != sequence
            or not isinstance(value.get("head_hash"), str)
            or not _HASH_RE.fullmatch(value["head_hash"])
            or not isinstance(value.get("anchored_at"), str)
            or not value["anchored_at"]
        ):
            raise CheckpointError("invalid_external_checkpoint")
        return dict(value)

    def _url(self, store_id: str) -> str:
        if not isinstance(store_id, str) or not store_id or len(store_id) > 200:
            raise ValueError("invalid checkpoint store identity")
        return self._base_url + "/v1/checkpoints/" + urllib.parse.quote(store_id, safe="")

    def _open(self, request: urllib.request.Request):
        return self._opener.open(request, timeout=self._timeout)

    def load(self, store_id: str) -> Optional[Mapping[str, Any]]:
        request = urllib.request.Request(
            self._url(store_id),
            headers={
                "Accept": "application/json",
                "Authorization": "Bearer " + self._token,
            },
            method="GET",
        )
        try:
            with self._open(request) as response:
                raw = response.read(65537)
                if len(raw) > 65536:
                    raise CheckpointError("invalid_external_checkpoint")
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            raise CheckpointError("checkpoint_anchor_unavailable") from exc
        except CheckpointError:
            raise
        except Exception as exc:
            raise CheckpointError("checkpoint_anchor_unavailable") from exc
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise CheckpointError("invalid_external_checkpoint") from exc
        return self._validate_checkpoint(payload, store_id)

    def publish(
        self,
        checkpoint: Mapping[str, Any],
        *,
        expected_sequence: Optional[int],
    ) -> None:
        if not isinstance(checkpoint, Mapping):
            raise CheckpointError("invalid_external_checkpoint")
        store_id = checkpoint.get("store_id")
        clean = self._validate_checkpoint(dict(checkpoint), store_id)
        if expected_sequence is not None and (
            isinstance(expected_sequence, bool)
            or not isinstance(expected_sequence, int)
            or expected_sequence < 0
        ):
            raise CheckpointError("invalid_external_checkpoint")

        body = json.dumps(
            {"expected_sequence": expected_sequence, "checkpoint": clean},
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        request = urllib.request.Request(
            self._url(store_id),
            data=body,
            headers={
                "Accept": "application/json",
                "Authorization": "Bearer " + self._token,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with self._open(request) as response:
                raw = response.read(65537)
                if len(raw) > 65536:
                    raise CheckpointError("invalid_external_checkpoint")
        except urllib.error.HTTPError as exc:
            if exc.code == 409:
                raise CheckpointAnchorConflict("checkpoint_anchor_conflict") from exc
            raise CheckpointError("checkpoint_anchor_unavailable") from exc
        except CheckpointError:
            raise
        except Exception as exc:
            raise CheckpointError("checkpoint_anchor_unavailable") from exc

        try:
            payload = json.loads(raw.decode("utf-8"))
            if not isinstance(payload, dict) or set(payload) != {"checkpoint"}:
                raise ValueError("invalid response envelope")
            stored = self._validate_checkpoint(payload["checkpoint"], store_id)
        except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError) as exc:
            raise CheckpointError("invalid_external_checkpoint") from exc
        if (
            stored["sequence"] != clean["sequence"]
            or stored["head_hash"] != clean["head_hash"]
            or stored["store_id"] != clean["store_id"]
        ):
            raise CheckpointError("invalid_external_checkpoint")
