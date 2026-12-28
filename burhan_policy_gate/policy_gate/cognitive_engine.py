"""Experimental host-wired KAE/TII policy gate. Not enabled by the HTTP server.

The host must resolve the exact request hash to a trusted KAE snapshot and
claim/scope bindings. Never construct bindings from untrusted request fields.
KAE establishes only what its supplied ledger and rules support.
"""
from dataclasses import dataclass
import hashlib
import json
from typing import Callable, Tuple

from burhan.kae_evidence_kernel import KnowledgeAccountabilityKernel
from burhan.tii import TIIEngine
from .engine import RefundPolicyEngine


def request_digest(request):
    return hashlib.sha256(json.dumps(dict(request), sort_keys=True,
        separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class TrustedBinding:
    request_hash: str
    kernel: KnowledgeAccountabilityKernel
    claim_id: str
    scope: Tuple[str, ...]


class CognitivePolicyEngine:
    """Host-controlled adapter; no implicit fallback to an unguarded ALLOW."""
    def __init__(self, base: RefundPolicyEngine, resolve: Callable):
        self.base = base
        self.resolve = resolve

    def decide(self, request):
        digest = request_digest(request)
        binding = self.resolve(digest)
        state = "UNKNOWN"
        ledger_head = None
        if (binding is not None and binding.request_hash == digest
                and binding.claim_id and binding.scope
                and binding.kernel.verify_ledger()):
            # Rebuild from the verified event log rather than trusting mutable indexes.
            snapshot = KnowledgeAccountabilityKernel.from_json(
                binding.kernel.to_json(), max_paths=binding.kernel.max_paths)
            state = snapshot.state(binding.claim_id, scope=binding.scope).value
            ledger_head = snapshot.events[-1].event_hash if snapshot.events else None

        # A fresh per-request TII journal avoids cross-request state leakage.
        # This is a decision record, not an independent truth oracle.
        tii = TIIEngine(ticks_per_game_day=1)
        tii.advance_tick()
        decision = self.base.decide(request)
        if state != "SUPPORTED":
            decision["decision"] = "BLOCK"
            decision["reason_codes"] = list(dict.fromkeys(
                decision["reason_codes"] + ["KAE_" + state]))
        record = tii.make_decision(
            goal="policy_gate:" + str(request["request_id"]),
            alternatives=[{"option": "ALLOW"}, {"option": "BLOCK"}],
            chosen_option=decision["decision"],
            reasons=list(decision["reason_codes"]),
            proposal_payload={"request_hash": digest, "kae_state": state,
                              "kae_ledger_head": ledger_head},
            actor="cognitive_policy_gate",
        )
        decision["kae_state"] = state
        decision["tii_decision_id"] = record.decision_id
        decision["tii_journal"] = list(tii.decision_events)
        return decision
