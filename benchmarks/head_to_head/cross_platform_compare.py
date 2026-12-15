"""Compare exact semantic fingerprints from all required platform runners."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REQUIRED_PLATFORMS = {"linux-x86_64", "linux-arm64", "macos-arm64"}
REQUIRED_SYSTEMS = {"sentience", "thespis", "ghost"}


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


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", required=True)
    parser.add_argument("--report", required=True)
    args = parser.parse_args()

    packets = {}
    errors = []
    for path in sorted(Path(args.input_dir).glob("cross-platform-parity-*.json")):
        try:
            packet = json.loads(path.read_text(encoding="utf-8"))
            platform_id = packet["runner"]["platform_id"]
            if platform_id in packets:
                errors.append(f"duplicate platform artifact: {platform_id}")
            packets[platform_id] = packet
        except Exception as exc:
            errors.append(f"{path.name}: invalid artifact: {exc}")

    missing = REQUIRED_PLATFORMS - set(packets)
    extra = set(packets) - REQUIRED_PLATFORMS
    if missing:
        errors.append("missing platform artifacts: " + ", ".join(sorted(missing)))
    if extra:
        errors.append("unexpected platform artifacts: " + ", ".join(sorted(extra)))

    report = {
        "protocol": "SENTIENCE-cross-platform-parity-v1",
        "status": "pass",
        "platforms": sorted(packets),
        "systems": {},
        "errors": errors,
    }

    reference = packets.get("linux-x86_64")
    for system in sorted(REQUIRED_SYSTEMS):
        system_report = {"status": "not_verified", "fingerprints": {}, "first_difference": None}
        if reference and system in reference.get("systems", {}):
            ref_item = reference["systems"][system]
            system_report["fingerprints"]["linux-x86_64"] = ref_item.get("semantic_sha256")
            ref_payload = ref_item.get("semantic_payload")
            comparable = True
            for platform_id in sorted(REQUIRED_PLATFORMS - {"linux-x86_64"}):
                packet = packets.get(platform_id)
                item = packet.get("systems", {}).get(system) if packet else None
                if not item:
                    comparable = False
                    continue
                system_report["fingerprints"][platform_id] = item.get("semantic_sha256")
                difference = _first_difference(ref_payload, item.get("semantic_payload"))
                if difference:
                    comparable = False
                    system_report["first_difference"] = {
                        "platform": platform_id,
                        "path": difference,
                    }
            if comparable and len(system_report["fingerprints"]) == len(REQUIRED_PLATFORMS):
                hashes = set(system_report["fingerprints"].values())
                if len(hashes) == 1:
                    system_report["status"] = "pass"
                else:
                    system_report["status"] = "fail"
                    errors.append(system + ": semantic fingerprints differ")
            elif system_report["first_difference"]:
                system_report["status"] = "fail"
                errors.append(system + ": semantic payload differs at " + system_report["first_difference"]["path"])
        report["systems"][system] = system_report

    if errors or any(item["status"] != "pass" for item in report["systems"].values()):
        report["status"] = "fail" if any(item["status"] == "fail" for item in report["systems"].values()) else "not_verified"

    Path(args.report).parent.mkdir(parents=True, exist_ok=True)
    Path(args.report).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
