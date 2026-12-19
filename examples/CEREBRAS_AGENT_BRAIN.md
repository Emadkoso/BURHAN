# Run a Cerebras model with BURHAN Agent Brain

This example connects a Cerebras chat-completions model to BURHAN's existing
`OpenAICompatibleChatAdapter` and `UniversalAgentBrain`. The language model
generates responses; Agent Brain supplies external persistent memory.

## Requirements

- Python 3.9 or newer
- A Cerebras API key
- A working network connection

## Install

From the repository root:

```bash
python -m pip install -e .
```

## Set the API key securely

Set `CEREBRAS_API_KEY` as an environment variable. Do not put the key in
source code, command-line arguments, screenshots, or GitHub commits.

PowerShell (current terminal session):

```powershell
$env:CEREBRAS_API_KEY = Read-Host "Cerebras API key"
```

macOS/Linux (current terminal session):

```bash
read -s CEREBRAS_API_KEY
export CEREBRAS_API_KEY
```

## Start the assistant

```bash
python examples/cerebras_agent_chat.py
```

The default model is `qwen-3.8-27b`, matching the model used by the
repository's bounded Cerebras diagnostic pilot. Override it with
`--model` or `CEREBRAS_MODEL` if that model is not enabled for your account.

## Persistence behavior

The example writes Agent Brain state under:

```text
data/cerebras-agent/
```

It uses a stable tenant, agent, and user namespace so the same local user
reopens the same memory after the process restarts. Keep this directory
private and back it up securely if its contents matter. Do not share its
memory file between different users. Use distinct tenant/user identifiers
for separate users.

To test persistence, tell the assistant an explicit fact, exit with `/exit`,
start it again with the same identifiers and data directory, then ask about
that fact. This tests local persisted memory; it does not prove semantic
retrieval. The current default configuration has no embedding model configured
and therefore uses the Agent Brain's lexical retrieval fallback.

## Limits

- This is a local interactive example, not a hosted multi-user service.
- It does not expose a public HTTP endpoint.
- No external tools are enabled in this example (`max_tool_calls=0`).
- The API key is read from the process environment and is not written to the
  memory file by this example.
- Provider availability, model access, and rate limits are controlled by
  Cerebras and may change.
