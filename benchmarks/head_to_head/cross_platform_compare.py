"""Compare exact state and decision fingerprints from required platform runners."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

# Apple Silicon is deliberately deferred; current gate requires both Linux architectures.
REQUIRED_PLATFORMS = {"linux-x86_64", "linux-arm64"}
REQUIRED_SYSTEMS = {"sentience", "thespis", "ghost"}
DECISION_OUT_OF_SCOPE = {"ghost"}


def _first_difference(left, right, path="$"):
    if type(left) is not type(right):
        return path + " (type mismatch)"
    if isinstance(left, dict):
        if set(left) != set(right):
            return path + " (keys differ)"
        for key in sorted(left):
            found = _first_difference(left[key], right[key], path + "." + key)
            if found:
                return found
        return None
    if isinstance(left, list):
        if len(left) != len(right):
            return path + " (length differs)"
        for index, (a, b) in enumerate(zip(left, right)):
            found = _first_difference(a, b, f"{path}[{index}]")
            if found:
                return found
        return None
    return None if left == right else path + " (value differs)"


def _compare_surface(packets, system, surface):
    reference = packets.get("linux-x86_64")
    result = {"status": "not_verified", "fingerprints": {}, "first_difference": None}
    if not reference or system not in reference.get("systems", {}):
        return result
    reference_item = reference["systems"][system]
    reference_payload = reference_item["semantic_payload"][surface]
    hash_key = "state_sha256" if surface == "state" else "decision_sha256"
    result["fingerprints"]["linux-x86_64"] = reference_item[hash_key]
    complete = True
    for platform_id in sorted(REQUIRED_PLATFORMS - {"linux-x86_64"}):
        packet = packets.get(platform_id)
        item = packet.get("systems", {}).get(system) if packet else None
        if not item:
            complete = False
            continue
        result["fingerprints"][platform_id] = item[hash_key]
        difference = _first_difference(reference_payload, item["semantic_payload"][surface])
        if difference:
            result["first_difference"] = {"platform": platform_id, "path": difference}
    if result["first_difference"]:
        result["status"] = "fail"
    elif complete and len(result["fingerprints"]) == len(REQUIRED_PLATFORMS):
        result["status"] = "pass" if len(set(result["fingerprints"].values())) == 1 else "fail"
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", required=True)
    parser.add_argument("--report", required=True)
    args = parser.parse_args()

    packets = {}
    errors = []
    structural_failures = []
    for path in sorted(Path(args.input_dir).glob("cross-platform-parity-*.json")):
        try:
            packet = json.loads(path.read_text(encoding="utf-8"))
            platform_id = packet["runner"]["platform_id"]
            if platform_id in packets:
                message = f"duplicate platform artifact: {platform_id}"
                errors.append(message)
                structural_failures.append(message)
            packets[platform_id] = packet
        except Exception as exc:
            message = f"{path.name}: invalid artifact: {exc}"
            errors.append(message)
            structural_failures.append(message)

    missing = REQUIRED_PLATFORMS - set(packets)
    extra = set(packets) - REQUIRED_PLATFORMS
    if missing:
        errors.append("missing platform artifacts: " + ", ".join(sorted(missing)))
    if extra:
        message = "unexpected platform artifacts: " + ", ".join(sorted(extra))
        errors.append(message)
        structural_failures.append(message)

    report = {
        "protocol": "SENTIENCE-cross-platform-parity-v1.1-linux",
        "status": "pass",
        "platforms": sorted(packets),
        "systems": {},
        "errors": errors,
    }
    for system in sorted(REQUIRED_SYSTEMS):
        state = _compare_surface(packets, system, "state")
        decision = (
            {"status": "out_of_scope", "note": "Ghost has no native NPC decision policy."}
            if system in DECISION_OUT_OF_SCOPE
            else _compare_surface(packets, system, "decision")
        )
        report["systems"][system] = {
            "state_parity": state,
            "decision_parity": decision,
        }
        if state["status"] == "fail":
            errors.append(system + ": state parity failed")
        if decision["status"] == "fail":
            errors.append(system + ": decision parity failed")

    report["errors"] = errors
    statuses = [
        surface["status"]
        for system_result in report["systems"].values()
        for surface in (system_result["state_parity"], system_result["decision_parity"])
    ]
    if "fail" in statuses or structural_failures:
        report["status"] = "fail"
    elif missing or any(status == "not_verified" for status in statuses):
        report["status"] = "not_verified"

    Path(args.report).parent.mkdir(parents=True, exist_ok=True)
    Path(args.report).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
