#!/usr/bin/env python3
"""Maintain and assemble the SENTIENCE Unity package (UPM).

Unity ignores any asset inside an immutable package (installed from a git
URL or a tarball) that has no ``.meta`` file, so every file and folder in the
package needs one. Native plug-ins also need per-platform import settings so
that each editor and player loads only the library built for it.

Subcommands
-----------
metas --check
    Fail if any package file or folder lacks a .meta, if any .meta has no
    asset, or if two .meta files share a GUID.
metas --write
    Create missing .meta files for scripts, assembly definitions, folders and
    text files with deterministic GUIDs. Existing .meta files are never
    changed. Native plug-ins are refused: they need a hand-written
    PluginImporter .meta with platform settings.
assemble
    Copy the package, add the native libraries built by CI for Linux, Windows
    and macOS together with their platform .meta files, verify the result and
    optionally write an npm-style tarball for "Add package from tarball".
unitypackage
    Turn an assembled package into a classic ``.unitypackage`` (the format
    used by "Assets > Import Package > Custom Package" and the Asset Store).
    It imports under ``Assets/SentienceCognitiveAI`` and keeps every GUID
    and PluginImporter setting from the package's ``.meta`` files. The
    samples are included under ``Samples/`` so they can be unticked in the
    import dialog. No Unity installation or licence is needed to build it.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import shutil
import sys
import tarfile
from pathlib import Path
from typing import Dict, Iterable, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
UNITY_ROOT = REPO_ROOT / "sentience" / "bridges" / "unity"
PACKAGE_DIR = UNITY_ROOT / "SentienceCognitiveAI"
PLUGIN_METAS_DIR = UNITY_ROOT / "native_plugin_metas"
GUID_NAMESPACE = "com.entity8.sentience-cognitive-ai"

NATIVE_SUFFIXES = {".so", ".dll", ".dylib", ".bundle", ".a", ".lib"}

# Package-relative destination of each platform's native library.
PLUGIN_DESTINATIONS: Dict[str, str] = {
    "linux": "Plugins/x86_64/libsentience_core.so",
    "windows": "Plugins/Windows/x86_64/sentience_core.dll",
    "macos": "Plugins/macOS/libsentience_core.dylib",
}

_TRAILER = "  userData: \n  assetBundleName: \n  assetBundleVariant: \n"


def _is_hidden(rel: Path) -> bool:
    # Unity skips names that start with "." or end with "~" (e.g. Samples~).
    return any(part.startswith(".") or part.endswith("~") for part in rel.parts)


def _assets(package: Path) -> List[Path]:
    found = []
    for path in sorted(package.rglob("*")):
        rel = path.relative_to(package)
        if _is_hidden(rel) or path.suffix == ".meta":
            continue
        found.append(rel)
    return found


def deterministic_guid(rel: Path) -> str:
    key = f"{GUID_NAMESPACE}/{rel.as_posix()}".encode("utf-8")
    return hashlib.md5(key).hexdigest()


def meta_text(rel: Path, is_dir: bool) -> str:
    guid = deterministic_guid(rel)
    head = f"fileFormatVersion: 2\nguid: {guid}\n"
    if is_dir:
        return head + "folderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n" + _TRAILER
    suffix = rel.suffix.lower()
    if suffix in NATIVE_SUFFIXES:
        raise ValueError(
            f"{rel}: native plug-ins need a hand-written PluginImporter .meta "
            "with platform settings; not generating one."
        )
    if suffix == ".cs":
        return head + (
            "MonoImporter:\n  externalObjects: {}\n  serializedVersion: 2\n"
            "  defaultReferences: []\n  executionOrder: 0\n  icon: {instanceID: 0}\n"
        ) + _TRAILER
    if suffix == ".asmdef":
        return head + "AssemblyDefinitionImporter:\n  externalObjects: {}\n" + _TRAILER
    if rel.as_posix() == "package.json":
        return head + "PackageManifestImporter:\n  externalObjects: {}\n" + _TRAILER
    if suffix in {".md", ".txt", ".json", ".xml"}:
        return head + "TextScriptImporter:\n  externalObjects: {}\n" + _TRAILER
    return head + "DefaultImporter:\n  externalObjects: {}\n" + _TRAILER


def _read_guid(meta: Path) -> Optional[str]:
    for line in meta.read_text(encoding="utf-8").splitlines():
        if line.startswith("guid:"):
            return line.split(":", 1)[1].strip()
    return None


def check_metas(package: Path) -> List[str]:
    problems: List[str] = []
    assets = _assets(package)
    asset_set = {a.as_posix() for a in assets}
    for rel in assets:
        if not (package / (rel.as_posix() + ".meta")).exists():
            problems.append(f"missing meta: {rel.as_posix()}")
    seen: Dict[str, str] = {}
    for meta in sorted(package.rglob("*.meta")):
        rel = meta.relative_to(package)
        if _is_hidden(rel):
            continue
        asset = rel.as_posix()[: -len(".meta")]
        if asset not in asset_set:
            problems.append(f"meta without asset: {rel.as_posix()}")
        guid = _read_guid(meta)
        if not guid or len(guid) != 32 or any(c not in "0123456789abcdef" for c in guid):
            problems.append(f"invalid guid in {rel.as_posix()}")
        elif guid in seen:
            problems.append(f"duplicate guid {guid}: {seen[guid]} and {rel.as_posix()}")
        else:
            seen[guid] = rel.as_posix()
    return problems


def write_metas(package: Path) -> List[Path]:
    created = []
    for rel in _assets(package):
        meta = package / (rel.as_posix() + ".meta")
        if meta.exists():
            continue
        meta.write_text(meta_text(rel, (package / rel).is_dir()), encoding="utf-8", newline="\n")
        created.append(meta)
    return created


def _copy_plugin_metas(out: Path, platforms: Iterable[str]) -> None:
    for platform in platforms:
        dest = Path(PLUGIN_DESTINATIONS[platform])
        # The library's own meta plus the meta of each parent folder below Plugins/.
        wanted = [dest.as_posix() + ".meta"]
        for parent in dest.parents:
            if parent.as_posix() in (".", "Plugins"):
                break
            wanted.append(parent.as_posix() + ".meta")
        for rel in wanted:
            src = PLUGIN_METAS_DIR / rel
            target = out / rel
            if target.exists():
                continue
            if not src.exists():
                raise FileNotFoundError(f"no plug-in meta template for {rel}")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)


def assemble(out: Path, libraries: Dict[str, Optional[Path]], tarball: Optional[Path]) -> None:
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(PACKAGE_DIR, out)
    placed = []
    for platform, library in libraries.items():
        if library is None:
            continue
        if not library.is_file():
            raise FileNotFoundError(f"{platform} library not found: {library}")
        dest = out / PLUGIN_DESTINATIONS[platform]
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(library, dest)
        placed.append(platform)
    _copy_plugin_metas(out, placed)
    problems = check_metas(out)
    if problems:
        raise SystemExit("assembled package is invalid:\n  " + "\n  ".join(problems))
    if tarball is not None:
        tarball.parent.mkdir(parents=True, exist_ok=True)
        with tarfile.open(tarball, "w:gz") as tar:
            tar.add(out, arcname="package")
    for platform in PLUGIN_DESTINATIONS:
        state = "added" if platform in placed else "not provided"
        print(f"{platform:8s} {PLUGIN_DESTINATIONS[platform]}: {state}")


UNITYPACKAGE_ROOT = "Assets/SentienceCognitiveAI"
# Files that only make sense for the Package Manager. A package.json under
# Assets/ is not a package manifest and would only produce an import warning.
UPM_ONLY = {"package.json"}
SAMPLES_SOURCE = "Samples~"
SAMPLES_TARGET = "Samples"


def _sample_assets(package: Path) -> List[Path]:
    samples = package / SAMPLES_SOURCE
    if not samples.is_dir():
        return []
    found = []
    for path in sorted(samples.rglob("*")):
        rel = path.relative_to(samples)
        if any(part.startswith(".") or part.endswith("~") for part in rel.parts):
            continue
        if path.suffix == ".meta":
            continue
        found.append(rel)
    return found


def _tar_add_bytes(tar: tarfile.TarFile, name: str, data: bytes) -> None:
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mtime = 0
    info.mode = 0o644
    info.uid = info.gid = 0
    info.uname = info.gname = ""
    tar.addfile(info, io.BytesIO(data))


def _tar_add_dir(tar: tarfile.TarFile, name: str) -> None:
    info = tarfile.TarInfo(name)
    info.type = tarfile.DIRTYPE
    info.mtime = 0
    info.mode = 0o755
    info.uid = info.gid = 0
    info.uname = info.gname = ""
    tar.addfile(info)


def build_unitypackage(package: Path, out: Path, root: str = UNITYPACKAGE_ROOT,
                       include_samples: bool = True) -> List[str]:
    """Write ``out`` as a .unitypackage built from an assembled UPM package.

    Each asset becomes ``<guid>/asset``, ``<guid>/asset.meta`` and
    ``<guid>/pathname`` inside a gzipped tar; folders carry only the meta and
    pathname. The archive is deterministic (sorted entries, zero mtimes).
    Returns the project paths written, in order.
    """
    problems = check_metas(package)
    if problems:
        raise SystemExit("package metas are invalid:\n  " + "\n  ".join(problems))

    root = root.rstrip("/")
    if not root.startswith("Assets/"):
        raise ValueError("root must be under Assets/")

    # (project path, source file or None for a folder, meta text)
    entries: List[tuple] = []
    entries.append((root, None, meta_text(Path("unitypackage-root") / root, True)))
    for rel in _assets(package):
        if rel.as_posix() in UPM_ONLY:
            continue
        src = package / rel
        meta = (package / (rel.as_posix() + ".meta")).read_text(encoding="utf-8")
        entries.append((f"{root}/{rel.as_posix()}", None if src.is_dir() else src, meta))

    if include_samples:
        samples = _sample_assets(package)
        if samples:
            target = Path(SAMPLES_TARGET)
            entries.append((f"{root}/{SAMPLES_TARGET}", None, meta_text(target, True)))
            for rel in samples:
                src = package / SAMPLES_SOURCE / rel
                existing = package / SAMPLES_SOURCE / (rel.as_posix() + ".meta")
                meta = (existing.read_text(encoding="utf-8") if existing.exists()
                        else meta_text(target / rel, src.is_dir()))
                entries.append((f"{root}/{SAMPLES_TARGET}/{rel.as_posix()}",
                                None if src.is_dir() else src, meta))

    seen: Dict[str, str] = {}
    for path, _, meta in entries:
        guid = None
        for line in meta.splitlines():
            if line.startswith("guid:"):
                guid = line.split(":", 1)[1].strip()
                break
        if not guid or len(guid) != 32:
            raise SystemExit(f"no valid guid for {path}")
        if guid in seen:
            raise SystemExit(f"duplicate guid {guid}: {seen[guid]} and {path}")
        seen[guid] = path

    out.parent.mkdir(parents=True, exist_ok=True)
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.GNU_FORMAT) as tar:
        by_path = {p: (s, m) for p, s, m in entries}
        for guid, path in sorted(seen.items()):
            source, meta = by_path[path]
            _tar_add_dir(tar, guid)
            if source is not None:
                _tar_add_bytes(tar, f"{guid}/asset", source.read_bytes())
            _tar_add_bytes(tar, f"{guid}/asset.meta", meta.encode("utf-8"))
            _tar_add_bytes(tar, f"{guid}/pathname", path.encode("utf-8"))
    with open(out, "wb") as fh:
        with gzip.GzipFile(filename="", mode="wb", fileobj=fh, mtime=0) as gz:
            gz.write(raw.getvalue())
    return [p for p, _, _ in entries]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    metas = sub.add_parser("metas", help="check or create .meta files")
    mode = metas.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    metas.add_argument("--package", type=Path, default=PACKAGE_DIR)

    asm = sub.add_parser("assemble", help="build an installable package with native libraries")
    asm.add_argument("--out", type=Path, required=True)
    asm.add_argument("--linux", type=Path, help="libsentience_core.so (x86_64)")
    asm.add_argument("--windows", type=Path, help="sentience_core.dll (x86_64)")
    asm.add_argument("--macos", type=Path, help="libsentience_core.dylib (universal)")
    asm.add_argument("--tarball", type=Path, help="also write an npm-style .tgz")
    asm.add_argument("--require-all", action="store_true",
                     help="fail unless all three platform libraries are given")

    upk = sub.add_parser("unitypackage", help="write a .unitypackage from an assembled package")
    upk.add_argument("--package", type=Path, required=True,
                     help="an assembled package directory (see 'assemble')")
    upk.add_argument("--out", type=Path, required=True)
    upk.add_argument("--root", default=UNITYPACKAGE_ROOT,
                     help=f"import location in the project (default {UNITYPACKAGE_ROOT})")
    upk.add_argument("--no-samples", action="store_true", help="leave the samples out")
    upk.add_argument("--require-all", action="store_true",
                     help="fail unless the Linux, Windows and macOS libraries are all present")

    args = parser.parse_args(argv)
    if args.command == "metas":
        if args.write:
            for meta in write_metas(args.package):
                print(f"created {meta.relative_to(args.package)}")
        problems = check_metas(args.package)
        for problem in problems:
            print(problem, file=sys.stderr)
        if not problems:
            print("Unity package metas OK")
        return 1 if problems else 0

    if args.command == "unitypackage":
        missing = [p for p, dest in PLUGIN_DESTINATIONS.items() if not (args.package / dest).is_file()]
        if args.require_all and missing:
            parser.error("missing native libraries: " + ", ".join(missing))
        paths = build_unitypackage(args.package, args.out, args.root, not args.no_samples)
        print(f"wrote {args.out} ({len(paths)} entries)")
        for platform in PLUGIN_DESTINATIONS:
            state = "missing" if platform in missing else "included"
            print(f"{platform:8s} {args.root}/{PLUGIN_DESTINATIONS[platform]}: {state}")
        return 0

    libraries = {"linux": args.linux, "windows": args.windows, "macos": args.macos}
    if args.require_all and any(v is None for v in libraries.values()):
        parser.error("--require-all needs --linux, --windows and --macos")
    assemble(args.out, libraries, args.tarball)
    return 0


if __name__ == "__main__":
    sys.exit(main())
