#!/usr/bin/env python3
"""Static Unity UPM package checks and optional Linux native-plugin smoke test.

This deliberately does not claim to run Unity Editor, resolve UPM dependencies,
or validate player builds. Run with --load-native on Linux x86_64 to load the
committed package binary and verify its exported adapter ABI symbol.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import pathlib
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "burhan/bridges/unity/SentienceCognitiveAI"


def fail(message: str) -> None:
    print(f"::error::{message}")
    raise SystemExit(1)


def warn(message: str) -> None:
    print(f"::warning::{message}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--load-native", action="store_true")
    args = parser.parse_args()

    manifest_path = PACKAGE / "package.json"
    if not manifest_path.is_file():
        fail(f"Missing package manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("name") != "com.entity8.sentience-cognitive-ai":
        fail("Unexpected Unity package name")
    if manifest.get("version") != "2.0.0":
        fail("Unexpected package version; update this audit deliberately")
    if manifest.get("unity") != "2021.3":
        fail("Unexpected declared Unity baseline")
    for required in ("README.md", "LICENSE", "NOTICE", "Runtime", "Editor", "Samples~"):
        if not (PACKAGE / required).exists():
            fail(f"Missing required package entry: {required}")

    deps = manifest.get("dependencies", {})
    for dependency in ("com.unity.modules.tilemap", "com.unity.modules.ai"):
        if dependency not in deps:
            fail(f"Missing declared Unity module dependency: {dependency}")

    native = PACKAGE / "Plugins/x86_64/libsentience_core.so"
    importer = pathlib.Path(str(native) + ".meta")
    if not native.is_file() or not importer.is_file():
        fail("Linux x86_64 native plugin or its Unity importer metadata is missing")
    data = native.read_bytes()[:20]
    if len(data) < 20 or data[:4] != b"\x7fELF":
        fail("Packaged Linux native plugin is not an ELF binary")
    if data[4] != 2 or data[5] != 1:
        fail("Packaged Linux plugin is not ELF64 little-endian")
    machine = struct.unpack("<H", data[18:20])[0]
    if machine != 62:
        fail(f"Expected x86_64 ELF machine 62, found {machine}")

    meta = importer.read_text(encoding="utf-8")
    if "Standalone: Linux64" not in meta or "CPU: x86_64" not in meta:
        fail("Unity PluginImporter does not declare Standalone Linux64 x86_64")
    if "sentience_core.dll" in [p.name for p in PACKAGE.rglob("*.dll")]:
        print("Windows native DLL present")
    else:
        warn("No Windows native DLL is packaged; native bridge Windows support is not distributable from this package tree")
    if not list(PACKAGE.rglob("*.dylib")):
        warn("No macOS native library is packaged; native bridge macOS support is not distributable from this package tree")

    license_text = (PACKAGE / "LICENSE").read_text(encoding="utf-8")
    notice_text = (PACKAGE / "NOTICE").read_text(encoding="utf-8")
    referenced = "LICENSE/THIRD_PARTY.txt"
    if referenced in license_text or referenced in notice_text:
        impossible = PACKAGE / "LICENSE/THIRD_PARTY.txt"
        if not impossible.exists():
            warn("LICENSE/THIRD_PARTY.txt is referenced but cannot exist alongside the regular package-root LICENSE file; provisional inventory is at package-root THIRD_PARTY.txt. Legal text was not edited.")
    if not (PACKAGE / "THIRD_PARTY.txt").is_file():
        warn("Provisional package-root THIRD_PARTY.txt inventory is missing")

    print(f"UPM static checks passed: {manifest['name']} {manifest['version']} (Unity {manifest['unity']})")
    print("Native package artifact: Linux x86_64 ELF; Unity importer metadata matches Linux64/x86_64")
    if args.load_native:
        if sys.platform != "linux" or machine != 62:
            fail("--load-native is supported only on Linux x86_64")
        library = ctypes.CDLL(str(native))
        try:
            abi = library.sentience_adapter_get_abi_version
        except AttributeError:
            fail("Packaged native library does not export sentience_adapter_get_abi_version")
        abi.restype = ctypes.c_uint32
        abi.argtypes = []
        version = int(abi())
        major = version >> 16
        if major != 1:
            fail(f"Expected native adapter ABI major 1, received encoded version 0x{version:08x}")
        print(f"Packaged native library loaded; adapter ABI encoded version=0x{version:08x}")
    print("LIMITATION: this script does not run Unity Editor, UPM dependency resolution, NavMesh, or player builds.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
