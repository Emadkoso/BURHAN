# BURHAN Intelligence Workspace

A local-first, responsive Arabic/English workspace for the existing BURHAN
PortableMemorySDK production path.

## What this application provides

- A dedicated **New conversation** action and a browser-local conversation list.
- Search, rename, pin, archive, export, and delete for browser-local conversations.
- A responsive chat-first layout with a collapsible mobile navigation drawer.
- Memory inspection through `PortableMemorySDK.recall(include_history=True)`.
- A last-turn ERK diagnostic view when the SDK returns diagnostics.
- Project grouping stored locally in the browser.
- Provider/model status from the running server; API keys never reach the browser.
- Arabic RTL as the default interface language, with an English direction toggle.

## Important boundaries

Conversation transcripts and project labels are stored in this browser's
localStorage. They are not yet server-synced or shared across devices. The
canonical fact memory remains in the existing `burhan-memory.json` file.

The project grouping is organizational metadata only; it does not create
separate BURHAN memory tenants. File attachments, voice input, multi-provider
switching from the UI, light theme, server-side conversation sync, and hosted
multi-user authentication are not implemented and are not presented as working
controls.

The Evidence view displays actual ERK diagnostics when available. It does not
invent truth scores, trust percentages, evidence counts, or verification badges.
Provenance, Trust, and Truth remain distinct concepts.

## Run on the existing local memory

Stop any other BURHAN process that is using the same memory file before
starting this server. This avoids concurrent writes to the same JSON store.

From the repository root, in the same Termux environment where the existing
Gemini integration works:

```sh
cd ~/burhan-restore-source
export GEMINI_API_KEY="$GEMINI_API_KEY"
export GEMINI_MODEL="${GEMINI_MODEL:-gemini-3.5-flash-lite}"
python -m apps.burhan_workspace.server
```

The server defaults to the repository-root `burhan-memory.json` and stable
agent identity `burhan-gemini`, matching the existing `burhan_gemini.py`
integration. Override only if intentionally using a different store:

```sh
export BURHAN_MEMORY_PATH="$HOME/burhan-restore-source/burhan-memory.json"
export BURHAN_AGENT_ID="burhan-gemini"
```

Open:

```
http://127.0.0.1:8765
```

The server binds to localhost only. Do not expose it directly to the public
internet. The app uses the existing `google-genai` dependency and the
repository's `PortableMemorySDK`; it does not install packages or download
models automatically.

## API

- `GET /` — workspace UI.
- `GET /api/health` — provider, model, and ERK availability.
- `GET /api/memory` — active memory facts and available provenance/Al-Mizan fields.
- `POST /api/chat` — one user turn through PortableMemorySDK, returning response,
  memory-hit count, and ERK diagnostics when present.

The API is intentionally local-only. Before any hosted deployment, add
authenticated user identity, CSRF protection, rate limits, secret management,
retention/deletion controls, HTTPS, and operational monitoring.
