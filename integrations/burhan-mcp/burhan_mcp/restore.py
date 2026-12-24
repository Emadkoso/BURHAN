"""Offline restore utility for an encrypted BURHAN recovery bundle.

Usage:
    BURHAN_BACKUP_PRIVATE_KEY_B64='<offline private key>' \
      python -m burhan_mcp.restore bundle.brh ./burhan-restored

The private key is read only from the process environment and is never logged.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

from burhan_mcp.backup import restore_backup_to_directory


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify and restore a BURHAN encrypted backup")
    parser.add_argument("bundle", type=Path, help="Path to burhan-recovery.brh")
    parser.add_argument("destination", type=Path, help="New or empty destination directory")
    args = parser.parse_args()

    private_key = os.environ.get("BURHAN_BACKUP_PRIVATE_KEY_B64", "")
    if not private_key:
        parser.error("BURHAN_BACKUP_PRIVATE_KEY_B64 must be set in the local environment")
    try:
        restored = restore_backup_to_directory(
            args.bundle.read_bytes(), private_key, args.destination
        )
    except Exception as exc:
        print(f"BURHAN restore failed: {type(exc).__name__}", file=sys.stderr)
        return 1
    print(f"Verified BURHAN recovery files restored to: {restored}")
    print("Review the files and stop the service before manually replacing live storage.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
