from pathlib import Path

import pytest

from scripts import unity_package


def _empty_libraries():
    return {"linux": None, "windows": None, "macos": None}


def test_assemble_refuses_tracked_linux_binary_without_fresh_build(tmp_path, monkeypatch):
    package = tmp_path / "package"
    binary = package / "Plugins" / "x86_64" / "libsentience_core.so"
    binary.parent.mkdir(parents=True)
    binary.write_bytes(b"historical-binary")

    monkeypatch.setattr(unity_package, "PACKAGE_DIR", package)
    monkeypatch.setattr(unity_package, "PLUGIN_METAS_DIR", tmp_path / "metas")

    with pytest.raises(ValueError, match="fresh build artifact"):
        unity_package.assemble(tmp_path / "out", _empty_libraries(), None)


def test_assemble_allows_source_only_package_without_prebuilt_binaries(
    tmp_path, monkeypatch
):
    package = tmp_path / "package"
    package.mkdir()
    monkeypatch.setattr(unity_package, "PACKAGE_DIR", package)
    monkeypatch.setattr(unity_package, "PLUGIN_METAS_DIR", tmp_path / "metas")

    out = tmp_path / "out"
    unity_package.assemble(out, _empty_libraries(), None)

    assert out.is_dir()
    assert not list(out.rglob("*.so"))
    assert not list(out.rglob("*.dll"))
    assert not list(out.rglob("*.dylib"))
