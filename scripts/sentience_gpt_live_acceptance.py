#!/usr/bin/env python3
"""Run the four live acceptance checks for the local SENTIENCE GPT app.

Requires a live provider key (CEREBRAS_API_KEY, OPENROUTER_API_KEY,
OPENAI_API_KEY, GEMINI_API_KEY, or generic compatible endpoint) and makes
four small live chat requests. The key is never printed or written to disk.
"""
from __future__ import annotations

import http.cookiejar
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_ready(base_url: str, process: subprocess.Popen) -> None:
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("SENTIENCE server exited before becoming ready.")
        try:
            with urllib.request.urlopen(base_url + "/api/health", timeout=2) as response:
                payload = json.loads(response.read().decode("utf-8"))
                if payload.get("status") == "ready":
                    return
        except (OSError, urllib.error.URLError):
            time.sleep(0.5)
    raise TimeoutError("SENTIENCE server did not become ready within 45 seconds.")


def start_server(env: dict[str, str], port: int) -> subprocess.Popen:
    process = subprocess.Popen(
        [sys.executable, "-m", "apps.sentience_gpt.server"],
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    wait_ready(f"http://127.0.0.1:{port}", process)
    return process


def stop_server(process: subprocess.Popen) -> None:
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def make_client() -> urllib.request.OpenerDirector:
    jar = http.cookiejar.CookieJar()
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def send(opener: urllib.request.OpenerDirector, base_url: str, message: str) -> dict:
    request = urllib.request.Request(
        base_url + "/api/chat",
        data=json.dumps({"message": message}, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with opener.open(request, timeout=90) as response:
        return json.loads(response.read().decode("utf-8"))


def require_name(payload: dict, label: str) -> None:
    answer = str(payload.get("response", ""))
    if "رعود" not in answer:
        raise AssertionError(f"{label}: expected the recalled cat name in the answer.")
    if payload.get("error"):
        raise AssertionError(f"{label}: application returned an error.")


def main() -> int:
    if not (os.getenv("CEREBRAS_API_KEY") or os.getenv("OPENROUTER_API_KEY")
            or os.getenv("OPENAI_API_KEY") or os.getenv("GEMINI_API_KEY")
            or os.getenv("SENTIENCE_LLM_API_KEY")):
        raise SystemExit("A live provider key is required; no live tests were run.")

    port = free_port()
    base_url = f"http://127.0.0.1:{port}"
    with tempfile.TemporaryDirectory(prefix="sentience-gpt-live-") as data_dir:
        env = os.environ.copy()
        env["SENTIENCE_GPT_HOST"] = "127.0.0.1"
        env["SENTIENCE_GPT_PORT"] = str(port)
        env["SENTIENCE_GPT_DATA_DIR"] = str(Path(data_dir) / "memory")
        env.setdefault("SENTIENCE_LLM_PROVIDER", "cerebras")
        env.setdefault("CEREBRAS_MODEL", "gpt-oss-120b")

        process = start_server(env, port)
        try:
            owner = make_client()
            with owner.open(base_url + "/", timeout=10):
                pass

            saved = send(owner, base_url, "اسم قطتي رعود")
            require_name(saved, "Test 1 — Arabic fact acknowledgement")
            print("PASS 1/4 — Arabic fact was acknowledged.")

            stop_server(process)
            process = start_server(env, port)
            recalled = send(owner, base_url, "ما اسم قطتي؟")
            require_name(recalled, "Test 2 — recall after server restart")
            print("PASS 2/4 — The fact survived a server restart.")

            isolated = make_client()
            with isolated.open(base_url + "/", timeout=10):
                pass
            other_session = send(isolated, base_url, "ما اسم قطتي؟")
            other_answer = str(other_session.get("response", ""))
            hits = other_session.get("memory_hits")
            if hits is None or int(hits) != 0 or "رعود" in other_answer:
                raise AssertionError(
                    "Test 3 — New session was not demonstrably isolated "
                    "(expected zero memory hits and no leaked name)."
                )
            print("PASS 3/4 — A fresh session did not retrieve the other session's fact.")

            english = send(owner, base_url, "What is my cat's name?")
            require_name(english, "Test 4 — English paraphrase recall")
            print("PASS 4/4 — English question retrieved the Arabic-stored fact.")
        finally:
            stop_server(process)

    print("LIVE ACCEPTANCE RESULT: 4/4 passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
