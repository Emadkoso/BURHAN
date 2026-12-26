"""Standardized Warrant interface placeholder (NO execution binding in UDT v0.1).

Keeps BURHAN / `burhan_warrant` completely untouched and uncoupled while
defining the exact contract UDT will use when Warrant integration is approved.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Optional, Protocol


@dataclass(frozen=True)
class WarrantAdapterResult:
    """Normalized output envelope expected from a future Warrant adapter."""

    engine_name: str
    engine_version: str
    verdict: str
    replay_hash: Optional[str]
    details: Mapping[str, Any]


class WarrantAdapterInterface(Protocol):
    """Protocol for read-only Warrant justification evaluation and replay."""

    engine_name: str
    engine_version: str

    def evaluate(self, warrant_input: Mapping[str, Any]) -> WarrantAdapterResult:
        ...

    def replay(self, replay_inputs: Mapping[str, Any]) -> WarrantAdapterResult:
        ...


class NotBoundWarrantAdapter:
    """Explicit fail-closed placeholder: Warrant is not wired in UDT v0.1."""

    engine_name = "burhan_warrant"
    engine_version = "unbound"

    def evaluate(self, warrant_input: Mapping[str, Any]) -> WarrantAdapterResult:
        raise NotImplementedError(
            "Warrant execution is intentionally unbound in UDT v0.1 (isolation policy)."
        )

    def replay(self, replay_inputs: Mapping[str, Any]) -> WarrantAdapterResult:
        raise NotImplementedError(
            "Warrant replay is intentionally unbound in UDT v0.1 (isolation policy)."
        )
