# SENTIENCE for GPT — architecture and acceptance

## Product boundary

The prototype uses an externally hosted language model for natural-language understanding and response generation. SENTIENCE remains the cognitive middleware: TII-backed memory, retrieval, provenance-aware context, and bounded orchestration. It does not train, replace, or modify the LLM.

## Request flow

1. Browser submits a text message to the local HTTP server.
2. Server assigns the request to a random, browser-session-scoped memory namespace.
3. UniversalAgentBrain retrieves relevant persisted TII context before recording the current turn.
4. The configured OpenAI-compatible chat endpoint generates the natural-language response.
5. UniversalAgentBrain records the turn and persists memory; the browser receives response text and retrieval diagnostics.

## Provider configuration

The local prototype can select OpenRouter, Gemini's OpenAI-compatible endpoint, or OpenAI using server-side environment variables. A custom OpenAI-compatible endpoint is also supported. The key is never sent to the browser or committed to source control. A GitHub Actions secret is not automatically available to a developer's local process; the operator must configure the corresponding environment variable at runtime.

## Current limitations

- Localhost-only; not a public hosted service.
- No tools or external actions enabled in the first prototype.
- No streaming response yet.
- No user sign-in, account recovery, or cross-device memory.
- No controls UI for reviewing, exporting, or deleting memories yet.
- The LLM output is model-generated content, not independently verified evidence.
- Semantic embeddings are not configured by this app; retrieval mode follows the existing Agent Brain configuration (lexical unless an embedding callback is provided).

## Acceptance checklist

- [ ] Provider configuration unit tests pass.
- [ ] A live API round-trip succeeds with a configured provider.
- [ ] A fact entered in one turn is recalled in a later turn after server restart.
- [ ] Two browser sessions cannot retrieve one another's memory.
- [ ] Arabic and English paraphrase recall is evaluated.
- [ ] Model output cannot promote an unsupported claim into verified evidence.
- [ ] Memory inspection, export, and deletion controls are implemented before wider user testing.
- [ ] Public deployment security review is completed before binding beyond localhost.
