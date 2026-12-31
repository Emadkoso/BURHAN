"""Paired Cerebras baseline vs BURHAN; unscored pilot."""
import json
import time
import os
import urllib.request
import urllib.error
from pathlib import Path
from burhan.universal_agent import UniversalAgentBrain
from experiments.gemini_burhan_pilot import QUESTIONS

def cerebras(messages):
    key = os.environ.get("CEREBRAS_API_KEY", "")
    if not key:
        raise RuntimeError("CEREBRAS_API_KEY is not configured")
    body = {"model": os.environ.get("CEREBRAS_MODEL", "gpt-oss-120b"),
            "messages": messages, "temperature": 0}
    req = urllib.request.Request("https://api.cerebras.ai/v1/chat/completions",
        data=json.dumps(body).encode(), method="POST",
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=90) as response:
                data = json.load(response)
            break
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < 5:
                delay = min(120, max(15 * (2 ** attempt), 1))
                print("Rate limited; retrying in %s seconds" % delay, flush=True)
                time.sleep(delay)
                continue
            raise RuntimeError("Cerebras HTTP status %s" % exc.code) from None
        except urllib.error.URLError:
            raise RuntimeError("Cerebras connection failed") from None
    choices = data.get("choices", [])
    result = choices[0].get("message", {}).get("content") if choices else None
    if not isinstance(result, str) or not result.strip():
        raise RuntimeError("Cerebras returned no text")
    return result

def main():
    if not os.environ.get("CEREBRAS_API_KEY"):
        raise RuntimeError("CEREBRAS_API_KEY is not configured")
    rows = []
    for i, question in enumerate(QUESTIONS):
        baseline = cerebras([{"role": "user", "content": question}])
        agent = UniversalAgentBrain(model=cerebras, max_tool_calls=0)
        result = agent.run(question)
        rows.append({"id": i + 1, "question": question, "baseline": baseline,
                     "burhan": result["response"], "model_calls": result["model_calls"],
                     "tool_events": result["tool_events"]})
    Path("cerebras-pilot-results.json").write_text(json.dumps({
        "model": os.environ.get("CEREBRAS_MODEL", "gpt-oss-120b"),
        "status": "pilot_unscored", "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Pilot complete; independent review required.")

if __name__ == "__main__":
    main()
