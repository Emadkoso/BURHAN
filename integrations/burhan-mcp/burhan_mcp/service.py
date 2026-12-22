"""Thin, policy-bounded operations over the existing PortableMemorySDK."""

from __future__ import annotations

from typing import Any, Dict, Optional

from burhan import PortableMemorySDK


class MemoryService:
    """Expose a single local BURHAN agent memory to an MCP server.

    Writes are disabled unless the host explicitly enables them. Facts written
    through this adapter are attributed to user_input; callers must only invoke
    write operations for facts explicitly supplied or confirmed by the user.
    """

    def __init__(self, sdk: PortableMemorySDK, *, allow_writes: bool = False) -> None:
        self.sdk = sdk
        self.allow_writes = bool(allow_writes)

    def _require_writes(self) -> None:
        if not self.allow_writes:
            raise PermissionError(
                "BURHAN writes are disabled. Set BURHAN_MCP_ALLOW_WRITES=true "
                "after reviewing the write policy."
            )

    def remember(self, entity: str, slot: str, value: Any) -> Dict[str, Any]:
        self._require_writes()
        return self.sdk.remember(
            entity, slot, value,
            source="user_input",
            confidence=0.9,
            evidence_level="user_reported",
            update=False,
        )

    def correct(self, entity: str, slot: str, value: Any) -> Dict[str, Any]:
        self._require_writes()
        return self.sdk.remember(
            entity, slot, value,
            source="user_input",
            confidence=0.9,
            evidence_level="user_reported",
            update=True,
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
                    "entity": item.get("entity"),
                    "slot": item.get("slot"),
                    "value": item.get("value"),
                    "status": item.get("status"),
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
        """Return a safe bounded projection without SDK query-term filtering.

        The current SDK compactor singularizes every token ending in 's'. This
        incorrectly turns ordinary terms such as 'status' into 'statu' and can
        silently omit an AL-MIZAN-accepted fact. Until the SDK's tokenizer is
        corrected in a separately approved core change, the MCP adapter omits
        the query hint and asks the SDK to project all accepted facts. The SDK
        still enforces max_chars and raises rather than silently truncating.
        'query' remains accepted for MCP API compatibility.
        """
        return self.sdk.compact_context(max_chars=max_chars, query=None)

    def audit_html(self) -> Dict[str, str]:
        return {"content_type": "text/html", "html": self.sdk.audit_snapshot_html()}
