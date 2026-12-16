"""Tests for scripts/unity_package.py: metas, assembly and the .unitypackage."""

import gzip
import importlib.util
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("unity_package", ROOT / "scripts" / "unity_package.py")
unity_package = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(unity_package)

LINUX_SO = ROOT / "sentience" / "bridges" / "unity" / "SentienceCognitiveAI" / "Plugins" / "x86_64" / "libsentience_core.so"


def _fake_libraries(tmp_path: Path) -> dict:
    libs = {}
    for platform, name in (("linux", "libsentience_core.so"),
                           ("windows", "sentience_core.dll"),
                           ("macos", "libsentience_core.dylib")):
        lib = tmp_path / "native" / platform / name
        lib.parent.mkdir(parents=True)
        lib.write_bytes(f"{platform} library".encode())
        libs[platform] = lib
    return libs


def _read_unitypackage(path: Path) -> dict:
    entries = {}
    with tarfile.open(path, "r:gz") as tar:
        members = {m.name: m for m in tar.getmembers()}
        guids = sorted({name.split("/")[0] for name in members})
        for guid in guids:
            pathname = tar.extractfile(f"{guid}/pathname").read().decode().splitlines()[0]
            meta = tar.extractfile(f"{guid}/asset.meta").read().decode()
            asset = members.get(f"{guid}/asset")
            data = tar.extractfile(asset).read() if asset else None
            entries[pathname] = (guid, meta, data)
    return entries


def test_repository_package_metas_are_complete():
    assert unity_package.check_metas(unity_package.PACKAGE_DIR) == []


def test_unitypackage_layout_and_platform_settings(tmp_path):
    out = tmp_path / "assembled"
    unity_package.assemble(out, _fake_libraries(tmp_path), None)
    upk = tmp_path / "SentienceCognitiveAI.unitypackage"
    unity_package.build_unitypackage(out, upk)

    entries = _read_unitypackage(upk)
    root = "Assets/SentienceCognitiveAI"
    assert root in entries
    assert all(p == root or p.startswith(root + "/") for p in entries)
    assert f"{root}/package.json" not in entries

    # Every asset keeps the GUID from its .meta in the package, and every
    # GUID is the tar directory name.
    for path, (guid, meta, _) in entries.items():
        assert f"guid: {guid}" in meta
    runtime_asmdef = f"{root}/Runtime/Sentience.CognitiveAI.Runtime.asmdef"
    assert entries[runtime_asmdef][1] == (out / "Runtime/Sentience.CognitiveAI.Runtime.asmdef.meta").read_text()

    expected = {
        "Plugins/x86_64/libsentience_core.so": ("linux library", "Standalone: Linux64"),
        "Plugins/Windows/x86_64/sentience_core.dll": ("windows library", "Standalone: Win64"),
        "Plugins/macOS/libsentience_core.dylib": ("macos library", "Standalone: OSXUniversal"),
    }
    for rel, (content, enabled_platform) in expected.items():
        _, meta, data = entries[f"{root}/{rel}"]
        assert data == content.encode()
        assert "PluginImporter:" in meta
        block = meta.split(enabled_platform, 1)[1].split("- first:", 1)[0]
        assert "enabled: 1" in block

    # Folders carry a meta and a path but no asset.
    assert entries[f"{root}/Plugins"][2] is None
    # Samples move out of the hidden Samples~ folder and get their own metas.
    assert entries[f"{root}/Samples/QuickstartSample.cs"][2] is not None
    assert "MonoImporter:" in entries[f"{root}/Samples/QuickstartSample.cs"][1]


def test_unitypackage_is_reproducible_and_can_skip_samples(tmp_path):
    out = tmp_path / "assembled"
    unity_package.assemble(out, _fake_libraries(tmp_path), None)
    first = tmp_path / "a.unitypackage"
    second = tmp_path / "b.unitypackage"
    unity_package.build_unitypackage(out, first)
    unity_package.build_unitypackage(out, second)
    assert first.read_bytes() == second.read_bytes()
    with gzip.open(first) as fh:
        assert fh.read(1)  # valid gzip

    no_samples = tmp_path / "c.unitypackage"
    unity_package.build_unitypackage(out, no_samples, include_samples=False)
    assert not any("/Samples" in p for p in _read_unitypackage(no_samples))


def test_unitypackage_require_all_reports_missing_libraries(tmp_path, capsys):
    out = tmp_path / "assembled"
    unity_package.assemble(out, {"linux": LINUX_SO, "windows": None, "macos": None}, None)
    with pytest.raises(SystemExit):
        unity_package.main(["unitypackage", "--require-all", "--package", str(out),
                            "--out", str(tmp_path / "x.unitypackage")])
    assert "windows, macos" in capsys.readouterr().err


def test_unitypackage_refuses_a_package_with_missing_metas(tmp_path):
    out = tmp_path / "assembled"
    unity_package.assemble(out, {"linux": LINUX_SO, "windows": None, "macos": None}, None)
    (out / "Runtime" / "Extra.cs").write_text("// no meta\n")
    with pytest.raises(SystemExit):
        unity_package.build_unitypackage(out, tmp_path / "x.unitypackage")
