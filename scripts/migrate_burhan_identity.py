#!/usr/bin/env python3
"""One-shot, GUID-preserving migration from the retired product name to BURHAN.

Run only on the dedicated migration branch. Legal notices and the release
changelog are intentionally preserved. Unity .meta contents are never edited.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD = (("SENTIENCE", "BURHAN"), ("Sentience", "Burhan"), ("sentience", "burhan"))
SCRIPT_PATH = "scripts/migrate_burhan_identity.py"
AUDIT_PATH = "docs/BURHAN_IDENTITY_MIGRATION_AUDIT.md"
CHANGELOG_NAMES = {"CHANGELOG.md", "CHANGELOG"}
LEGAL_NAMES = {"LICENSE", "NOTICE", "LICENSE.txt", "NOTICE.txt"}
NEGATIVE_TEST = "tests/test_burhan_identity.py"


def tracked_paths() -> list[str]:
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    return [p.decode("utf-8") for p in raw.split(b"\0") if p and not p.startswith(b".github/workflows/")]


def replace_identity(value: str) -> str:
    for old, new in OLD:
        value = value.replace(old, new)
    return value


def should_preserve_content(path: str) -> bool:
    name = Path(path).name
    return (
        path in {SCRIPT_PATH, AUDIT_PATH, NEGATIVE_TEST}
        or name in CHANGELOG_NAMES
        or name in LEGAL_NAMES
        or name.endswith(".meta")
    )


def update_content(path: str) -> None:
    if should_preserve_content(path):
        return
    file_path = ROOT / path
    try:
        raw = file_path.read_bytes()
        if b"\0" in raw:
            return
        source = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return

    # Keep the deliberate negative import assertion intact.
    marker = "__BURHAN_LEGACY_IMPORT_SENTINEL__"
    if path == NEGATIVE_TEST:
        source = source.replace('"sentience"', marker).replace("'sentience'", marker)

    updated = replace_identity(source)
    updated = updated.replace('__old_name__ = "burhan"\n', "")
    updated = updated.replace("__old_name__ = 'burhan'\n", "")

    if path == NEGATIVE_TEST:
        updated = updated.replace(marker, '"sentience"')

    if updated != source:
        file_path.write_text(updated, encoding="utf-8", newline="")


def rename_paths(paths: list[str]) -> int:
    candidates = []
    for old_path in paths:
        new_path = replace_identity(old_path)
        if new_path != old_path:
            candidates.append((old_path, new_path))

    # Deepest paths first; preserve each adjacent Unity .meta file and GUID.
    for old_path, new_path in sorted(candidates, key=lambda item: item[0].count("/"), reverse=True):
        src, dst = ROOT / old_path, ROOT / new_path
        if not src.exists():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            raise RuntimeError(f"Refusing to overwrite existing path: {new_path}")
        subprocess.check_call(["git", "mv", "--", old_path, new_path], cwd=ROOT)
    return len(candidates)


def main() -> None:
    if os.environ.get("GITHUB_REF_NAME") != "refactor/complete-burhan-identity-migration":
        raise SystemExit("Refusing to run outside the dedicated migration branch.")

    paths = tracked_paths()
    for path in paths:
        if (ROOT / path).is_file():
            update_content(path)

    renamed = rename_paths(paths)
    subprocess.check_call(["git", "add", "-A"], cwd=ROOT)
    changed = subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True)
    if not changed.strip():
        print("BURHAN identity migration: no changes required.")
        return

    subprocess.check_call(["git", "config", "user.name", "github-actions[bot]"], cwd=ROOT)
    subprocess.check_call(
        ["git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"],
        cwd=ROOT,
    )
    subprocess.check_call(
        ["git", "commit", "-m", "refactor: complete BURHAN product identity migration"],
        cwd=ROOT,
    )
    subprocess.check_call(["git", "push", "origin", "HEAD"], cwd=ROOT)
    print(f"BURHAN migration committed; renamed {renamed} tracked paths.")
    print("Unity .meta contents/GUIDs, legal notices, changelog, and explicit negative import test were preserved.")


if __name__ == "__main__":
    main()
