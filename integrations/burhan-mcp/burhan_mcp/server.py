"""Run BURHAN as an MCP server over stdio."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, Optional

from mcp.server.fastmcp import FastMCP

from burhan import PortableMemorySDK
from burhan_mcp.service import MemoryService


def _unused_model(messages: list[dict[str, str]]) -> str:
    """The memory MCP server does not own or call an LLM."""
    raise RuntimeError(
        "This BURHAN MCP server exposes memory tools only; model inference "
        "must remain in the MCP host application."
    )


def build_service() -> MemoryService:
    agent_id = os.environ.get("BURHAN_AGENT_ID", "default").strip()
    storage_value = os.environ.get(
        "BURHAN_STORAGE_PATH", str(Path.home() / ".burhan" / "memory.json")
    ).strip()
    if not agent_id:
        raise ValueError("BURHAN_AGENT_ID must not be empty")
    if not storage_value:
        raise ValueError("BURHAN_STORAGE_PATH must not be empty")

    storage_path = Path(storage_value).expanduser()
    storage_path.parent.mkdir(parents=True, exist_ok=True)
    sdk = PortableMemorySDK(
        _unused_model, agent_id=agent_id, storage_path=str(storage_path)
    )
    allow_writes = os.environ.get("BURHAN_MCP_ALLOW_WRITES", "false").casefold() in {
        "1", "true", "yes", "on"
    }
    kae_path = os.environ.get(
        "BURHAN_KAE_LEDGER_PATH", str(storage_path) + ".kae.json"
    ).strip()
    if not kae_path:
        raise ValueError("BURHAN_KAE_LEDGER_PATH must not be empty")
    # No verifier is configured by default. Consequently, MCP-submitted
    # evidence is recorded but remains inadmissible until a trusted host-side
    # verifier is explicitly injected by the deployment owner.
    return MemoryService(
        sdk, allow_writes=allow_writes, kae_storage_path=kae_path
    )


def create_server(service: Optional[MemoryService] = None) -> FastMCP:
    memory = service or build_service()
    server = FastMCP("BURHAN Memory and Accountability")

    @server.tool()
    def burhan_recall(entity: Optional[str] = None, slot: Optional[str] = None,
                      include_history: bool = False) -> Dict[str, Any]:
        """Retrieve active BURHAN facts, optionally filtered by entity and slot."""
        return memory.recall(entity, slot, include_history)

    @server.tool()
    def burhan_remember(entity: str, slot: str, value: Any) -> Dict[str, Any]:
        """Save a fact explicitly supplied or confirmed by the user."""
        return memory.remember(entity, slot, value)

    @server.tool()
    def burhan_correct(entity: str, slot: str, value: Any) -> Dict[str, Any]:
        """Correct a user-confirmed fact while preserving its prior history."""
        return memory.correct(entity, slot, value)

    @server.tool()
    def burhan_get_history(entity: str, slot: str) -> Dict[str, Any]:
        """Return the current fact and its recorded revision history."""
        return memory.history(entity, slot)

    @server.tool()
    def burhan_assess(entity: Optional[str] = None, slot: Optional[str] = None) -> Dict[str, Any]:
        """Return BURHAN's AL-MIZAN assessment and evidence metadata."""
        return memory.assess(entity, slot)

    @server.tool()
    def burhan_ingest_untrusted(text: str, source: str = "mcp_untrusted_input") -> Dict[str, Any]:
        """Classify supplied text as untrusted; this does not promote or save a fact."""
        return memory.ingest_untrusted(text, source)

    @server.tool()
    def burhan_compact_context(query: Optional[str] = None, max_chars: int = 4000) -> Dict[str, Any]:
        """Build a bounded projection of accepted memory facts for model context."""
        return memory.compact_context(query, max_chars)

    @server.tool()
    def burhan_audit() -> Dict[str, str]:
        """Return a standalone HTML snapshot of the current memory and evidence."""
        return memory.audit_html()

    @server.tool()
    def burhan_kae_add_evidence(
        evidence_id: str, claim_id: str, source_id: str, evidence_text: str,
        scope: list[str], polarity: str = "support",
    ) -> Dict[str, Any]:
        """Append direct evidence. The server controls verification and lineage."""
        # MCP clients cannot assert derivation relationships. Until a trusted
        # host-side manifest verifier supplies lineage, every submitted item is
        # treated as a direct source record (and remains UNKNOWN by default).
        return memory.kae_add_evidence(
            evidence_id, claim_id, source_id, evidence_text, scope, polarity,
        )

    @server.tool()
    def burhan_kae_assess_claim(
        claim_id: str, scope: list[str],
    ) -> Dict[str, Any]:
        """Evaluate a claim as UNKNOWN, SUPPORTED, REFUTED, or CONFLICT."""
        return memory.kae_assess_claim(claim_id, scope)

    @server.tool()
    def burhan_kae_verify_ledger() -> Dict[str, Any]:
        """Verify the persisted KAE append-only hash-chained ledger."""
        return memory.kae_verify_ledger()

    return server


def main() -> None:
    create_server().run(transport="stdio")


if __name__ == "__main__":
    main()
