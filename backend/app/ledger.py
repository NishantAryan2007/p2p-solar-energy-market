"""Tamper-evident trade ledger: a SHA-256 hash chain stored in SQLite.

Each block stores the hash of the previous block, so editing any old block
breaks the chain from that point onward. Balances are NOT stored: they are
always computed from the ledger entries (single source of truth).
"""

import hashlib
import json
import sqlite3
import threading
import time
from typing import Any

GENESIS_HASH = "0" * 64  # "previous hash" of the very first block


def canonical(obj: Any, ndigits: int = 6) -> str:
    """Same data -> same text, always. Sorted keys, no spaces, floats rounded."""

    def norm(x: Any) -> Any:
        if isinstance(x, float):
            return round(x, ndigits)
        if isinstance(x, dict):
            return {k: norm(v) for k, v in x.items()}
        if isinstance(x, list | tuple):
            return [norm(v) for v in x]
        return x

    return json.dumps(norm(obj), sort_keys=True, separators=(",", ":"))


def compute_hash(idx: int, ts: float, interval: int, payload: str, prev_hash: str) -> str:
    raw = json.dumps([idx, ts, interval, payload, prev_hash], separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


class Ledger:
    def __init__(self, path: str = ":memory:") -> None:
        # check_same_thread=False + a lock: FastAPI serves requests from several threads
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        self._db.execute(
            """CREATE TABLE IF NOT EXISTS ledger(
                idx INTEGER PRIMARY KEY, ts REAL, interval INTEGER,
                payload TEXT, prev_hash TEXT, hash TEXT)"""
        )
        self._db.commit()

    def close(self) -> None:
        self._db.close()

    def append(
        self, interval: int, trade: dict[str, Any], ts: float | None = None
    ) -> dict[str, Any]:
        """Add one trade as a new block and return it."""
        payload = canonical(trade)
        ts = time.time() if ts is None else ts
        with self._lock:
            row = self._db.execute(
                "SELECT idx, hash FROM ledger ORDER BY idx DESC LIMIT 1"
            ).fetchone()
            idx, prev = (row[0] + 1, row[1]) if row else (0, GENESIS_HASH)
            h = compute_hash(idx, ts, interval, payload, prev)
            self._db.execute(
                "INSERT INTO ledger VALUES (?,?,?,?,?,?)",
                (idx, ts, interval, payload, prev, h),
            )
            self._db.commit()
        return {
            "idx": idx,
            "ts": ts,
            "interval": interval,
            "payload": json.loads(payload),
            "prev_hash": prev,
            "hash": h,
        }

    def head(self) -> str:
        """Hash of the latest block. Save it somewhere else as an anchor."""
        row = self._db.execute("SELECT hash FROM ledger ORDER BY idx DESC LIMIT 1").fetchone()
        return str(row[0]) if row else GENESIS_HASH

    def blocks(self, limit: int | None = None) -> list[dict[str, Any]]:
        """All blocks in order, or only the latest `limit` blocks."""
        rows = self._db.execute(
            "SELECT idx, ts, interval, payload, prev_hash, hash FROM ledger ORDER BY idx"
        ).fetchall()
        if limit:
            rows = rows[-limit:]
        return [
            {
                "idx": i,
                "ts": ts,
                "interval": iv,
                "payload": json.loads(p),
                "prev_hash": ph,
                "hash": h,
            }
            for i, ts, iv, p, ph, h in rows
        ]

    def verify(self, expected_head: str | None = None) -> dict[str, Any]:
        """Walk the chain and recompute every hash.

        expected_head = a head hash you saved earlier. Without it, an attacker who
        rewrites ALL hashes after editing a block would still pass verification.
        """
        prev, expected_idx = GENESIS_HASH, 0
        rows = self._db.execute(
            "SELECT idx, ts, interval, payload, prev_hash, hash FROM ledger ORDER BY idx"
        )
        for idx, ts, interval, payload, p, h in rows:
            if idx != expected_idx:
                return {
                    "valid": False,
                    "broken_at": expected_idx,
                    "reason": "block missing or out of order",
                }
            if p != prev:
                return {
                    "valid": False,
                    "broken_at": idx,
                    "reason": "link to previous block broken",
                }
            if h != compute_hash(idx, ts, interval, payload, prev):
                return {
                    "valid": False,
                    "broken_at": idx,
                    "reason": "block contents were changed",
                }
            prev, expected_idx = h, expected_idx + 1
        if expected_head is not None and prev != expected_head:
            return {
                "valid": False,
                "broken_at": None,
                "reason": "chain head does not match the saved anchor",
            }
        return {"valid": True, "blocks": expected_idx, "head": prev}

    def balances(self) -> dict[str, dict[str, float]]:
        """Per-house totals computed from the ledger entries."""
        out: dict[str, dict[str, float]] = {}

        def acct(h: str) -> dict[str, float]:
            return out.setdefault(
                h, {"earned": 0.0, "spent": 0.0, "kwh_sold": 0.0, "kwh_bought": 0.0}
            )

        for (payload,) in self._db.execute("SELECT payload FROM ledger ORDER BY idx"):
            t = json.loads(payload)
            if "seller" not in t:
                continue
            value = t["kwh"] * t["price"]
            acct(t["seller"])["earned"] += value
            acct(t["seller"])["kwh_sold"] += t["kwh"]
            acct(t["buyer"])["spent"] += value
            acct(t["buyer"])["kwh_bought"] += t["kwh"]
        for a in out.values():
            a["net"] = a["earned"] - a["spent"]
            for k in a:
                a[k] = round(a[k], 4)
        return out

    def tamper_for_demo(self, idx: int, kwh: float) -> bool:
        """DEMO ONLY: change the kWh of one trade directly in SQL, without fixing hashes."""
        with self._lock:
            row = self._db.execute("SELECT payload FROM ledger WHERE idx=?", (idx,)).fetchone()
            if not row:
                return False
            payload = json.loads(row[0])
            payload["kwh"] = kwh
            self._db.execute("UPDATE ledger SET payload=? WHERE idx=?", (json.dumps(payload), idx))
            self._db.commit()
        return True
