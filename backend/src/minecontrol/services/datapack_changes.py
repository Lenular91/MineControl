"""Datapack changes waiting for a reload, per running server (ADR 0034).

Kept in memory: a change made while a server runs is noted; starting the
server (or a ``reload``) applies it. A change to world generation needs a
restart: ``reload`` does not regenerate anything.
"""

import threading
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Pending:
    worldgen: bool


class DatapackChanges:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._pending: dict[str, Pending] = {}

    def changed(self, server_id: str, *, worldgen: bool) -> None:
        with self._lock:
            before = self._pending.get(server_id)
            self._pending[server_id] = Pending(worldgen or (before is not None and before.worldgen))

    def pending(self, server_id: str) -> Pending | None:
        with self._lock:
            return self._pending.get(server_id)

    def clear(self, server_id: str) -> None:
        """Also a ``ProcessManager`` start listener: a start loads every datapack."""
        with self._lock:
            self._pending.pop(server_id, None)
