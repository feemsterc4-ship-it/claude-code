"""In-memory store of pending per-user actions awaiting a YES/NO confirmation.

This is process-local and resets on restart — fine for a single-process local
bot. For a multi-worker or persistent deployment, back this with Redis or a DB.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field


@dataclass
class PendingAction:
    kind: str  # "watchlist" | "buy"
    symbol: str
    created_at: float = field(default_factory=time.time)


class PendingStore:
    def __init__(self, ttl: int = 900):
        self.ttl = ttl
        self._d: dict[str, PendingAction] = {}
        self._lock = threading.Lock()

    def set(self, user: str, action: PendingAction) -> None:
        with self._lock:
            self._d[user] = action

    def pop(self, user: str) -> PendingAction | None:
        with self._lock:
            action = self._d.pop(user, None)
        if action and (time.time() - action.created_at) <= self.ttl:
            return action
        return None

    def clear(self, user: str) -> None:
        with self._lock:
            self._d.pop(user, None)
