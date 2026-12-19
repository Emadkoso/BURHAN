"""Interactive Cerebras chat backed by BURHAN Agent Brain.

The model provides language generation; BURHAN owns persistent external memory.
Set CEREBRAS_API_KEY in the environment before running this example.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

from burhan import OpenAICompatibleChatAdapter, UniversalAgentBrain


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=os.environ.get("CEREBRAS_MODEL", "qwen-3.8-27b"))
    parser.add_argument("--base-url", default=os.environ.get(
        "CEREBRAS_BASE_URL", "https://api.cerebras.ai/v1"
    ))
    parser.add_argument("--data-dir", default="data/cerebras-agent")
    parser.add_argument("--tenant-id", default=os.environ.get("BURHAN_TENANT_ID", "local"))
    parser.add_argument("--agent-id", default=os.environ.get("BURHAN_AGENT_ID", "cerebras-assistant"))
    parser.add_argument("--user-id", default=os.environ.get("BURHAN_USER_ID", "default-user"))
    parser.add_argument("--max-tokens", type=int, default=512)
    parser.add_argument("--requests-per-minute", type=int, default=10)
    parser.add_argument("--request-interval", type=float, default=1.0)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    api_key = os.environ.get("CEREBRAS_API_KEY")
    if not api_key:
        raise SystemExit(
            "CEREBRAS_API_KEY is not set. Set it as an environment variable; "
            "never paste it into source code or commit it to Git."
        )
    if args.max_tokens < 1 or args.requests_per_minute < 1:
        raise SystemExit("Token and request limits must be positive.")
    if args.request_interval < 0:
        raise SystemExit("--request-interval cannot be negative.")

    data_dir = Path(args.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    persistence_path = data_dir / "agent-memory.json"

    model = OpenAICompatibleChatAdapter(
        base_url=args.base_url,
        model=args.model,
        api_key=api_key,
        timeout=45.0,
        min_request_interval_seconds=args.request_interval,
        temperature=0.0,
        max_tokens=args.max_tokens,
        max_retries=0,
    )
    brain = UniversalAgentBrain(
        model=model,
        persistence_path=str(persistence_path),
        tenant_id=args.tenant_id,
        agent_id=args.agent_id,
        user_id=args.user_id,
        max_tool_calls=0,
        max_requests_per_minute=args.requests_per_minute,
        max_estimated_tokens_per_run=12000,
    )

    print("BURHAN Agent Brain + Cerebras")
    print(f"Model: {args.model}")
    print(f"Persistent memory: {persistence_path.resolve()}")
    print("Memory is stored locally and reloaded when this program starts.")
    print("Type /exit to quit. Do not enter passwords, API keys, or other secrets.")

    while True:
        try:
            user_text = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nSession ended.")
            return 0
        if user_text.lower() in {"/exit", "/quit"}:
            print("Session ended. Agent Brain has persisted completed turns.")
            return 0
        if not user_text:
            continue
        try:
            result = brain.run(user_text)
        except Exception as exc:  # Provider errors are surfaced without retry loops.
            print(f"Agent error ({type(exc).__name__}): {exc}")
            continue
        print("\nAssistant:", result.get("response", ""))
        print("Memory hits:", result.get("memory_hits", 0))
        diagnostics = result.get("memory_recall_diagnostics", [])
        if diagnostics:
            modes = sorted({
                str(item.get("retrieval_mode"))
                for item in diagnostics
                if isinstance(item, dict) and item.get("retrieval_mode")
            })
            if modes:
                print("Retrieval diagnostics:", ", ".join(modes))


if __name__ == "__main__":
    raise SystemExit(main())
