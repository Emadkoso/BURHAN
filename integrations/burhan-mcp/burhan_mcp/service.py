"""Policy-bounded adapters for BURHAN memory and KAE accountability."""

from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
from typing import Any, Callable, Dict, Mapping, Optional, Sequence, Tuple

from burhan import PortableMemorySDK
from burhan.kae_evidence_kernel import (
    EpistemicState,
    KnowledgeAccountabilityKernel,
    Polarity,
)

EvidenceVerifier = Callable[[Mapping[str, str]], Tuple[bool, bool]]


class MemoryService:
    """Expose BURHAN memory and an isolated, persistent KAE ledger.

    The KAE verifier is host-owned. MCP callers cannot set authentication or
    content-verification flags. With no verifier configured, evidence is
    recorded as unverified and therefore cannot support or refute a claim.
    """

    def __init__(
        self,
        sdk: PortableMemorySDK,
        *,
        allow_writes: bool = False,
        kae_storage_path: Optional[str] = None,
        evidence_verifier: Optional[EvidenceVerifier] = None,
    ) -> None:
        self.sdk = sdk
        self.allow_writes = bool(allow_writes)
        self.evidence_verifier = evidence_verifier
        self.kae_storage_path = Path(kae_storage_path).expanduser() if kae_storage_path else None
        self.kae = self._load_kae()

    def _load_kae(self) -> KnowledgeAccountabilityKernel:
        if self.kae_storage_path is None or not self.kae_storage_path.exists():
            return KnowledgeAccountabilityKernel()
        encoded = self.kae_storage_path.read_text(encoding="utf-8")
        ledger = KnowledgeAccountabilityKernel.from_json(encoded)
        if not ledger.verify_ledger():
            raise ValueError("KAE ledger integrity verification failed")
        return ledger

    def _persist_kae(self) -> None:
        if self.kae_storage_path is None:
            return
        path = self.kae_storage_path
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = self.kae.to_json()
        fd, temporary = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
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
        return self.sdk.remember(
            entity, slot, value, source="user_input", confidence=0.9,
            evidence_level="user_reported", update=False,
        )

    def correct(self, entity: str, slot: str, value: Any) -> Dict[str, Any]:
        self._require_writes()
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
                "Reports BURHAN's implemented AL-MIZAN assessment for stored facts; "
                "it does not independently authenticate external sources."
            ),
        }

    def ingest_untrusted(self, text: str, source: str = "mcp_untrusted_input") -> Dict[str, Any]:
        return self.sdk.ingest_untrusted(text, source=source)

    def compact_context(self, query: Optional[str] = None, max_chars: int = 4000) -> Dict[str, Any]:
        """Return a bounded projection without unsafe SDK query-term filtering."""
        return self.sdk.compact_context(max_chars=max_chars, query=None)

    def audit_html(self) -> Dict[str, str]:
        return {"content_type": "text/html", "html": self.sdk.audit_snapshot_html()}

    def kae_add_evidence(
        self,
        evidence_id: str,
        claim_id: str,
        source_id: str,
        evidence_text: str,
        polarity: str = "support",
        scope: Optional[Sequence[str]] = None,
        derived_from: Optional[Sequence[str]] = None,
    ) -> Dict[str, Any]:
        """Append evidence; only a host-injected verifier can mark it admissible."""
        self._require_writes()
        if not evidence_text.strip():
            raise ValueError("evidence_text must be non-empty")
        if not scope or any(not item for item in scope):
            raise ValueError("scope must be a non-empty list of non-empty strings")
        try:
            normalized_polarity = Polarity(polarity)
        except ValueError as exc:
            raise ValueError("polarity must be 'support' or 'refute'") from exc

        assessment = {"source_id": source_id, "claim_id": claim_id,
                      "evidence_id": evidence_id, "evidence_text": evidence_text}
        if self.evidence_verifier is None:
            source_authenticated, content_verified = False, False
        else:
            verdict = self.evidence_verifier(assessment)
            if (not isinstance(verdict, tuple) or len(verdict) != 2
                    or type(verdict[0]) is not bool or type(verdict[1]) is not bool):
                raise TypeError("host evidence verifier must return exactly two bool values")
            source_authenticated, content_verified = verdict

        self.kae.add_evidence(
            evidence_id, claim_id, source_id, polarity=normalized_polarity,
            source_authenticated=source_authenticated, content_verified=content_verified,
            scope=scope, derived_from=derived_from or (),
        )
        self._persist_kae()
        state = self.kae.state(claim_id)
        return {
            "status": "recorded",
            "evidence_id": evidence_id,
            "claim_id": claim_id,
            "source_id": source_id,
            "polarity": normalized_polarity.value,
            "evidence_text_sha256": sha256(evidence_text.encode("utf-8")).hexdigest(),
            "source_authenticated": source_authenticated,
            "content_verified": content_verified,
            "active": evidence_id in self.kae.evaluate().active_evidence,
            "claim_state": state.value,
            "trust_note": (
                "Verification flags are assigned only by the server-side verifier. "
                "MCP input cannot promote evidence."
            ),
        }

    def kae_assess_claim(self, claim_id: str, scope: Sequence[str]) -> Dict[str, Any]:
        if not claim_id:
            raise ValueError("claim_id is required")
        if not scope or any(not item for item in scope):
            raise ValueError("scope must be a non-empty list of non-empty strings")
        state = self.kae.state(claim_id, scope=scope)
        result = self.kae.evaluate()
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
            }
            for item in self.kae.evidence.values() if item.claim_id == claim_id
        ]
        return {
            "claim_id": claim_id,
            "state": state.value,
            "admissible": state is EpistemicState.SUPPORTED,
            "refuted": state is EpistemicState.REFUTED,
            "conflicted": state is EpistemicState.CONFLICT,
            "has_independent_supports": self.kae.has_independent_supports(claim_id, scope=scope),
            "support_provenance": [sorted(path) for path in result.support_provenance.get(claim_id, ())],
            "refutation_provenance": [sorted(path) for path in result.refutation_provenance.get(claim_id, ())],
            "evidence": evidence,
            "ledger_valid": self.kae.verify_ledger(),
            "scope_note": "CONFLICT is deliberately non-admissible; UNKNOWN means no admissible path was established.",
        }

    def kae_verify_ledger(self) -> Dict[str, Any]:
        return {
            "valid": self.kae.verify_ledger(),
            "event_count": len(self.kae.events),
            "evidence_count": len(self.kae.evidence),
            "storage_configured": self.kae_storage_path is not None,
        }
