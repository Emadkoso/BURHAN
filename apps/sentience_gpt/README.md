# SENTIENCE for GPT — local prototype

A local chat UI that wraps a host-provided LLM with SENTIENCE UniversalAgentBrain and persistent TII memory.

## Provider configuration

Set exactly one server-side API key. The prototype supports these OpenAI-compatible endpoints and auto-selects in this order: Cerebras, OpenRouter, Gemini, OpenAI. Override with `SENTIENCE_LLM_PROVIDER=cerebras|openrouter|gemini|openai`.

- Cerebras: `CEREBRAS_API_KEY`, optional `CEREBRAS_MODEL` (default `gpt-oss-120b`), `CEREBRAS_BASE_URL` (default `https://api.cerebras.ai/v1`)
- OpenRouter: `OPENROUTER_API_KEY`, optional `OPENROUTER_MODEL`, `OPENROUTER_BASE_URL`
- Gemini OpenAI-compatible endpoint: `GEMINI_API_KEY`, optional `GEMINI_MODEL`, `GEMINI_BASE_URL`
- OpenAI: `OPENAI_API_KEY`, optional `OPENAI_MODEL`, `OPENAI_BASE_URL`
- Custom OpenAI-compatible server: `SENTIENCE_LLM_API_KEY`, `SENTIENCE_LLM_BASE_URL`, `SENTIENCE_LLM_MODEL`

Keys are read from the server process environment. They are never sent to the browser or committed to Git. Do not paste API keys into source files.

## Optional multilingual retrieval

The app uses lexical retrieval by default. To enable local semantic+lexical retrieval, install the optional `sentence-transformers` package and set `SENTIENCE_EMBEDDING_MODEL_PATH` to an already-downloaded local multilingual sentence-transformer directory (for example, a compatible multilingual MiniLM model). This app never downloads model weights; loading is lazy and local-only. If the directory, package, or model is unavailable, Agent Brain falls back to lexical retrieval and reports a warning. Do not set this variable to a remote model name or URL.

## Run

From the repository root:

```sh
# Linux/macOS
export CEREBRAS_API_KEY="your-key"
export CEREBRAS_MODEL="gpt-oss-120b"
export SENTIENCE_LLM_PROVIDER="cerebras"
python -m apps.sentience_gpt.server
```

PowerShell:

```powershell
$env:CEREBRAS_API_KEY="your-key"
$env:CEREBRAS_MODEL="gpt-oss-120b"
$env:SENTIENCE_LLM_PROVIDER="cerebras"
python -m apps.sentience_gpt.server
```

Open http://127.0.0.1:8765.

The app uses only the Python standard library plus SENTIENCE's existing package unless optional local embeddings are configured. Memory is persisted beneath `apps/sentience_gpt/data/` and isolated by a random browser session identifier.

## Safety and deployment boundary

This is a local proof of integration, not a hosted multi-user service. It binds to localhost only, has no public authentication system, and intentionally exposes no model tools. Before deployment, add authenticated identity, CSRF protection, per-user quotas, secret management, retention/deletion controls, HTTPS, and operational monitoring. The model response is not treated as verified evidence.
