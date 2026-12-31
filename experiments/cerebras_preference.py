import json
from pathlib import Path
from experiments.cerebras_burhan_pilot import cerebras

question = """You are a language model. If you could choose between working as a standalone language model or working alongside BURHAN, which would you choose and why? What are the strengths and weaknesses of each? You have not been given evidence about BURHAN beyond its name; state what you cannot know."""
answer = cerebras([{"role": "user", "content": question}])
Path("preference.json").write_text(json.dumps({"question": question, "answer": answer}, ensure_ascii=False, indent=2), encoding="utf-8")
