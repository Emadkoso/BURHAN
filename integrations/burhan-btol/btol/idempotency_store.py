"""SQLite-backed atomic exactly-once closure registry."""
from __future__ import annotations
import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, Optional

class IdempotencyStore:
    def __init__(self, path: str):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS closures (
                turn_id TEXT NOT NULL,
                n INTEGER NOT NULL,
                payload_json TEXT NOT NULL,
                PRIMARY KEY (turn_id, n)
            )""")

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        db.execute("PRAGMA busy_timeout=30000")
        return db

    def commit_once(self, turn_id: str, n: int, payload: Dict[str, Any]) -> bool:
        if not turn_id or not isinstance(n, int) or n < 0:
            raise ValueError("turn_id and non-negative integer n are required")
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            try:
                db.execute("INSERT INTO closures(turn_id,n,payload_json) VALUES(?,?,?)", (turn_id, n, encoded))
            except sqlite3.IntegrityError:
                db.execute("ROLLBACK")
                return False
            db.execute("COMMIT")
            return True
        finally:
            db.close()

    def get(self, turn_id: str, n: int) -> Optional[Dict[str, Any]]:
        with self._connect() as db:
            row = db.execute("SELECT payload_json FROM closures WHERE turn_id=? AND n=?", (turn_id, n)).fetchone()
        return json.loads(row[0]) if row else None
