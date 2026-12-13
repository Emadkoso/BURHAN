"""Process-safe file coordination and tenant/agent storage namespacing."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path


def namespaced_path(
    base_path: str, tenant_id: str, agent_id: str, user_id: str = ""
) -> Path:
    """Return a stable, opaque storage path for a trusted tenant/agent pair."""
    if not isinstance(tenant_id, str) or not tenant_id.strip():
        raise ValueError("tenant_id must be a non-empty trusted identifier")
    if not isinstance(agent_id, str) or not agent_id.strip():
        raise ValueError("agent_id must be a non-empty stable identifier")
    base = Path(base_path)
    digest = hashlib.sha256(
        (tenant_id.strip() + "\\0" + agent_id.strip() + "\\0" + user_id.strip()).encode("utf-8")
    ).hexdigest()
    return base.parent / (base.name + ".namespaces") / digest / base.name


class FileLock:
    """Advisory cross-process lock for a local persistence file.

    Cooperating local processes are serialized. This is not a distributed
    lock and does not promise safety on network filesystems.
    """
    def __init__(self, lock_path: str) -> None:
        self.path = Path(lock_path)
        self._handle = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._handle = self.path.open("a+b")
        if os.name == "nt":
            import msvcrt
            self._handle.seek(0)
            if self._handle.read(1) == b"":
                self._handle.write(b"0")
                self._handle.flush()
            self._handle.seek(0)
            msvcrt.locking(self._handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(self._handle.fileno(), fcntl.LOCK_EX)
        return self

    def __exit__(self, exc_type, exc, tb):
        if self._handle is not None:
            if os.name == "nt":
                import msvcrt
                self._handle.seek(0)
                msvcrt.locking(self._handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(self._handle.fileno(), fcntl.LOCK_UN)
            self._handle.close()
            self._handle = None
        return False
