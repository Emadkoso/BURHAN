import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from burhan.portable_memory import PortableMemorySDK
from burhan.universal_agent import OpenAICompatibleChatAdapter
from burhan.kae_evidence_kernel import (
    KnowledgeAccountabilityKernel,
    Polarity,
    EpistemicState,
)

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
ENTITY = "integration_facility"
SLOT = "operating_mode"
SCOPE = {"integration_test"}

OUT_ROOT = Path("results/burhan_kae_gemini_live")
OUT_ROOT.mkdir(parents=True, exist_ok=True)

def require_env(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError("Missing required environment variable: " + name)
    return value

def safe_model_call(sdk, prompt):
    before = len(sdk.brain.model.__closure__ or ())
    result = sdk.run(prompt)
    return {
        "result_type": type(result).__name__,
        "result_keys": sorted(result.keys()) if isinstance(result, dict) else [],
    }

def verify_state(kernel, claim, expected):
    actual = kernel.state(claim, scope=SCOPE)
    if actual is not expected:
        raise AssertionError(
            "Unexpected KAE state for %s: %s (expected %s)"
            % (claim, actual.value, expected.value)
        )
    return actual.value

import socket
socket.setdefaulttimeout(180)


import time

def run_with_transient_retry(call, attempts=5):
    delays = (2, 4, 8, 16)
    for attempt in range(attempts):
        try:
            return call()
        except (RuntimeError, TimeoutError, OSError) as exc:
            message = str(exc).upper()
            transient = (
                isinstance(exc, (TimeoutError, OSError))
                or "503" in message
                or "UNAVAILABLE" in message
            )
            if not transient or attempt == attempts - 1:
                raise
            delay = delays[min(attempt, len(delays) - 1)]
            print(
                f"MODEL B TEMPORARY 503; "
                f"retry {attempt + 1}/{attempts - 1} in {delay}s"
            )
            time.sleep(delay)

def main():
    model_a = require_env("GEMINI_MODEL_A")
    model_b = require_env("GEMINI_MODEL_B")
    api_key = require_env("GEMINI_API_KEY")

    if model_a == model_b:
        raise RuntimeError("GEMINI_MODEL_A and GEMINI_MODEL_B must be different")

    # Isolate every run. Preserve all previous memory and evidence artifacts.
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    run_dir = OUT_ROOT / run_id
    run_dir.mkdir(parents=True, exist_ok=False)

    # Both model instances must use this exact identity and storage path.
    agent_id = "burhan-kae-live-integration-" + run_id

    memory_path = run_dir / "burhan_memory.json"
    report_path = run_dir / "integration_report.json"
    ledger_path = run_dir / "kae_ledger.json"

    report = {
        "schema": "burhan-kae-gemini-live-v1",
        "run_id": run_id,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "agent_id": agent_id,
        "models": {},
        "stages": {},
        "security": {
            "api_key_written_to_report": False,
            "api_key_written_to_memory": False,
        },
    }

    # Stage 1: model A + real BURHAN persistent memory.
    adapter_a = OpenAICompatibleChatAdapter(
        BASE_URL, model_a, api_key=api_key,
        temperature=0.0, max_tokens=256, max_retries=2,
    )
    sdk_a = PortableMemorySDK(
        adapter_a, agent_id=agent_id, storage_path=str(memory_path)
    )

    initial = sdk_a.remember(
        ENTITY, SLOT, "active",
        source="user_saved_memory",
        confidence=0.95,
        evidence_level="user_reported",
    )
    if initial.get("status") != "recorded":
        raise AssertionError("Initial BURHAN fact was not recorded")

    first_call = sdk_a.run(
        "Read the supplied memory context. Return JSON with a short response "
        "describing the recorded operating mode. Do not propose memory changes. "
        'Use {"response":"...","tool_call":null}.'
    )

    if not adapter_a.response_history:
        raise AssertionError("Gemini model A did not produce a recorded response")

    response_a = adapter_a.response_history[-1]
    report["models"]["A"] = {
        "requested_model": response_a.get("requested_model"),
        "response_model": response_a.get("response_model"),
        "usage": response_a.get("usage"),
        "finish_reason": response_a.get("finish_reason"),
    }
    report["stages"]["gemini_model_a_call"] = {
        "passed": True,
        "result_keys": sorted(first_call.keys()) if isinstance(first_call, dict) else [],
    }

    # Stage 2: KAE initial support and dependent inference.
    kae = KnowledgeAccountabilityKernel()

    kae.add_evidence(
        "E_ACTIVE_1", "C_MODE_ACTIVE", "SOURCE_INITIAL_ASSERTION",
        polarity=Polarity.SUPPORT,
        source_authenticated=True,
        content_verified=True,
        scope=SCOPE,
    )
    kae.add_justification(
        "J_ACTIVE_1", "C_MODE_ACTIVE",
        evidence_ids=["E_ACTIVE_1"],
        rule_id="verified_initial_record",
        scope=SCOPE,
    )
    kae.add_justification(
        "J_ACCEPTING_1", "C_ACCEPTING_REQUESTS",
        premises=["C_MODE_ACTIVE"],
        rule_id="active_mode_implies_accepting",
        scope=SCOPE,
    )

    verify_state(kae, "C_MODE_ACTIVE", EpistemicState.SUPPORTED)
    verify_state(kae, "C_ACCEPTING_REQUESTS", EpistemicState.SUPPORTED)
    report["stages"]["initial_kae_support_and_dependency"] = {"passed": True}

    # Stage 3: contradictory evidence.
    kae.add_evidence(
        "E_INACTIVE_1", "C_MODE_ACTIVE", "SOURCE_CONTRADICTORY_REPORT",
        polarity=Polarity.REFUTE,
        source_authenticated=True,
        content_verified=True,
        scope=SCOPE,
    )
    kae.add_justification(
        "J_INACTIVE_1", "C_MODE_ACTIVE",
        evidence_ids=["E_INACTIVE_1"],
        polarity=Polarity.REFUTE,
        rule_id="verified_contradictory_report",
        scope=SCOPE,
    )

    verify_state(kae, "C_MODE_ACTIVE", EpistemicState.CONFLICT)

    # KAE v1.0 retains the dependent support path while its premise is in conflict.
    # This is an explicit semantic observation, not an assumed automatic withdrawal.
    dependent_during_conflict = kae.state(
        "C_ACCEPTING_REQUESTS", scope=SCOPE
    ).value

    report["stages"]["contradiction"] = {
        "passed": True,
        "claim_state": "CONFLICT",
        "dependent_state": dependent_during_conflict,
        "note": "KAE v1.0 evaluates support paths independently of aggregate premise conflict.",
    }

    # Stage 4: explicit correction in BURHAN.
    correction = sdk_a.remember(
        ENTITY, SLOT, "maintenance",
        source="user_saved_memory",
        confidence=0.98,
        evidence_level="user_reported",
        update=True,
    )
    if correction.get("status") != "recorded":
        raise AssertionError("BURHAN correction was not recorded")

    recalled = sdk_a.recall(ENTITY, SLOT, include_history=True)
    fact = recalled["facts"][0]

    if fact["value"] != "maintenance":
        raise AssertionError("BURHAN did not return the corrected value")
    if not fact.get("history") or fact["history"][0].get("value") != "active":
        raise AssertionError("BURHAN did not preserve the superseded value")

    # Withdraw the old support evidence. The contradictory evidence remains.
    kae.revoke_evidence(
        "E_ACTIVE_1",
        reason="Original assertion superseded by explicit BURHAN correction",
    )

    # The old dependent inference must lose its only support path.
    verify_state(kae, "C_MODE_ACTIVE", EpistemicState.REFUTED)
    verify_state(kae, "C_ACCEPTING_REQUESTS", EpistemicState.UNKNOWN)

    # Record the corrected fact as a new claim and derive a new consequence.
    kae.add_evidence(
        "E_MAINTENANCE_1", "C_MODE_MAINTENANCE", "SOURCE_BURHAN_CORRECTION",
        polarity=Polarity.SUPPORT,
        source_authenticated=True,
        content_verified=True,
        scope=SCOPE,
    )
    kae.add_justification(
        "J_MAINTENANCE_1", "C_MODE_MAINTENANCE",
        evidence_ids=["E_MAINTENANCE_1"],
        rule_id="burhan_explicit_correction",
        scope=SCOPE,
    )
    kae.add_justification(
        "J_NOT_ACCEPTING_1", "C_NOT_ACCEPTING_REQUESTS",
        premises=["C_MODE_MAINTENANCE"],
        rule_id="maintenance_mode_implies_not_accepting",
        scope=SCOPE,
    )

    verify_state(kae, "C_MODE_MAINTENANCE", EpistemicState.SUPPORTED)
    verify_state(kae, "C_NOT_ACCEPTING_REQUESTS", EpistemicState.SUPPORTED)

    report["stages"]["burhan_correction_and_kae_re_evaluation"] = {
        "passed": True,
        "burhan_value": fact["value"],
        "superseded_value": fact["history"][0]["value"],
        "old_claim_after_correction": kae.state(
            "C_MODE_ACTIVE", scope=SCOPE
        ).value,
        "old_dependent_after_correction": kae.state(
            "C_ACCEPTING_REQUESTS", scope=SCOPE
        ).value,
        "new_claim": kae.state("C_MODE_MAINTENANCE", scope=SCOPE).value,
        "new_dependent": kae.state(
            "C_NOT_ACCEPTING_REQUESTS", scope=SCOPE
        ).value,
    }

    # Stage 5: persist KAE and verify its reconstructed hash chain.
    encoded_ledger = kae.to_json()
    ledger_path.write_text(encoded_ledger, encoding="utf-8")

    reconstructed = KnowledgeAccountabilityKernel.from_json(
        ledger_path.read_text(encoding="utf-8")
    )
    if not reconstructed.verify_ledger():
        raise AssertionError("KAE ledger integrity failed after roundtrip")

    for claim in (
        "C_MODE_ACTIVE",
        "C_ACCEPTING_REQUESTS",
        "C_MODE_MAINTENANCE",
        "C_NOT_ACCEPTING_REQUESTS",
    ):
        if reconstructed.state(claim, scope=SCOPE) != kae.state(claim, scope=SCOPE):
            raise AssertionError("KAE state changed after serialization: " + claim)

    report["stages"]["kae_serialization_roundtrip"] = {
        "passed": True,
        "ledger_integrity": reconstructed.verify_ledger(),
        "event_count": len(reconstructed.events),
    }

    # Verify the persisted BURHAN ledger BEFORE constructing SDK B.
    import hashlib

    raw_before_b = json.loads(memory_path.read_text(encoding="utf-8"))
    events_before_b = [
        event for event in raw_before_b.get("fact_ledger", [])
        if event.get("fact_key") == ENTITY + "::" + SLOT
    ]

    print("\\n=== DISK LEDGER BEFORE SDK B ===")
    for event in events_before_b:
        print({
            "value": event.get("value"),
            "event_type": event.get("event_type"),
            "supersedes": event.get("supersedes_event_id"),
            "recorded_sequence": event.get("recorded_sequence"),
        })

    if not events_before_b or events_before_b[-1].get("value") != "maintenance":
        raise AssertionError(
            "Persisted BURHAN ledger is incorrect BEFORE SDK B construction"
        )

    pre_b_snapshot = run_dir / "memory_before_sdk_b.json"
    pre_b_snapshot.write_text(
        json.dumps(raw_before_b, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    pre_b_hash = hashlib.sha256(
        memory_path.read_bytes()
    ).hexdigest()

    # Stage 6: recreate the SDK with model B and the same BURHAN storage.
    # This is a genuine provider/model replacement, not a renamed adapter.
    adapter_b = OpenAICompatibleChatAdapter(
        BASE_URL, model_b, api_key=api_key,
        temperature=0.0, max_tokens=256, max_retries=0,
    )
    sdk_b = PortableMemorySDK(
        adapter_b, agent_id=agent_id, storage_path=str(memory_path)
    )

    # Inspect the exact state loaded by SDK B, before recall or model calls.
    loaded_b = sdk_b.brain.fact_lifecycle.current(ENTITY, SLOT)
    raw_after_b = json.loads(memory_path.read_text(encoding="utf-8"))
    events_after_b = [
        event for event in raw_after_b.get("fact_ledger", [])
        if event.get("fact_key") == ENTITY + "::" + SLOT
    ]

    print("\\n=== SDK B LOADED STATE ===")
    print("CURRENT:", loaded_b.get("value") if loaded_b else None)
    print("HISTORY:", [
        item.get("value") for item in (loaded_b or {}).get("history", [])
    ])
    print("DISK EVENTS AFTER SDK B:", [
        (event.get("value"), event.get("event_type"))
        for event in events_after_b
    ])
    print("DISK HASH BEFORE SDK B:", pre_b_hash)
    print("DISK HASH AFTER SDK B:", hashlib.sha256(
        memory_path.read_bytes()
    ).hexdigest())

    recalled_b = sdk_b.recall(ENTITY, SLOT, include_history=True)
    if recalled_b["memory_hits"] != 1:
        raise AssertionError("Model B SDK could not recover BURHAN memory")
    if recalled_b["facts"][0]["value"] != "maintenance":
        raise AssertionError("Model B SDK recovered an incorrect fact")

    second_call = run_with_transient_retry(
        lambda: sdk_b.run(
            "Retrieve the corrected operating mode and explain its evidence."
        )
    )

    if not adapter_b.response_history:
        raise AssertionError("Gemini model B did not produce a recorded response")

    response_b = adapter_b.response_history[-1]
    report["models"]["B"] = {
        "requested_model": response_b.get("requested_model"),
        "response_model": response_b.get("response_model"),
        "usage": response_b.get("usage"),
        "finish_reason": response_b.get("finish_reason"),
    }

    if response_a.get("requested_model") == response_b.get("requested_model"):
        raise AssertionError("The two requested model identifiers are identical")

    # Confirm the model B instance did not create a new memory identity.
    if sdk_b.agent_id != agent_id:
        raise AssertionError("Agent identity changed during model switch")

    report["stages"]["gemini_model_b_and_memory_continuity"] = {
        "passed": True,
        "memory_value": recalled_b["facts"][0]["value"],
        "history_entries": len(recalled_b["facts"][0].get("history", [])),
        "result_keys": sorted(second_call.keys()) if isinstance(second_call, dict) else [],
    }

    # Final integrity and output. Never serialize adapters, headers, or API key.
    if not reconstructed.verify_ledger():
        raise AssertionError("Final KAE integrity check failed")

    report["completed_at"] = datetime.now(timezone.utc).isoformat()
    report["overall_passed"] = True
    report["kae_final_states"] = {
        claim: reconstructed.state(claim, scope=SCOPE).value
        for claim in (
            "C_MODE_ACTIVE",
            "C_ACCEPTING_REQUESTS",
            "C_MODE_MAINTENANCE",
            "C_NOT_ACCEPTING_REQUESTS",
        )
    }

    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("LIVE INTEGRATION: PASS")
    print("Model A:", response_a.get("requested_model"),
          "->", response_a.get("response_model"))
    print("Model B:", response_b.get("requested_model"),
          "->", response_b.get("response_model"))
    print("BURHAN memory continuity: PASS")
    print("KAE ledger integrity:", reconstructed.verify_ledger())
    print("KAE final states:", json.dumps(report["kae_final_states"]))
    print("Report:", report_path)
    print("Ledger:", ledger_path)

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        from burhan.universal_agent import _redact_model_error_detail
        print("LIVE INTEGRATION: FAIL")
        print("Failure class:", type(exc).__name__)
        print("Safe diagnostic:", _redact_model_error_detail(exc))
        sys.exit(1)
