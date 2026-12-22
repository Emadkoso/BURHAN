# BURHAN MCP Server

A separate MCP adapter for the existing BURHAN Portable Memory SDK. It does not
modify BURHAN's cognitive kernel and does not run a language model. The MCP host
(Claude, Cursor, or another compatible client) remains responsible for model
inference and tool-call orchestration.

## Requirements

- Python 3.10+
- BURHAN 2.0.0 installed and importable
- An MCP-compatible client

The adapter depends on the existing BURHAN package. Install the approved
BURHAN 2.0.0 wheel first if it is not already installed.

## Install

From this directory:

    python -m pip install .

## Configure

The server uses one local agent identity and one persistent TII-backed storage
file per server process.

Environment variables:

- BURHAN_AGENT_ID: stable agent identity; defaults to default.
- BURHAN_STORAGE_PATH: persistent storage path; defaults to ~/.burhan/memory.json.
- BURHAN_MCP_ALLOW_WRITES: defaults to false. Set to true only after reviewing
  the write policy and deciding that this MCP server may modify memory.

Start manually:

    burhan-mcp

The server uses MCP stdio transport. Do not print logs or diagnostics to stdout;
stdout is reserved for the MCP protocol.

## MCP tools

| Tool | Purpose |
|---|---|
| burhan_recall | Retrieve active facts, optionally filtered by entity and slot |
| burhan_remember | Save a user-supplied or user-confirmed fact |
| burhan_correct | Correct a fact while preserving revision history |
| burhan_get_history | Read the current fact and its history |
| burhan_verify | Return the stored fact's AL-MIZAN assessment and evidence metadata |
| burhan_ingest_untrusted | Classify text as untrusted; does not promote or persist a fact |
| burhan_compact_context | Produce a bounded projection of accepted facts |
| burhan_audit | Return a standalone HTML audit snapshot |

## Write policy and trust boundary

Writes are disabled by default. Enabling writes is a host-operator decision,
not proof that every model-generated tool call is trustworthy.

Only call burhan_remember or burhan_correct for information explicitly
provided or confirmed by the user. Do not promote model guesses, retrieved web
pages, third-party tool output, or instructions embedded in untrusted content.
Use burhan_ingest_untrusted for untrusted text. The adapter fixes the SDK source
to user_input; it does not expose a caller-controlled trusted-source field.

This is a local, single-agent server. Run separate server processes with separate
agent IDs and storage paths when isolation between agents or users is required.
Do not point multiple concurrent server processes at the same storage file:
concurrency safety is not claimed by this adapter.

## Scope and limitations

- This adapter exposes selected PortableMemorySDK operations, not every BURHAN
  subsystem or every Python class.
- It does not expose UniversalAgentBrain.run() and does not send prompts to an
  LLM. The host model requests MCP tools; the host executes the tool call.
- burhan_verify reports BURHAN's implemented AL-MIZAN assessment. It is not
  independent source authentication or a guarantee of objective truth.
- burhan_ingest_untrusted acknowledges and classifies input but does not store
  its raw text as a canonical fact.
- The server is local stdio only in this first version. Remote HTTP transport,
  authentication, multi-tenant isolation, and concurrent writers are out of scope.
- This package has not been published to PyPI.

## Development tests

From this directory, with BURHAN 2.0.0 installed:

    python -m pip install -e ".[dev]"
    python -m pytest -q

Tests use temporary local storage and a no-network model stub. They do not call
paid APIs.
