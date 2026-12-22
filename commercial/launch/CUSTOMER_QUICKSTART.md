# BURHAN Portable Memory SDK 2.0.0 — Customer Quickstart

**Status:** Private technical preview. This guide supports a controlled evaluation, not a production deployment approval.

## 1. What you received

The pilot ZIP contains:
- `burhan-2.0.0-py3-none-any.whl` — installable Python distribution.
- `CUSTOMER_README.md` — short package overview.
- `VERIFICATION.txt` — release checks reported for the tested build.

The source archive is distributed separately and is not part of this customer ZIP.

## 2. Requirements and current validation boundary

- Python 3.9 or newer is declared in package metadata.
- The release workflow reported here was executed on Python 3.14.
- Do not interpret the metadata floor as proof that every Python version or operating system has been tested.
- Use a clean virtual environment.
- Start with synthetic, non-sensitive data only.

## 3. Install

Extract the ZIP, open a terminal in the extracted folder, then run:

```bash
python -m venv .venv
```

Activate it:

**macOS / Linux**
```bash
source .venv/bin/activate
```

**Windows PowerShell**
```powershell
.venv\Scripts\Activate.ps1
```

Install the wheel:

```bash
python -m pip install --upgrade pip
python -m pip install ./burhan-2.0.0-py3-none-any.whl
```

This is a local wheel installation. It is not a PyPI installation.

## 4. Verify the public import

```bash
python -c "from burhan import PortableMemorySDK; print('BURHAN SDK import: OK')"
```

## 5. Minimal offline persistence check

Save as `pilot_smoke.py`:

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from burhan import PortableMemorySDK

def offline_model(messages):
    return "offline pilot"

with TemporaryDirectory() as folder:
    store = str(Path(folder) / "pilot-memory.json")

    first = PortableMemorySDK(
        offline_model,
        agent_id="customer-pilot-001",
        storage_path=store,
    )
    first.remember("sample_project", "status", "active")

    second = PortableMemorySDK(
        offline_model,
        agent_id="customer-pilot-001",
        storage_path=store,
    )
    result = second.recall("sample_project", "status")
    print(result)

    assert result
    assert any(
        fact.get("value") == "active"
        for fact in result.get("facts", [])
    )
    print("PILOT PERSISTENCE CHECK: PASS")
```

Run:

```bash
python pilot_smoke.py
```

## 6. Integration contract

The host application supplies a callable with this shape:

`model(messages) -> text`

The host application remains responsible for provider authentication, request/response adaptation, authorization, secrets, tool execution, tenant boundaries, backups, retention, and monitoring. Provider compatibility must be tested with the customer's adapter; no universal provider compatibility is claimed.

Use the same stable `agent_id` and `storage_path` when reopening the same logical memory store. Do not share one store between unrelated agents or tenants.

## 7. Evaluation sequence

1. Save a synthetic fact.
2. Create a fresh SDK instance using the same identity and storage path.
3. Recall the fact.
4. Correct it with `update=True`.
5. Request history and inspect the superseded value.
6. Test untrusted-input handling.
7. Export and inspect `audit_snapshot_html()`.
8. Record Python version, OS, package hash, source revision if available, outputs, and limitations.

## 8. Data and safety boundaries

For this preview, do not use production secrets, payment information, health information, personal records, or other sensitive data. The SDK does not currently claim encryption at rest, security certification, multi-tenant isolation, source authentication, or managed cloud hosting.

Do not expose the storage file or audit export publicly. Apply the host application's access controls and backup/deletion policies.

## 9. Support and feedback

Record reproducible issues with:
- Python version and operating system;
- exact SDK operation and minimal synthetic example;
- expected versus observed result;
- traceback with secrets and personal data removed;
- package SHA-256.

Do not send API keys, credentials, private customer data, or the memory store itself in a support report.
