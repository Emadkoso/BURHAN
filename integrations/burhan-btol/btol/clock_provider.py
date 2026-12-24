"""Clock abstractions. Local monotonic time orders events; it is not trusted UTC."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Callable, Optional
import time

@dataclass(frozen=True)
class ClockReading:
    monotonic_ns: int
    timestamp_utc: Optional[str]
    trusted: bool

class ClockProvider:
    def __init__(self, trusted_timestamp_provider: Optional[Callable[[], str]] = None):
        self._trusted_provider = trusted_timestamp_provider

    def now(self) -> ClockReading:
        mono = time.monotonic_ns()
        if self._trusted_provider is None:
            return ClockReading(monotonic_ns=mono, timestamp_utc=None, trusted=False)
        value = self._trusted_provider()
        if not isinstance(value, str) or not value.strip():
            raise ValueError("trusted timestamp provider must return a non-empty timestamp string")
        return ClockReading(monotonic_ns=mono, timestamp_utc=value, trusted=True)

class SystemUTCProvider:
    """Convenience UTC clock; deliberately NOT a trusted timestamp authority."""
    def __call__(self) -> str:
        from datetime import datetime, timezone
        return datetime.now(timezone.utc).isoformat()
