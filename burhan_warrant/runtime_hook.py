"""Opt-in, read-only Warrant hook immediately before BURHAN decision creation.

Wrap an existing kernel with WarrantShadowRuntime and pass a warrant_context
to begin_decision(). The observer runs before the underlying begin_decision()
and is isolated so monitoring failures never block the host decision path.
"""

from __future__ import annotations

from typing import Any, Mapping, Optional

from .shadow_adapter import ShadowAuditLog, ShadowWarrantRecord, shadow_observe_burhan_kernel


class WarrantShadowRuntime:
    """Transparent kernel facade with an opt-in pre-decision Warrant observer.

    The wrapped kernel remains the sole owner of decision state. The monitor
    writes only to its separate ShadowAuditLog; it never calls kernel mutation
    methods. Use warrant_context only when the host has an explicit evidence
    snapshot and a decision target to assess.
    """

    def __init__(self, kernel: Any, *, audit_log: Optional[ShadowAuditLog] = None) -> None:
        if kernel is None or not callable(getattr(kernel, "begin_decision", None)):
            raise TypeError("kernel must expose begin_decision(observation, source_id=...)")
        self._kernel = kernel
        self.audit_log = audit_log if audit_log is not None else ShadowAuditLog()
        self.last_shadow_record: Optional[ShadowWarrantRecord] = None
        self.last_shadow_error: Optional[str] = None

    def __getattr__(self, name: str) -> Any:
        # Preserve the wrapped kernel's existing public surface.
        return getattr(self._kernel, name)

    def begin_decision(
        self,
        observation: Mapping[str, Any],
        *,
        source_id: str = "host",
        warrant_context: Optional[Mapping[str, Any]] = None,
    ) -> str:
        """Observe the supplied claim context, then forward the original decision.

        Required warrant_context keys: claim_id, evidence_records, target_decision.
        Optional keys: warrant_annotations, evidence_registry, available_tests,
        request_id, assessment_snapshot. If assessment_snapshot is supplied it
        must be the exact assessment already obtained for this decision cycle.
        """
        self.last_shadow_record = None
        self.last_shadow_error = None

        if warrant_context is not None:
            try:
                if not isinstance(warrant_context, Mapping):
                    raise TypeError("warrant_context must be a mapping")
                required = ("claim_id", "evidence_records", "target_decision")
                missing = [key for key in required if key not in warrant_context]
                if missing:
                    raise ValueError("missing warrant_context fields: " + ", ".join(missing))

                self.last_shadow_record = shadow_observe_burhan_kernel(
                    kernel=self._kernel,
                    claim_id=warrant_context["claim_id"],
                    evidence_records=warrant_context["evidence_records"],
                    target_decision=warrant_context["target_decision"],
                    warrant_annotations=warrant_context.get("warrant_annotations"),
                    evidence_registry=warrant_context.get("evidence_registry"),
                    available_tests=warrant_context.get("available_tests"),
                    request_id=warrant_context.get("request_id"),
                    audit_log=self.audit_log,
                    assessment_snapshot=warrant_context.get("assessment_snapshot"),
                )
            except Exception as exc:
                # Shadow monitoring is strictly non-blocking. Keep only the
                # exception type here; detailed payloads may contain user data.
                self.last_shadow_error = type(exc).__name__

        # The host decision is always forwarded exactly once, after observation.
        return self._kernel.begin_decision(observation, source_id=source_id)
