"""Standalone BURHAN-WARRANT-ENGINE v1 Adapter (Covenant ABI v1) + Shadow Mode.

Zero coupling to burhan_core.py. Shadow Mode observes live BURHAN interfaces
in read-only mode without mutating state or blocking decisions.
"""

from .engine import WarrantABIError, evaluate_warrant, validate_request
from .runtime_hook import WarrantShadowRuntime
from .shadow_adapter import (
    ADAPTER_MODE,
    ShadowAuditLog,
    ShadowWarrantRecord,
    map_al_mizan_decision,
    map_burhan_state,
    map_covenant_status,
    shadow_observe_al_mizan,
    shadow_observe_burhan_kernel,
    shadow_observe_evidence_bundle,
)

__all__ = [
    "ADAPTER_MODE",
    "ShadowAuditLog",
    "ShadowWarrantRecord",
    "WarrantABIError",
    "WarrantShadowRuntime",
    "evaluate_warrant",
    "map_al_mizan_decision",
    "map_burhan_state",
    "map_covenant_status",
    "shadow_observe_al_mizan",
    "shadow_observe_burhan_kernel",
    "shadow_observe_evidence_bundle",
    "validate_request",
]
