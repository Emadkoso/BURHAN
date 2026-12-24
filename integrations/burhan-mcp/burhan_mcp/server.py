"""Run BURHAN as an MCP server over stdio."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, Optional

from mcp.server.fastmcp import FastMCP

from burhan import PortableMemorySDK
from burhan.runtime_invariants import FilePolicyProvider
from burhan_mcp.local_evidence_verifier import load_trusted_public_keys
from burhan_mcp.service import MemoryService


def _unused_model(messages: list[dict[str, str]]) -> str:
    """The memory MCP server does not own or call an LLM."""
    raise RuntimeError(
        "This BURHAN MCP server exposes memory tools only; model inference "
        "must remain in the MCP host application."
    )


def _resolve_isolated_paths(
    storage_value: str, kae_value: str, trust_value: str,
) -> tuple[Path, Path, Path]:
    """Resolve and reject aliased files within one single-tenant deployment.

    Separate deployments must also use separate persistent volumes and secrets;
    this check only prevents accidental path reuse inside this process.
    """
    values = {
        "memory": Path(storage_value).expanduser().resolve(),
        "KAE ledger": Path(kae_value).expanduser().resolve(),
        "trusted public keys": Path(trust_value).expanduser().resolve(),
    }
    names = list(values)
    paths = list(values.values())

    for left_index, left in enumerate(paths):
        for right_index in range(left_index + 1, len(paths)):
            right = paths[right_index]
            same_file = left == right
            if not same_file and left.exists() and right.exists():
                try:
                    same_file = os.path.samefile(left, right)
                except OSError:
                    same_file = False
            if same_file:
                raise ValueError(
                    f"BURHAN {names[left_index]} and {names[right_index]} "
                    "paths must be distinct"
                )

    return values["memory"], values["KAE ledger"], values["trusted public keys"]


def build_service() -> MemoryService:
    agent_id = os.environ.get("BURHAN_AGENT_ID", "default").strip()
    storage_value = os.environ.get(
        "BURHAN_STORAGE_PATH", str(Path.home() / ".burhan" / "memory.json")
    ).strip()
    if not agent_id or not storage_value:
        raise ValueError("BURHAN_AGENT_ID and BURHAN_STORAGE_PATH must not be empty")

    kae_value = os.environ.get(
        "BURHAN_KAE_LEDGER_PATH", storage_value + ".kae.json"
    ).strip()
    trust_value = os.environ.get(
        "BURHAN_KAE_TRUSTED_KEYS_PATH",
        str(Path.home() / ".burhan" / "kae-trusted-public-keys.json"),
    ).strip()
    if not kae_value or not trust_value:
        raise ValueError("KAE ledger and trusted-key paths must not be empty")

    storage_path, kae_path, trust_path = _resolve_isolated_paths(
        storage_value, kae_value, trust_value,
    )
    storage_path.parent.mkdir(parents=True, exist_ok=True)

    sdk = PortableMemorySDK(
        _unused_model, agent_id=agent_id, storage_path=str(storage_path)
    )
    allow_writes = os.environ.get("BURHAN_MCP_ALLOW_WRITES", "false").casefold() in {
        "1", "true", "yes", "on"
    }

    trusted_keys = load_trusted_public_keys(str(trust_path))
    policy_path = os.environ.get("BURHAN_POLICY_FILE", "").strip()
    policy_provider = FilePolicyProvider(policy_path) if policy_path else None
    disclosure_recipient = os.environ.get("BURHAN_MCP_RECIPIENT_ID", "mcp_client").strip()
    if not disclosure_recipient:
        raise ValueError("BURHAN_MCP_RECIPIENT_ID must not be empty")
    return MemoryService(
        sdk,
        allow_writes=allow_writes,
        kae_storage_path=str(kae_path),
        trusted_public_keys=trusted_keys,
        trusted_keys_storage_path=str(trust_path),
        policy_provider=policy_provider,
        disclosure_recipient=disclosure_recipient,
    )


def create_server(service: Optional[MemoryService] = None) -> FastMCP:
    memory = service or build_service()
    server = FastMCP("BURHAN Memory and Accountability")

    def _disclose(purpose: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        # purpose and recipient are server-owned constants, not tool arguments.
        return memory.disclose(payload, purpose=purpose)

    @server.tool()
    def burhan_recall(entity: Optional[str] = None, slot: Optional[str] = None,
                      include_history: bool = False) -> Dict[str, Any]:
        """Retrieve active BURHAN facts, optionally filtered by entity and slot."""
        return _disclose("mcp:burhan_recall", memory.recall(entity, slot, include_history))

    @server.tool()
    def burhan_remember(entity: str, slot: str, value: Any) -> Dict[str, Any]:
        """Save a fact explicitly supplied or confirmed by the user."""
        return _disclose("mcp:burhan_remember", memory.remember(entity, slot, value))

    @server.tool()
    def burhan_correct(entity: str, slot: str, value: Any) -> Dict[str, Any]:
        """Correct a user-confirmed fact while preserving its prior history."""
        return _disclose("mcp:burhan_correct", memory.correct(entity, slot, value))

    @server.tool()
    def burhan_get_history(entity: str, slot: str) -> Dict[str, Any]:
        """Return the current fact and its recorded revision history."""
        return _disclose("mcp:burhan_get_history", memory.history(entity, slot))

    @server.tool()
    def burhan_assess(entity: Optional[str] = None, slot: Optional[str] = None) -> Dict[str, Any]:
        """Return BURHAN's AL-MIZAN assessment and evidence metadata."""
        return _disclose("mcp:burhan_assess", memory.assess(entity, slot))

    @server.tool()
    def burhan_ingest_untrusted(text: str, source: str = "mcp_untrusted_input") -> Dict[str, Any]:
        """Classify supplied text as untrusted; this does not promote or save a fact."""
        return _disclose("mcp:burhan_ingest_untrusted", memory.ingest_untrusted(text, source))

    @server.tool()
    def burhan_compact_context(query: Optional[str] = None, max_chars: int = 4000) -> Dict[str, Any]:
        """Build a bounded projection of accepted memory facts for model context."""
        return _disclose("mcp:burhan_compact_context", memory.compact_context(query, max_chars))

    @server.tool()
    def burhan_audit() -> Dict[str, str]:
        """Return a standalone HTML snapshot of the current memory and evidence."""
        return _disclose("mcp:burhan_audit", memory.audit_html())

    @server.tool()
    def burhan_kae_add_signed_evidence(
        manifest: Dict[str, Any], evidence_text: str,
    ) -> Dict[str, Any]:
        """Verify a signed evidence manifest and append its metadata to KAE."""
        return _disclose("mcp:burhan_kae_add_signed_evidence", memory.kae_add_signed_evidence(manifest, evidence_text))

    @server.tool()
    def burhan_kae_assess_claim(claim_id: str, scope: list[str]) -> Dict[str, Any]:
        """Evaluate a claim as UNKNOWN, SUPPORTED, REFUTED, or CONFLICT."""
        return _disclose("mcp:burhan_kae_assess_claim", memory.kae_assess_claim(claim_id, scope))

    @server.tool()
    def burhan_kae_verify_ledger() -> Dict[str, Any]:
        """Verify the local append-only KAE ledger hash chain."""
        return _disclose("mcp:burhan_kae_verify_ledger", memory.kae_verify_ledger())

    return server


def main() -> None:
    create_server().run(transport="stdio")


if __name__ == "__main__":
    main()
