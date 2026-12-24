"""Policy-bounded adapters for BURHAN memory and signed KAE evidence."""

from __future__ import annotations

from hashlib import sha256
import os
from pathlib import Path
import tempfile
import threading
from typing import Any, Dict, Mapping, Optional, Union

from burhan import PortableMemorySDK
from burhan.kae_evidence_kernel import EpistemicState, KnowledgeAccountabilityKernel, Polarity
from burhan.runtime_invariants import PolicyProvider, PolicyProviderError, authorize_disclosure
from burhan_mcp.local_evidence_verifier import TrustedIssuerStore, verify_signed_manifest


class MemoryService:
    """Expose BURHAN memory and a separate persistent KAE evidence ledger.

    Only a signed manifest checked against host-configured public keys can set
    KAE verification flags. MCP callers cannot provide trust flags, lineage, or
    trusted keys. With an empty trust store, evidence remains UNKNOWN.
    """

    def __init__(
        self,
        sdk: PortableMemorySDK,
        *,
        allow_writes: bool = False,
        kae_storage_path: Optional[str] = None,
        trusted_public_keys: Optional[Union[Mapping[str, Union[str, bytes]], TrustedIssuerStore]] = None,
        trusted_keys_storage_path: Optional[str] = None,
        policy_provider: Optional[PolicyProvider] = None,
        disclosure_recipient: str = "mcp_client",
    ) -> None:
        self.sdk = sdk
        self.allow_writes = bool(allow_writes)
        self.trusted_public_keys = trusted_public_keys or {}
        self.trusted_keys_storage_path = Path(trusted_keys_storage_path).expanduser() if trusted_keys_storage_path else None
        self._backup_lock = threading.RLock()
        # Policy is supplied by the host, never by MCP/model request data.
        self.policy_provider = policy_provider
        if not isinstance(disclosure_recipient, str) or not disclosure_recipient.strip():
            raise ValueError("disclosure_recipient must be non-empty host configuration")
        self.disclosure_recipient = disclosure_recipient.strip()
        self.kae_storage_path = Path(kae_storage_path).expanduser() if kae_storage_path else None
        self._kae_lock = threading.RLock()
        self.kae = self._load_kae()

    def disclose(self, payload: Mapping[str, Any], *, purpose: str) -> Dict[str, Any]:
        """Apply host-owned, purpose-bound field disclosure to an MCP response."""
        try:
            return authorize_disclosure(
                self.policy_provider,
                purpose=purpose,
                recipient=self.disclosure_recipient,
                payload=payload,
            )
        except PolicyProviderError:
            raise
        except Exception as exc:
            raise PolicyProviderError("disclosure denied: enforcement failed") from exc

    def backup_snapshot_files(self) -> Dict[str, bytes]:
        """Capture a write-serialized snapshot for encrypted off-host backup."""
        with self._backup_lock, self._kae_lock:
            memory_path = Path(self.sdk.storage_path).expanduser() if self.sdk.storage_path else None
            if memory_path is None or self.kae_storage_path is None or self.trusted_keys_storage_path is None:
                raise RuntimeError("all three recovery paths must be configured")
            if not memory_path.is_file():
                raise FileNotFoundError("BURHAN memory snapshot is missing")
            if self.trusted_keys_storage_path.exists():
                trusted_keys = self.trusted_keys_storage_path.read_bytes()
            else:
                trusted_keys = b"{}"
            # Serialize the live, integrity-checked KAE state while writes are paused.
            if not self.kae.verify_ledger():
                raise ValueError("KAE ledger integrity verification failed during backup")
            return {
                "memory.json": memory_path.read_bytes(),
                "kae-ledger.json": self.kae.to_json().encode("utf-8"),
                "trusted-keys.json": trusted_keys,
            }

    def _load_kae(self) -> KnowledgeAccountabilityKernel:
        if self.kae_storage_path is None or not self.kae_storage_path.exists():
            return KnowledgeAccountabilityKernel()
        ledger = KnowledgeAccountabilityKernel.from_json(
            self.kae_storage_path.read_text(encoding="utf-8")
        )
        if not ledger.verify_ledger():
            raise ValueError("KAE ledger integrity verification failed")
        return ledger

    def _persist_kae(self) -> None:
        if self.kae_storage_path is None:
            return
        path = self.kae_storage_path
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(self.kae.to_json())
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
            # Persist the directory entry as well as the file contents where supported.
            try:
                directory_fd = os.open(str(path.parent), os.O_RDONLY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
            except OSError:
                # Some platforms/filesystems do not support directory fsync.
                pass
        except Exception:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
            raise

    def _require_writes(self) -> None:
        if not self.allow_writes:
            raise PermissionError(
                "BURHAN writes are disabled. Set BURHAN_MCP_ALLOW_WRITES=true "
                "after reviewing the write policy."
            )

    def remember(self, entity: str, slot: str, value: Any) -> Dict[str, Any]:
        self._require_writes()
        with self._backup_lock:
            return self.sdk.remember(
                entity, slot, value, source="user_input", confidence=0.9,
                evidence_level="user_reported", update=False,
            )

    def correct(self, entity: str, slot: str, value: Any) -> Dict[str, Any]:
        self._require_writes()
        with self._backup_lock:
            return self.sdk.remember(
                entity, slot, value, source="user_input", confidence=0.9,
                evidence_level="user_reported", update=True,
            )

    def recall(self, entity: Optional[str] = None, slot: Optional[str] = None,
               include_history: bool = False) -> Dict[str, Any]:
        return self.sdk.recall(entity=entity, slot=slot, include_history=include_history)

    def history(self, entity: str, slot: str) -> Dict[str, Any]:
        return self.sdk.recall(entity, slot, include_history=True)

    def assess(self, entity: Optional[str] = None, slot: Optional[str] = None) -> Dict[str, Any]:
        result = self.sdk.recall(entity=entity, slot=slot, include_history=True)
        return {
            "agent_id": result["agent_id"],
            "memory_hits": result["memory_hits"],
            "all_accepted_by_al_mizan": (
                bool(result["facts"])
                and all(item.get("mizan_accept") is True for item in result["facts"])
            ),
            "facts": [
                {
                    "entity": item.get("entity"), "slot": item.get("slot"),
                    "value": item.get("value"), "status": item.get("status"),
                    "mizan_accept": item.get("mizan_accept"),
                    "mizan_reason": item.get("mizan_reason"),
                    "evidence_id": item.get("evidence_id"),
                    "evidence": item.get("evidence", []),
                }
                for item in result["facts"]
            ],
            "scope_note": (
                "Reports BURHAN's AL-MIZAN assessment for stored facts; "
                "it does not independently authenticate external sources."
            ),
        }

    def ingest_untrusted(self, text: str, source: str = "mcp_untrusted_input") -> Dict[str, Any]:
        return self.sdk.ingest_untrusted(text, source=source)

    def compact_context(self, query: Optional[str] = None, max_chars: int = 4000) -> Dict[str, Any]:
        return self.sdk.compact_context(max_chars=max_chars, query=query)

    def audit_html(self) -> Dict[str, str]:
        return {"content_type": "text/html", "html": self.sdk.audit_snapshot_html()}

    def kae_add_signed_evidence(
        self, manifest: Mapping[str, Any], evidence_text: str,
    ) -> Dict[str, Any]:
        """Verify a signed manifest and append its metadata as one durable operation.

        The in-process lock serializes KAE reads/writes. If persistence fails,
        restore the in-memory kernel to its pre-call event history so callers
        never observe an admission that was not durably recorded.
        """
        self._require_writes()
        if not isinstance(evidence_text, str) or not evidence_text.strip():
            raise ValueError("evidence_text must be a non-empty string")

        verification = verify_signed_manifest(
            manifest, evidence_text, self.trusted_public_keys,
        )
        with self._backup_lock, self._kae_lock:
            if not verification.valid:
                # Rejected submissions must not reserve a caller-chosen evidence ID.
                # Otherwise an untrusted request could poison the ID before the
                # legitimate signed evidence arrives.
                return {
                    "status": "rejected",
                    "recorded": False,
                    "evidence_id": verification.manifest_id,
                    "claim_id": verification.claim_id,
                    "source_id": verification.source_id,
                    "issuer_key_id": verification.issuer_key_id,
                    "issuer_entity_id": verification.issuer_entity_id,
                    "schema_version": verification.schema_version,
                    "assumption_roots": list(verification.assumption_roots) if verification.assumption_roots is not None else None,
                    "polarity": verification.polarity,
                    "evidence_sha256": verification.evidence_sha256,
                    "signature_valid": verification.source_authenticated,
                    "source_authenticated": verification.source_authenticated,
                    "content_verified": verification.content_verified,
                    "verification_reason": verification.reason,
                    "claim_state": self.kae.state(
                        verification.claim_id, scope=verification.scope
                    ).value,
                    "admissible_evidence": False,
                    "raw_evidence_persisted": False,
                    "trust_note": (
                        "Rejected evidence is not appended to KAE and cannot reserve "
                        "an evidence ID. A signature does not establish claim truth."
                    ),
                }
            if self.kae_storage_path is None:
                raise RuntimeError(
                    "KAE persistence must be configured before signed evidence admission"
                )
            before = self.kae.to_json()
            try:
                self.kae.add_evidence(
                    verification.manifest_id,
                    verification.claim_id,
                    verification.source_id,
                    polarity=Polarity(verification.polarity),
                    source_authenticated=verification.source_authenticated,
                    content_verified=verification.content_verified,
                    scope=verification.scope,
                    assumption_roots=verification.assumption_roots,
                    issuer_key_id=verification.issuer_key_id,
                    issuer_entity_id=verification.issuer_entity_id,
                    issuer_entity_verified=(
                        verification.valid and verification.schema_version == 3
                        and verification.issuer_entity_id is not None
                    ),
                )
                self._persist_kae()
            except Exception:
                # KAE is append-only; rebuild from the last durable snapshot.
                self.kae = KnowledgeAccountabilityKernel.from_json(before)
                raise

            state = self.kae.state(verification.claim_id, scope=verification.scope)
            return {
                "status": "recorded",
                "recorded": True,
                "evidence_id": verification.manifest_id,
                "claim_id": verification.claim_id,
                "source_id": verification.source_id,
                "issuer_key_id": verification.issuer_key_id,
                "issuer_entity_id": verification.issuer_entity_id,
                "schema_version": verification.schema_version,
                "assumption_roots": list(verification.assumption_roots) if verification.assumption_roots is not None else None,
                "assurance": self.kae.assess_assurance(verification.claim_id, scope=verification.scope),
                "polarity": verification.polarity,
                "evidence_sha256": verification.evidence_sha256,
                "signature_valid": verification.source_authenticated,
                "source_authenticated": verification.source_authenticated,
                "content_verified": verification.content_verified,
                "verification_reason": verification.reason,
                "claim_state": state.value,
                "admissible_evidence": verification.valid,
                "raw_evidence_persisted": False,
                "trust_note": (
                    "A valid signature authenticates the configured source and binds "
                    "the manifest to the submitted content digest; it does not prove "
                    "the claim is true."
                ),
            }

    def kae_assess_claim(self, claim_id: str, scope: list[str]) -> Dict[str, Any]:
        if not claim_id:
            raise ValueError("claim_id is required")
        if not scope or any(not isinstance(item, str) or not item.strip() for item in scope):
            raise ValueError("scope must be a non-empty list of non-empty strings")
        with self._kae_lock:
            result = self.kae.evaluate()
            state = self.kae.state(claim_id, scope=scope)
            evidence = [
                {
                    "evidence_id": item.evidence_id,
                    "source_id": item.source_id,
                    "polarity": item.polarity.value,
                    "source_authenticated": item.source_authenticated,
                    "content_verified": item.content_verified,
                    "active": item.evidence_id in result.active_evidence,
                    "scope": sorted(item.scope),
                    "derived_from": list(item.derived_from),
                    "assumption_roots": sorted(item.assumption_roots) if item.assumption_roots is not None else None,
                    "issuer_key_id": item.issuer_key_id,
                    "issuer_entity_id": item.issuer_entity_id,
                    "issuer_entity_verified": item.issuer_entity_verified,
                }
                for item in self.kae.evidence.values() if item.claim_id == claim_id
            ]
            return {
                "claim_id": claim_id,
                "scope": list(scope),
                "state": state.value,
                "admissible": state is EpistemicState.SUPPORTED,
                "refuted": state is EpistemicState.REFUTED,
                "conflicted": state is EpistemicState.CONFLICT,
                "has_independent_supports": self.kae.has_independent_supports(claim_id, scope=scope),
                "assurance": self.kae.assess_assurance(claim_id, scope=scope),
                "support_provenance": [
                    sorted(path) for path in result.support_provenance.get(claim_id, ())
                ],
                "refutation_provenance": [
                    sorted(path) for path in result.refutation_provenance.get(claim_id, ())
                ],
                "evidence": evidence,
                "ledger_valid": self.kae.verify_ledger(),
                "scope_note": (
                    "CONFLICT is non-admissible. UNKNOWN means no admissible evidence "
                    "path was established for the requested scope."
                ),
            }

    def kae_invalidate_assumption_root(self, root_id: str, reason: str) -> Dict[str, Any]:
        self._require_writes()
        with self._backup_lock, self._kae_lock:
            before = self.kae.to_json()
            try:
                self.kae.invalidate_assumption_root(root_id, reason=reason)
                self._persist_kae()
            except Exception:
                self.kae = KnowledgeAccountabilityKernel.from_json(before)
                raise
            return {"root_id": root_id, "invalidated": True, "ledger_valid": self.kae.verify_ledger()}

    def kae_verify_ledger(self) -> Dict[str, Any]:
        with self._kae_lock:
            return {
                "valid": self.kae.verify_ledger(),
                "event_count": len(self.kae.events),
                "evidence_count": len(self.kae.evidence),
                "storage_configured": self.kae_storage_path is not None,
            }
