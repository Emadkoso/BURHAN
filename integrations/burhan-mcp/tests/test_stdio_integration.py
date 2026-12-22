"""End-to-end stdio tests launch the installed burhan-mcp entry point."""

import json
import os
import shutil
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def _server_params(tmp_path: Path, *, allow_writes: bool) -> StdioServerParameters:
    executable = shutil.which("burhan-mcp")
    assert executable, "burhan-mcp console script must be installed in the clean test environment"
    env = os.environ.copy()
    env.update({
        "BURHAN_AGENT_ID": "mcp-stdio-acceptance",
        "BURHAN_STORAGE_PATH": str(tmp_path / "isolated" / "memory.json"),
        "BURHAN_MCP_ALLOW_WRITES": "true" if allow_writes else "false",
    })
    return StdioServerParameters(command=executable, args=[], env=env)


async def _connect(tmp_path: Path, *, allow_writes: bool):
    params = _server_params(tmp_path, allow_writes=allow_writes)
    context = stdio_client(params)
    streams = await context.__aenter__()
    session_context = ClientSession(*streams)
    session = await session_context.__aenter__()
    await session.initialize()
    return context, session_context, session


async def _close(context, session_context):
    await session_context.__aexit__(None, None, None)
    await context.__aexit__(None, None, None)


def _structured(result):
    if result.structuredContent is not None:
        value = result.structuredContent
        # FastMCP's generated object schema may wrap a dict return in "result".
        while isinstance(value, dict) and set(value) == {"result"}:
            value = value["result"]
        return value
    text_parts = [item.text for item in result.content if getattr(item, "text", None)]
    if text_parts:
        try:
            return json.loads(text_parts[0])
        except json.JSONDecodeError:
            return text_parts[0]
    return None


@pytest.mark.asyncio
async def test_stdio_lifecycle_and_restart(tmp_path):
    context, session_context, session = await _connect(tmp_path, allow_writes=True)
    try:
        listed = await session.list_tools()
        tools = {tool.name: tool for tool in listed.tools}
        expected = {
            "burhan_recall", "burhan_remember", "burhan_correct",
            "burhan_get_history", "burhan_verify", "burhan_ingest_untrusted",
            "burhan_compact_context", "burhan_audit",
        }
        assert expected.issubset(tools)

        # The model-facing schemas expose no process policy or storage selectors.
        forbidden = {"agent_id", "storage_path", "allow_writes", "BURHAN_MCP_ALLOW_WRITES"}
        for tool in tools.values():
            assert forbidden.isdisjoint(set(tool.inputSchema.get("properties", {})))

        saved = await session.call_tool("burhan_remember", {
            "entity": "project-orbit", "slot": "status", "value": "active",
        })
        assert not saved.isError, _structured(saved)
        assert _structured(saved)["status"] == "recorded"

        recalled = await session.call_tool("burhan_recall", {
            "entity": "project-orbit", "slot": "status",
        })
        recalled_data = _structured(recalled)
        assert recalled_data["facts"] and recalled_data["facts"][0]["value"] == "active", {
            "saved": _structured(saved), "recalled": recalled_data,
        }

        corrected = await session.call_tool("burhan_correct", {
            "entity": "project-orbit", "slot": "status", "value": "maintenance",
        })
        assert not corrected.isError, _structured(corrected)

        history = await session.call_tool("burhan_get_history", {
            "entity": "project-orbit", "slot": "status",
        })
        history_data = _structured(history)
        assert history_data["facts"][0]["value"] == "maintenance"
        assert any(
            item.get("value") == "active" and item.get("status") == "SUPERSEDED"
            for item in history_data["facts"][0]["history"]
        )

        # Extra arguments attempting to change process policy or storage are rejected.
        # Extra selectors are not in the MCP schema and cannot redirect the process.
        selector_probe = await session.call_tool("burhan_recall", {
            "entity": "project-orbit", "slot": "status",
            "agent_id": "attacker-agent",
            "storage_path": str(tmp_path / "attacker.json"),
        })
        if not selector_probe.isError:
            assert _structured(selector_probe)["agent_id"] == "mcp-stdio-acceptance"
        assert not (tmp_path / "attacker.json").exists()

        verified = await session.call_tool("burhan_verify", {
            "entity": "project-orbit", "slot": "status",
        })
        verified_data = _structured(verified)
        assert verified_data["facts"][0]["mizan_accept"] is True
    finally:
        await _close(context, session_context)

    # A completely new OS process must reopen the same host-selected identity/path.
    context, session_context, session = await _connect(tmp_path, allow_writes=True)
    try:
        after_restart = await session.call_tool("burhan_recall", {
            "entity": "project-orbit", "slot": "status",
        })
        assert _structured(after_restart)["facts"][0]["value"] == "maintenance"
        assert _structured(after_restart)["agent_id"] == "mcp-stdio-acceptance"
    finally:
        await _close(context, session_context)


@pytest.mark.asyncio
async def test_stdio_rejects_both_write_tools_when_disabled(tmp_path):
    context, session_context, session = await _connect(tmp_path, allow_writes=False)
    try:
        listed = await session.list_tools()
        names = {tool.name for tool in listed.tools}
        assert {"burhan_remember", "burhan_correct"}.issubset(names)

        remember = await session.call_tool("burhan_remember", {
            "entity": "project", "slot": "status", "value": "active",
        })
        correct = await session.call_tool("burhan_correct", {
            "entity": "project", "slot": "status", "value": "maintenance",
        })
        assert remember.isError
        assert correct.isError

        recalled = await session.call_tool("burhan_recall", {})
        assert _structured(recalled)["memory_hits"] == 0

        # A tool caller cannot flip the host process environment via MCP arguments.
        escalation = await session.call_tool("burhan_remember", {
            "entity": "project", "slot": "status", "value": "active",
            "allow_writes": True, "agent_id": "attacker-agent",
            "storage_path": str(tmp_path / "attacker.json"),
        })
        assert escalation.isError
        assert not (tmp_path / "attacker.json").exists()
        still_empty = await session.call_tool("burhan_recall", {})
        assert _structured(still_empty)["memory_hits"] == 0
    finally:
        await _close(context, session_context)
