#!/usr/bin/env python3
"""Build a customer-facing private pilot ZIP from a verified wheel and approved docs.

This script does not publish, upload, or include source archives.
"""
from __future__ import annotations

import argparse
import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = [
    "commercial/launch/CUSTOMER_QUICKSTART.md",
    "commercial/launch/PILOT_OFFER.md",
    "commercial/launch/PILOT_OPERATOR_CHECKLIST.md",
    "commercial/launch/PILOT_ACCEPTANCE_REPORT_TEMPLATE.md",
    "commercial/launch/SUPPORT_AND_LIMITATIONS.md",
    "commercial/launch/PRODUCT_BRIEF.md",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--wheel", required=True, help="Path to the already-built burhan 2.0.0 wheel")
    parser.add_argument("--output", default="dist-private-pilot/BURHAN_Portable_Memory_SDK_2.0.0_PILOT.zip")
    args = parser.parse_args()

    wheel = Path(args.wheel).resolve()
    output = Path(args.output).resolve()

    if not wheel.is_file() or wheel.name != "burhan-2.0.0-py3-none-any.whl":
        raise SystemExit("Expected an existing burhan-2.0.0-py3-none-any.whl")
    missing = [p for p in DOCS if not (ROOT / p).is_file()]
    if missing:
        raise SystemExit("Missing required customer documents:\n" + "\n".join(missing))
    if output.exists():
        raise SystemExit(f"Refusing to overwrite existing output: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)

    entries = [(wheel, wheel.name)] + [(ROOT / p, Path(p).name) for p in DOCS]
    manifest_lines = [
        "BURHAN Portable Memory SDK 2.0.0 — Private Pilot Bundle",
        "Status: private technical preview; not general availability.",
        "The source distribution and repository source are intentionally excluded.",
        "",
        "SHA-256:",
    ]
    for path, _ in entries:
        manifest_lines.append(f"{sha256(path)}  {path.name}")
    manifest = "\n".join(manifest_lines) + "\n"

    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for path, arcname in entries:
            archive.write(path, arcname)
        archive.writestr("SHA256SUMS.txt", manifest)

    with zipfile.ZipFile(output, "r") as archive:
        bad = archive.testzip()
        if bad:
            output.unlink(missing_ok=True)
            raise SystemExit(f"ZIP integrity check failed at: {bad}")

    print(f"PACKAGE: {output}")
    print(f"SIZE: {output.stat().st_size}")
    print(f"SHA-256: {sha256(output)}")
    print("ZIP INTEGRITY: PASS")
    print("CONTENTS:")
    with zipfile.ZipFile(output, "r") as archive:
        for name in archive.namelist():
            print(name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
