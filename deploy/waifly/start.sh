#!/usr/bin/env bash
set -Eeuo pipefail

# Waifly/Pterodactyl provides an allocated port. Prefer an explicit
# BURHAN_POLICY_GATE_PORT, then common hosting environment names.
export BURHAN_POLICY_GATE_HOST="${BURHAN_POLICY_GATE_HOST:-0.0.0.0}"
export BURHAN_POLICY_GATE_PORT="${BURHAN_POLICY_GATE_PORT:-${SERVER_PORT:-${PORT:-}}}"

if [[ -z "${BURHAN_POLICY_GATE_PORT}" ]]; then
  echo "ERROR: Set BURHAN_POLICY_GATE_PORT to the server's allocated public port." >&2
  exit 1
fi

if [[ -z "${BURHAN_ATTESTATION_SECRET:-}" ]]; then
  echo "ERROR: BURHAN_ATTESTATION_SECRET is required; do not use an ephemeral key in production." >&2
  exit 1
fi

if [[ -z "${BURHAN_EVIDENCE_ISSUER_KEYS_JSON:-}" ]]; then
  echo "ERROR: BURHAN_EVIDENCE_ISSUER_KEYS_JSON is required for the signed demo evidence." >&2
  exit 1
fi

python - <<'PY'
import json
import os
secret = os.environ["BURHAN_ATTESTATION_SECRET"]
if len(secret.encode("utf-8")) < 32:
    raise SystemExit("ERROR: BURHAN_ATTESTATION_SECRET must be at least 32 UTF-8 bytes.")
try:
    keys = json.loads(os.environ["BURHAN_EVIDENCE_ISSUER_KEYS_JSON"])
except json.JSONDecodeError as exc:
    raise SystemExit("ERROR: BURHAN_EVIDENCE_ISSUER_KEYS_JSON must be valid JSON.") from exc
if not isinstance(keys, dict) or not keys or any(
    not isinstance(k, str) or not isinstance(v, str) or not v
    for k, v in keys.items()
):
    raise SystemExit("ERROR: BURHAN_EVIDENCE_ISSUER_KEYS_JSON must be a non-empty object of string keys.")
PY

export PYTHONPATH="$PWD/burhan_policy_gate:$PWD${PYTHONPATH:+:$PYTHONPATH}"
export BURHAN_POLICY_GATE_DB="${BURHAN_POLICY_GATE_DB:-$PWD/data/burhan-policy-gate.sqlite3}"
mkdir -p "$(dirname "$BURHAN_POLICY_GATE_DB")"

echo "Starting BURHAN Policy Gate on ${BURHAN_POLICY_GATE_HOST}:${BURHAN_POLICY_GATE_PORT}"
exec python -m policy_gate.server
