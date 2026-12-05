"""Resource use of the running servers, sampled in the background (ADR 0016).

Every ``SAMPLE_INTERVAL`` seconds, each running server process (started by
MineControl or orphaned) is measured with psutil:

- **CPU**: share of the whole machine (100 % = every core busy), so that it
  compares with the dashboard's CPU;
- **memory**: resident memory of the Java process (working set on Windows);
- **players**: connected players, from ``PlayerProbe`` (MSMP, else the
  console).

Samples are kept in memory only: the last ``HISTORY_SAMPLES`` per server
(one hour). A new run of a server starts a new history; the history of a
stopped server stays until it starts again or is deleted. Nothing is written
to disk.
"""

import logging
import threading
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

import psutil

from minecontrol.db.types import utc_now
from minecontrol.services.players import Players

logger = logging.getLogger(__name__)

SAMPLE_INTERVAL = 5.0  # seconds
HISTORY_SAMPLES = 720  # one hour at SAMPLE_INTERVAL
# A server's process is created just before its run is recorded. One created
# later is another program that took the PID of a process that has exited
# (Windows reuses PIDs quickly): it is not measured. The margin covers clock
# rounding.
REUSED_PID_MARGIN = 2.0  # seconds


@dataclass(frozen=True, slots=True)
class Target:
    """A server process to measure."""

    server_id: str
    pid: int
    started_at: datetime


@dataclass(frozen=True, slots=True)
class MetricSample:
    at: datetime
    cpu_percent: float | None  # None: first measure of a process (no interval yet)
    memory_bytes: int
    players: int | None  # None: unknown (an orphan without MSMP)


class _Watched:
    def __init__(self, target: Target, process: psutil.Process, max_samples: int) -> None:
        self.pid = target.pid
        self.started_at = target.started_at
        self.process = process
        self.samples: deque[MetricSample] = deque(maxlen=max_samples)
        self.players: Players | None = None  # who, at the last sample


class MetricsSampler:
    """Measures the targets' processes; thread-safe readers."""

    def __init__(
        self,
        targets: Callable[[], list[Target]],
        *,
        players: Callable[[str, psutil.Process], Players | None] | None = None,
        interval: float = SAMPLE_INTERVAL,
        max_samples: int = HISTORY_SAMPLES,
        cpu_count: int | None = None,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.targets = targets
        self.probe = players
        self.interval = interval
        self.max_samples = max_samples
        self.cpu_count = cpu_count or psutil.cpu_count() or 1
        self.clock = clock
        self._watched: dict[str, _Watched] = {}
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # ------------------------------------------------------------------ lifecycle

    def start(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._loop, name="metrics", daemon=True)
            self._thread.start()

    def shutdown(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)

    # ------------------------------------------------------------------ sampling

    def sample(self) -> None:
        """Measure every target once (called by the thread, or by tests)."""
        try:
            targets = self.targets()
        except Exception:
            logger.exception("Could not list the servers to measure")
            return
        for target in targets:
            watched = self._watch(target)
            if watched is None:
                continue
            measured = self._measure(watched)
            if measured is None:
                continue
            players = self._players(target.server_id, watched)
            sample = MetricSample(
                measured.at,
                measured.cpu_percent,
                measured.memory_bytes,
                len(players.names) if players else None,
            )
            with self._lock:
                watched.samples.append(sample)
                watched.players = players

    def _players(self, server_id: str, watched: _Watched) -> Players | None:
        if self.probe is None:
            return None
        try:
            return self.probe(server_id, watched.process)
        except Exception:
            logger.exception("Could not count the players of %s", server_id)
            return None

    def _watch(self, target: Target) -> _Watched | None:
        """The process being followed for this run; a new run starts a new history."""
        with self._lock:
            watched = self._watched.get(target.server_id)
            if watched is not None and watched.pid == target.pid:
                return watched
        try:
            process = psutil.Process(target.pid)
            created = process.create_time()
        except psutil.Error:
            return None  # exited in between
        if created > target.started_at.timestamp() + REUSED_PID_MARGIN:
            return None  # the server's process exited, its PID was reused
        watched = _Watched(target, process, self.max_samples)
        with self._lock:
            self._watched[target.server_id] = watched
        return watched

    def _measure(self, watched: _Watched) -> MetricSample | None:
        try:
            with watched.process.oneshot():
                first = not watched.samples
                cpu = watched.process.cpu_percent(None)  # since the previous call
                memory = watched.process.memory_info().rss
        except psutil.Error:
            return None  # exited, or access denied
        return MetricSample(
            at=self.clock(),
            cpu_percent=None if first else round(cpu / self.cpu_count, 1),
            memory_bytes=memory,
            players=None,
        )

    def _loop(self) -> None:
        while not self._stop.wait(self.interval):
            self.sample()

    # ------------------------------------------------------------------ readers

    def history(self, server_id: str) -> list[MetricSample]:
        """Oldest first, for the last (or current) run of this server."""
        with self._lock:
            watched = self._watched.get(server_id)
            return list(watched.samples) if watched else []

    def latest(self, server_id: str, pid: int | None = None) -> MetricSample | None:
        """The last sample; with ``pid``, only if it belongs to that process."""
        with self._lock:
            watched = self._watched.get(server_id)
            if watched is None or not watched.samples or (pid is not None and watched.pid != pid):
                return None
            return watched.samples[-1]

    def players(self, server_id: str, pid: int | None = None) -> Players | None:
        """Who was connected at the last sample (same rule as ``latest``)."""
        with self._lock:
            watched = self._watched.get(server_id)
            if watched is None or (pid is not None and watched.pid != pid):
                return None
            return watched.players

    def forget(self, server_id: str) -> None:
        """The server was deleted."""
        with self._lock:
            self._watched.pop(server_id, None)
