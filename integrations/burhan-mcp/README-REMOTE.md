# BURHAN Remote MCP — Railway

This is a separate deployment adapter. It does not modify the BURHAN kernel or
replace the local stdio MCP server.

## Endpoint

- MCP transport: Streamable HTTP
- MCP path: `/mcp/`
- Health check: `/health` (public, contains no memory data)
- Authentication: one server-side Bearer token, required for every MCP request
- Memory: one agent identity and one ledger at `/data/memory.json`
- Persistent storage: Railway Volume mounted at `/data`
- Writes: disabled unless `BURHAN_MCP_ALLOW_WRITES=true`

## Railway setup

1. Deploy this repository and branch `feat/burhan-remote-mcp-railway`.
2. Use the repository root as the Docker build context; Railway detects the root
   `Dockerfile`.
3. Attach a persistent Railway Volume at `/data`.
4. Set `REMOTE_MCP_BEARER_TOKEN` to a randomly generated secret of at least
   32 characters. Do not commit the token or put it in a URL.
5. Keep `BURHAN_MCP_ALLOW_WRITES=false` initially. Enable writes only after
   reviewing the host client's tool approval behavior.
6. Generate a Railway public domain and wait for the deployment health check.

The MCP client URL is `https://YOUR-RAILWAY-DOMAIN/mcp/`. Configure the client
to send `Authorization: Bearer YOUR_SECRET` as an HTTP header. Do not share the
token in screenshots, logs, issues, or chat.

## Isolation and scope

This first remote deployment is deliberately single-tenant: the bearer token
selects the only memory ledger. The server does not accept a client-supplied
agent ID, storage path, or filesystem path. Never reuse this deployment/token
for unrelated users. A multi-tenant service requires a separately designed
identity and authorization layer.

The local stdio server remains unchanged. No model inference or paid LLM API
calls are performed by this service.

## Known inherited limitation

The SDK compaction issue tracked as
[Issue #254](https://github.com/Emadkoso/BURHAN/issues/254) remains open. The
existing MCP adapter's documented query=None workaround and its limitations
remain in effect; this remote wrapper does not fix or bypass that SDK behavior.
