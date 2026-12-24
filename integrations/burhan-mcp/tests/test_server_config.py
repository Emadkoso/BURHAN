from pathlib import Path

import pytest

from burhan_mcp.server import _resolve_isolated_paths


def test_isolated_paths_resolve_to_three_distinct_files(tmp_path):
    memory, kae, trusted_keys = _resolve_isolated_paths(
        str(tmp_path / "customer-a" / "memory.json"),
        str(tmp_path / "customer-a" / "ledger.json"),
        str(tmp_path / "customer-a" / "trusted-keys.json"),
    )

    assert len({memory, kae, trusted_keys}) == 3
    assert all(path.is_absolute() for path in (memory, kae, trusted_keys))


@pytest.mark.parametrize(
    ("memory", "kae", "trusted"),
    [
        ("same.json", "same.json", "trusted.json"),
        ("memory.json", "same.json", "same.json"),
        ("same.json", "ledger.json", "same.json"),
    ],
)
def test_isolated_paths_reject_identical_configured_paths(tmp_path, memory, kae, trusted):
    with pytest.raises(ValueError, match="paths must be distinct"):
        _resolve_isolated_paths(
            str(tmp_path / memory),
            str(tmp_path / kae),
            str(tmp_path / trusted),
        )


def test_isolated_paths_reject_symlink_aliases(tmp_path):
    memory = tmp_path / "memory.json"
    memory.write_text("{}", encoding="utf-8")
    alias = tmp_path / "memory-alias.json"
    try:
        alias.symlink_to(memory)
    except (NotImplementedError, OSError):
        pytest.skip("symlinks are unavailable on this platform")

    with pytest.raises(ValueError, match="paths must be distinct"):
        _resolve_isolated_paths(
            str(memory),
            str(tmp_path / "ledger.json"),
            str(alias),
        )


def test_isolated_paths_reject_hardlink_aliases(tmp_path):
    memory = tmp_path / "memory.json"
    memory.write_text("{}", encoding="utf-8")
    alias = tmp_path / "memory-hardlink.json"
    try:
        alias.hardlink_to(memory)
    except (NotImplementedError, OSError):
        pytest.skip("hard links are unavailable on this platform")

    with pytest.raises(ValueError, match="paths must be distinct"):
        _resolve_isolated_paths(
            str(memory),
            str(tmp_path / "ledger.json"),
            str(alias),
        )
