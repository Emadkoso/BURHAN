"""Shared validation for finite numeric control and confidence values."""

from __future__ import annotations

import math
from typing import Any


def finite_float(value: Any, field_name: str) -> float:
    """Convert to float and reject NaN/infinity instead of propagating them."""
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("%s must be a finite number" % field_name) from exc
    if not math.isfinite(result):
        raise ValueError("%s must be a finite number" % field_name)
    return result


def clamp_finite_unit_interval(value: Any, field_name: str) -> float:
    """Clamp a finite value to [0, 1], rejecting malformed numeric inputs."""
    return max(0.0, min(1.0, finite_float(value, field_name)))
