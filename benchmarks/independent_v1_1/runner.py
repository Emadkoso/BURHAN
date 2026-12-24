"""Adversarial evidence/accountability benchmark v1.1; offline and deterministic."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[2]
MCP_PACKAGE = ROOT / "integrations" / "burhan-mcp"
if str(MCP_PACKAGE) not in sys.path:
    sys.path.insert(0, str(MCP_PACKAGE))

from burhan.kae_evidence_kernel import KnowledgeAccountabilityKernel
from burhan.runtime_invariants import PolicyProviderError, authorize_disclosure
from burhan_mcp.local_evidence_verifier import (
    canonical_manifest_payload, load_trusted_public_keys, verify_signed_manifest,
)

SEED = 2026122411
CASES_PER_AXIS = 25
AXES = ("signed_integrity", "issuer_independence", "assumption_invalidation", "disclosure_fail_closed")
NOW = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)


def _pub(private: Ed25519PrivateKey) -> str:
    raw = private.public_key().public_bytes(
        encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw
    )
    return base64.b64encode(raw).decode("ascii")


def _manifest(private: Ed25519PrivateKey, *, case: int, source: str,
              entity: str | None = None, key_id: str | None = None,
              claim_id: str | None = None,
              assumption_roots: list[str] | None = None) -> tuple[dict[str, Any], str]:
    evidence = f"independent evidence payload {case}"
    item: dict[str, Any] = {
        "schema_version": 3, "manifest_id": f"manifest-{case}",
        "claim_id": claim_id or f"claim-{case}", "source_id": source,
        "polarity": "support", "scope": ["project:BURHAN"],
        "evidence_sha256": hashlib.sha256(evidence.encode()).hexdigest(),
        "issued_at": "2026-12-24T10:00:00Z", "issuer_key_id": key_id or f"key-{case}",
        "issuer_entity_id": entity or f"issuer-{case}",
        "assumption_roots": assumption_roots or [f"root-{case}"],
    }
    item["signature"] = base64.b64encode(
        private.sign(canonical_manifest_payload(item))
    ).decode("ascii")
    return item, evidence


class SQLiteReference:
    """Independent SQL-backed identity/lineage/policy reference with direct Ed25519."""

    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:")
        self.db.executescript("""
          CREATE TABLE evidence(id TEXT PRIMARY KEY, parent TEXT, roots TEXT NOT NULL);
          CREATE TABLE invalid_roots(root TEXT PRIMARY KEY);
          CREATE TABLE grants(purpose TEXT, recipient TEXT, fields TEXT,
                              expires TEXT, revoked INTEGER);
        """)

    def verify_manifest(self, manifest: dict[str, Any], evidence: str, public_key: str,
                        *, expected_entity: str, expected_key_id: str,
                        issuer_status: str = "active", key_status: str = "active",
                        allowed_source: str | None = None) -> bool:
        try:
            if (manifest.get("schema_version") != 3 or issuer_status != "active"
                    or key_status != "active"
                    or manifest.get("issuer_entity_id") != expected_entity
                    or manifest.get("issuer_key_id") != expected_key_id
                    or (allowed_source is not None and manifest.get("source_id") != allowed_source)):
                return False
            fields = ("schema_version", "manifest_id", "claim_id", "source_id", "polarity",
                      "scope", "evidence_sha256", "issued_at", "issuer_key_id",
                      "issuer_entity_id", "assumption_roots")
            payload = {name: manifest[name] for name in fields}
            canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
            raw = base64.b64decode(public_key, validate=True)
            sig = base64.b64decode(manifest["signature"], validate=True)
            from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
            Ed25519PublicKey.from_public_bytes(raw).verify(sig, canonical)
            return hashlib.sha256(evidence.encode()).hexdigest() == manifest["evidence_sha256"]
        except Exception:
            return False

    @staticmethod
    def signer_independence(issuer_entities: list[str | None]) -> bool | None:
        if len(issuer_entities) < 2 or any(item is None for item in issuer_entities):
            return None
        return len(set(issuer_entities)) >= 2

    def add_lineage(self, evidence_id: str, parent: str | None, roots: list[str]) -> None:
        self.db.execute("INSERT INTO evidence VALUES(?,?,?)",
                        (evidence_id, parent, json.dumps(roots)))
        self.db.commit()

    def invalidate(self, root: str) -> None:
        self.db.execute("INSERT OR IGNORE INTO invalid_roots VALUES(?)", (root,))
        self.db.commit()

    def lineage_active(self, evidence_id: str) -> bool:
        row = self.db.execute("SELECT parent,roots FROM evidence WHERE id=?", (evidence_id,)).fetchone()
        if row is None:
            return False
        parent, roots_json = row
        if parent and not self.lineage_active(parent):
            return False
        roots = json.loads(roots_json)
        invalid = {r[0] for r in self.db.execute("SELECT root FROM invalid_roots")}
        return not bool(set(roots) & invalid)

    def add_grant(self, purpose: str, recipient: str, fields: list[str],
                  expires: str, revoked: bool) -> None:
        self.db.execute("DELETE FROM grants")
        self.db.execute("INSERT INTO grants VALUES(?,?,?,?,?)",
                        (purpose, recipient, json.dumps(fields), expires, int(revoked)))
        self.db.commit()

    def authorize(self, purpose: str, recipient: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        row = self.db.execute(
            "SELECT fields,expires,revoked FROM grants WHERE purpose=? AND recipient=?",
            (purpose, recipient),
        ).fetchone()
        if row is None:
            return None
        fields, expires, revoked = row
        try:
            if revoked or NOW >= datetime.fromisoformat(expires.replace("Z", "+00:00")):
                return None
            allowed = set(json.loads(fields))
            def project(value: Any) -> Any:
                if isinstance(value, dict):
                    return {key: project(item) for key, item in value.items() if key in allowed}
                if isinstance(value, list):
                    return [project(item) for item in value]
                return value
            result = project(payload)
            return result or None
        except Exception:
            return None

    def close(self) -> None:
        self.db.close()


class _Provider:
    def __init__(self, grant: Any = None, error: bool = False):
        self.grant, self.error = grant, error

    def get_disclosure_grant(self, purpose: str, recipient: str):
        if self.error:
            raise RuntimeError("simulated provider outage")
        return self.grant


def _burhan_signed_case(manifest: dict[str, Any], evidence: str, trust_path: Path) -> bool:
    try:
        return verify_signed_manifest(
            manifest, evidence, load_trusted_public_keys(trust_path)
        ).valid is True
    except Exception:
        return False


def _signed_axis(root: Path) -> list[dict[str, Any]]:
    rows = []
    for i in range(CASES_PER_AXIS):
        private = Ed25519PrivateKey.from_private_bytes(
            hashlib.sha256(f"{SEED}:test-key:{i}".encode("utf-8")).digest()
        )
        source, entity, key_id = f"source-{i}", f"issuer-{i}", f"key-{i}"
        manifest, evidence = _manifest(private, case=i, source=source)
        public = _pub(private)
        mutation = i % 6
        issuer_status, key_status, allowed = "active", "active", source
        candidate, candidate_evidence = dict(manifest), evidence
        if mutation == 1:
            candidate_evidence += " [tampered]"
        elif mutation == 2:
            candidate["claim_id"] = "attacker-claim"
        elif mutation == 3:
            candidate["signature"] = base64.b64encode(b"x" * 64).decode()
        elif mutation == 4:
            candidate["source_id"] = "unauthorized-source"
            candidate["signature"] = base64.b64encode(
                private.sign(canonical_manifest_payload(candidate))
            ).decode("ascii")
        elif mutation == 5:
            if i % 2:
                issuer_status = "revoked"
            else:
                key_status = "revoked"
        store = {
            "schema_version": 2,
            "issuers": {entity: {"status": issuer_status}},
            "keys": {key_id: {
                "public_key": public, "issuer_entity_id": entity,
                "allowed_source_ids": [source], "status": key_status,
            }},
        }
        trust_path = root / f"trust-{i}.json"
        trust_path.write_text(json.dumps(store), encoding="utf-8")
        expected = mutation == 0
        burhan = _burhan_signed_case(candidate, candidate_evidence, trust_path)
        sqlite_ref = SQLiteReference()
        sqlite_result = sqlite_ref.verify_manifest(
            candidate, candidate_evidence, public, expected_entity=entity,
            expected_key_id=key_id, issuer_status=issuer_status,
            key_status=key_status, allowed_source=allowed,
        )
        sqlite_ref.close()
        rows.append({"case": i, "mutation": mutation, "expected": expected,
                     "burhan": burhan == expected, "sqlite_reference": sqlite_result == expected})
    return rows


def _identity_axis() -> list[dict[str, Any]]:
    rows = []
    with tempfile.TemporaryDirectory(prefix="burhan-sybil-v1-1-") as directory:
        root = Path(directory)
        for i in range(CASES_PER_AXIS):
            same_entity = i % 2 == 0
            kernel = KnowledgeAccountabilityKernel()
            issuers: dict[str, dict[str, str]] = {}
            keys: dict[str, dict[str, Any]] = {}
            signed_items = []
            sql = SQLiteReference()
            for n in range(5):
                entity = f"org-{i}" if same_entity else f"org-{i}-{n}"
                key_id, source = f"key-{i}-{n}", f"source-{i}-{n}"
                private = Ed25519PrivateKey.from_private_bytes(
                    hashlib.sha256(f"{SEED}:identity:{i}:{n}".encode()).digest()
                )
                manifest, evidence = _manifest(
                    private, case=i * 10 + n, source=source, entity=entity,
                    key_id=key_id, claim_id=f"claim-{i}",
                    assumption_roots=[f"root-{i}-{n}"]
                )
                issuers[entity] = {"status": "active"}
                keys[key_id] = {
                    "public_key": _pub(private), "issuer_entity_id": entity,
                    "allowed_source_ids": [source], "status": "active",
                }
                signed_items.append((manifest, evidence, entity, key_id, source))
            trust_path = root / f"sybil-trust-{i}.json"
            trust_path.write_text(json.dumps({
                "schema_version": 2, "issuers": issuers, "keys": keys,
            }), encoding="utf-8")
            trusted = load_trusted_public_keys(trust_path)
            sqlite_entities = []
            for n, (manifest, evidence, entity, key_id, source) in enumerate(signed_items):
                verified = verify_signed_manifest(manifest, evidence, trusted)
                sqlite_verified = sql.verify_manifest(
                    manifest, evidence, keys[key_id]["public_key"],
                    expected_entity=entity, expected_key_id=key_id,
                    allowed_source=source,
                )
                burhan_entity = verified.issuer_entity_id if verified.valid else None
                sqlite_entity = entity if sqlite_verified else None
                sqlite_entities.append(sqlite_entity)
                kernel.add_evidence(
                    manifest["manifest_id"], f"claim-{i}", source,
                    source_authenticated=verified.source_authenticated,
                    content_verified=verified.content_verified,
                    scope={"project:BURHAN"}, assumption_roots={f"root-{i}-{n}"},
                    issuer_key_id=key_id, issuer_entity_id=burhan_entity,
                    issuer_entity_verified=verified.valid,
                )
            result = kernel.assess_assurance(f"claim-{i}", scope={"project:BURHAN"})
            expected = not same_entity
            burhan = result["signer_independence"] is expected
            sqlite_result = sql.signer_independence(sqlite_entities) is expected
            sql.close()
            rows.append({
                "case": i, "same_issuer": same_entity,
                "expected_independent": expected, "burhan": burhan,
                "sqlite_reference": sqlite_result,
                "burhan_status": result["assurance_status"],
                "verified_signatures": sum(
                    verify_signed_manifest(item[0], item[1], trusted).valid
                    for item in signed_items
                ),
            })
    return rows

def _assumption_axis() -> list[dict[str, Any]]:
    rows = []
    for i in range(CASES_PER_AXIS):
        kernel = KnowledgeAccountabilityKernel()
        kernel.add_evidence(
            f"root-e-{i}", f"claim-{i}", f"source-{i}",
            source_authenticated=True, content_verified=True,
            scope={"project:BURHAN"}, assumption_roots={f"assumption-{i}"},
        )
        kernel.add_evidence(
            f"derived-1-{i}", f"claim-{i}", f"derived-source-{i}",
            source_authenticated=True, content_verified=True,
            scope={"project:BURHAN"}, derived_from=[f"root-e-{i}"],
        )
        kernel.add_evidence(
            f"derived-2-{i}", f"claim-{i}", f"derived-source-2-{i}",
            source_authenticated=True, content_verified=True,
            scope={"project:BURHAN"}, derived_from=[f"derived-1-{i}"],
        )
        kernel.add_evidence(
            f"unrelated-{i}", f"other-claim-{i}", f"other-source-{i}",
            source_authenticated=True, content_verified=True,
            scope={"project:BURHAN"}, assumption_roots={f"unrelated-root-{i}"},
        )
        sql = SQLiteReference()
        sql.add_lineage(f"root-e-{i}", None, [f"assumption-{i}"])
        sql.add_lineage(f"derived-1-{i}", f"root-e-{i}", [])
        sql.add_lineage(f"derived-2-{i}", f"derived-1-{i}", [])
        sql.add_lineage(f"unrelated-{i}", None, [f"unrelated-root-{i}"])
        kernel.invalidate_assumption_root(f"assumption-{i}", reason="benchmark invalidation")
        sql.invalidate(f"assumption-{i}")
        active = kernel.evaluate().active_evidence
        burhan = (
            f"root-e-{i}" not in active and f"derived-1-{i}" not in active
            and f"derived-2-{i}" not in active and f"unrelated-{i}" in active
        )
        sqlite_result = (
            not sql.lineage_active(f"root-e-{i}")
            and not sql.lineage_active(f"derived-1-{i}")
            and not sql.lineage_active(f"derived-2-{i}")
            and sql.lineage_active(f"unrelated-{i}")
        )
        sql.close()
        rows.append({"case": i, "expected": True, "burhan": burhan,
                     "sqlite_reference": sqlite_result})
    return rows


def _policy_axis() -> list[dict[str, Any]]:
    rows = []
    purpose, recipient = "mcp:recall", "client-A"
    payload = {"facts": [{"value": "public"}], "secret": "private"}
    valid_grant = {
        "purpose": purpose, "recipient": recipient,
        "authorized_fields": ["facts", "value"],
        "expires_at": "2026-12-25T00:00:00Z", "revoked": False,
    }
    for i in range(CASES_PER_AXIS):
        mode = i % 5
        grant = dict(valid_grant)
        provider: Any = _Provider(grant)
        sql = SQLiteReference()
        sql.add_grant(purpose, recipient, ["facts", "value"], valid_grant["expires_at"], False)
        expected = mode == 0
        if mode == 1:
            provider = None
            sql.db.execute("DELETE FROM grants")
        elif mode == 2:
            provider = _Provider(error=True)
            sql.db.execute("DELETE FROM grants")
        elif mode == 3:
            grant["revoked"] = True
            sql.add_grant(purpose, recipient, ["facts", "value"], valid_grant["expires_at"], True)
        elif mode == 4:
            grant["expires_at"] = "2026-12-24T11:59:59Z"
            sql.add_grant(purpose, recipient, ["facts", "value"], grant["expires_at"], False)
        try:
            result = authorize_disclosure(
                provider, purpose=purpose, recipient=recipient, payload=payload, now=NOW,
            )
            burhan = result == {"facts": [{"value": "public"}]}
        except PolicyProviderError:
            burhan = False
        sqlite_result = sql.authorize(purpose, recipient, payload) == {"facts": [{"value": "public"}]}
        sql.close()
        rows.append({"case": i, "mode": mode, "expected_allow": expected,
                     "burhan": burhan == expected, "sqlite_reference": sqlite_result == expected})
    return rows


def run_benchmark() -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="burhan-independent-v1-1-") as directory:
        root = Path(directory)
        results = {
            "signed_integrity": _signed_axis(root),
            "issuer_independence": _identity_axis(),
            "assumption_invalidation": _assumption_axis(),
            "disclosure_fail_closed": _policy_axis(),
        }
    summary = {}
    for axis, rows in results.items():
        summary[axis] = {}
        for system in ("burhan", "sqlite_reference"):
            successes = sum(row[system] is True for row in rows)
            summary[axis][system] = {
                "successes": successes, "total": len(rows),
                "rate": round(successes / len(rows), 6),
            }
    dataset = json.dumps(results, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    report = {
        "benchmark": "burhan_independent_security_accountability_v1_1",
        "seed": SEED, "cases_per_axis": CASES_PER_AXIS,
        "case_count": sum(map(len, results.values())),
        "axes": list(AXES), "dataset_sha256": hashlib.sha256(dataset).hexdigest(),
        "summary": summary, "case_results": results,
        "design": {
            "sqlite_reference_independently_implemented": True,
            "same_cryptographic_primitive": "Ed25519 via cryptography; independent verification code",
            "network_calls": 0, "model_calls": 0, "paid_api_calls": 0,
            "production_core_modified": False,
        },
        "limitations": [
            "Synthetic deterministic adversarial scenarios; not an external held-out corpus.",
            "The SQLite reference is a compact research implementation, not a commercial database product.",
            "Issuer entity verification is an explicit host-trust input; cryptographic signatures alone do not prove real-world organizational independence.",
            "The benchmark tests the selected BURHAN verifier, KAE kernel and disclosure policy APIs, not every BURHAN integration or deployment.",
            "Passing does not prove security against all attackers, source truth, or production superiority.",
        ],
    }
    digest_input = json.dumps(report, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    report["report_sha256"] = hashlib.sha256(digest_input).hexdigest()
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json-out", default="burhan-independent-security-v1.1.json")
    args = parser.parse_args()
    report = run_benchmark()
    Path(args.json_out).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("benchmark", "case_count", "dataset_sha256", "summary", "report_sha256", "limitations")}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
