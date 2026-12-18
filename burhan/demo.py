"""Interactive terminal demo for the deterministic Burhan Brain API."""

from __future__ import annotations

import json

from burhan import Brain


def main() -> None:
    brain = Brain(personality="cautious guard")
    event = input("Describe an event for the NPC: ")
    brain.observe(event)
    decision = brain.think()

    print("\nNPC reasoning:")
    for step in decision["reasoning"]:
        print(f"- {step}")
    print("\nDecision:")
    print(json.dumps(decision, indent=2, ensure_ascii=False))

    brain.act(decision)
    print("\nAudit trail:")
    print(json.dumps(brain.audit_trail(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
