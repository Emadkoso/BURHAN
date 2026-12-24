# Runtime invariant policy provider

BURHAN's MCP adapter applies purpose-bound disclosure at the outbound tool-response boundary.
The policy provider is injected by the host and is never derived from tool arguments, model
messages, MCP payloads, or response content.

## Configuration

Set `BURHAN_POLICY_FILE` to a host-owned JSON file before starting the MCP server.
Optionally set `BURHAN_MCP_RECIPIENT_ID` to the exact host-side client identity used in grants.
If it is unset, missing, unreadable, malformed, expired, or contains no matching grant,
all MCP tool responses are denied (fail-closed).

Example:

```json
{
  "schema_version": 1,
  "disclosure_grants": [
    {
      "purpose": "mcp:burhan_recall",
      "recipient": "mcp_client",
      "authorized_fields": ["agent_id", "memory_hits", "facts", "entity", "slot", "value", "status"],
      "expires_at": "2027-01-01T00:00:00Z",
      "revoked": false
    }
  ],
  "consequence_caps": [
    {"consequence_type": "example", "max_amount": 3}
  ]
}
```

The example is illustrative only. Operators must define a grant for each MCP tool purpose
and choose the minimum necessary fields. Field projection is recursive and uses field names;
include nested field names explicitly. The recipient is host-configured through `BURHAN_MCP_RECIPIENT_ID` (default
`mcp_client`); it is never accepted as an MCP tool argument. The purpose identifiers are
fixed in `burhan_mcp/server.py`.

Protect the file with operating-system permissions so only the trusted host operator can
modify it. The provider rereads it for each lookup so revocations take effect without restart.
Do not place policy contents in MCP arguments or model context.

## Enforcement boundaries

- Purpose-bound disclosure is enforced for every registered MCP tool response.
- Missing provider, missing grant, provider exceptions, malformed grants, mismatched purpose
  or recipient, revoked grants, and expiry at or beyond the boundary all deny disclosure.
- The consequence-cap API requires a host-supplied cap and fails closed, but no existing
  BURHAN runtime consequence interface was found that supplies a typed consequence amount;
  it is not represented as globally enforced.
- Testimony coverage and responsibility attribution predicates are available for a future
  call site. They are not wired to TII/KAE because those current paths do not provide a
  trusted required-topic set or host-verified knowledge/authority/capability/intent evidence.
- Adjudication symmetry remains a metamorphic test, not a runtime decision rule.

These contracts do not conflate provenance, source trust, or claim truth. Disclosure
authorization is not evidence of truth or permission to execute an action.
