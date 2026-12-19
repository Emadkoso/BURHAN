"""The canonical public Python identity is BURHAN; no legacy import shim exists."""

import importlib

import pytest


def test_canonical_npcbrain_import():
    from burhan import NPCBrain

    assert NPCBrain is not None


def test_legacy_sentience_import_is_not_supported():
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("sentience")
