"""How a running server feels, measured in the background (ADR 0104).

At the chosen interval, four questions are asked to the server on its local RCON, which
takes a few milliseconds and writes nothing in its console; and what Java wrote about its
memory cleaning is read. Everything stays in memory, except the slowdowns.

What is not known is said with its reason (``Missing``), never replaced by a zero.
"""

import logging
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from enum import StrEnum
from pathlib import Path

import psutil
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from minecontrol.core.paths import DataLayout
from minecontrol.db.database import Database
from minecontrol.db.models import (
    Server,
    ServerSlowdown,
    ServerSoftware,
    VitalsLevel,
    VitalsSettings,
)
from minecontrol.db.types import utc_now
from minecontrol.services import vitals_setup
from minecontrol.services.gc_log import FIRST_JAVA, GcLog, GcSummary, Pause
from minecontrol.services.metrics import REUSED_PID_MARGIN, Target
from minecontrol.services.rcon import RconClient, RconError
from minecontrol.services.server_properties import PROPERTIES_FILE, read_properties
from minecontrol.services.vitals_answers import (
    GAME_TIME,
    HEAP,
    TICK_QUERY,
    TICK_TIMES,
    Heap,
    TickState,
    read_game_time,
    read_heap,
    read_longest,
    read_ticks,
)

logger = logging.getLogger(__name__)

HISTORY = 720  # samples: one hour at 5 seconds, two at 10
WARM_UP = 60.0  # seconds after the first answer: a start is always slow
JUST_STARTED = 180.0  # seconds: later, measures may begin on a server that is warm
KEPT_DAYS = 30
KEPT_SLOWDOWNS = 200  # for each server
_CHECK = 1.0  # seconds between two looks at who is due


class Missing(StrEnum):
    """Why a measure is not there."""

    OFF = "off"  # the diagnosis, or its advanced part, is off
    STOPPED = "stopped"
    STARTING = "starting"
    SOFTWARE = "software"  # only Paper tells it safely
    VERSION = "version"  # this version does not tell it
    NEXT_START = "next_start"  # the server was started without what it takes
    NO_ANSWER = "no_answer"
    PAUSED = "paused"  # nobody plays: the game itself stands still
    JAVA = "java"  # Java 8 does not write it
    WAITING = "waiting"  # for the first measures


@dataclass(frozen=True, slots=True)
class VitalsConfig:
    level: VitalsLevel = VitalsLevel.ESSENTIAL
    interval_seconds: int = 10
    slow_tps: float = 18.0
    slow_tick_ms: int = 500


@dataclass(frozen=True, slots=True)
class VitalsSample:
    at: datetime
    tps: float | None = None
    average_ms: float | None = None
    p95_ms: float | None = None
    p99_ms: float | None = None
    longest_ms: float | None = None  # since the measure before
    heap: Heap | None = None


@dataclass(frozen=True, slots=True)
class Reading:
    """What is known of a server now."""

    samples: list[VitalsSample]
    missing: Missing | None  # why the last sample has no ticks
    state: TickState | None
    target_tps: float | None
    heap_missing: Missing | None
    gc: GcSummary | None
    gc_missing: Missing | None


@dataclass(frozen=True, slots=True)
class Around:
    """What was going on during a slowdown."""

    players: int | None = None
    during: tuple[str, ...] = ()


class _Run:
    """One execution of a server."""

    def __init__(
        self, target: Target, process: psutil.Process, software: ServerSoftware, java: int
    ) -> None:
        self.pid = target.pid
        self.started_at = target.started_at
        self.process = process
        self.software = software
        self.java = java
        self.client: RconClient | None = None
        self.gc: GcLog | None = None
        self.due = 0.0
        self.samples: deque[VitalsSample] = deque(maxlen=HISTORY)
        self.missing: Missing | None = Missing.WAITING
        self.heap_missing: Missing | None = Missing.WAITING
        self.gc_missing: Missing | None = Missing.WAITING
        self.state: TickState | None = None
        self.target_tps: float | None = None
        self.before: tuple[int, float] | None = None  # game time, and the clock then
        self.warm_at: float | None = None
        self.slow: int | None = None  # the slowdown that goes on
        self.pausing = False  # the game may stand still while nobody plays
        self.was_still = False


class VitalsSampler:
    def __init__(
        self,
        database: Database,
        layout: DataLayout,
        targets: Callable[[], list[Target]],
        *,
        is_ready: Callable[[str], bool],
        around: Callable[[str], Around] = lambda _server_id: Around(),
        clock: Callable[[], datetime] = utc_now,
        monotonic: Callable[[], float] = time.monotonic,
        check: Callable[[psutil.Process, vitals_setup.RconEndpoint], bool] = (
            vitals_setup.is_listening
        ),
    ) -> None:
        self.database = database
        self.layout = layout
        self.targets = targets
        self.is_ready = is_ready
        self.around = around
        self.clock = clock
        self.monotonic = monotonic
        self.check = check
        self._runs: dict[str, _Run] = {}
        self._configs: dict[str, VitalsConfig] = {}
        # when each run is warm, by its PID: kept while the diagnosis is off for a moment
        self._warm: dict[str, tuple[int, float]] = {}
        self._lock = threading.Lock()  # what the readers see
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # ------------------------------------------------------------------ settings

    def config(self, server_id: str) -> VitalsConfig:
        with self._lock:
            known = self._configs.get(server_id)
        if known is not None:
            return known
        with self.database.session() as session:
            row = session.get(VitalsSettings, server_id)
            found = (
                VitalsConfig()
                if row is None
                else VitalsConfig(row.level, row.interval_seconds, row.slow_tps, row.slow_tick_ms)
            )
        with self._lock:
            return self._configs.setdefault(server_id, found)

    def configure(self, server_id: str, config: VitalsConfig) -> None:
        with self.database.session() as session:
            session.merge(
                VitalsSettings(
                    server_id=server_id,
                    level=config.level,
                    interval_seconds=config.interval_seconds,
                    slow_tps=config.slow_tps,
                    slow_tick_ms=config.slow_tick_ms,
                )
            )
            session.commit()
        with self._lock:
            self._configs[server_id] = config
            run = self._runs.get(server_id)
            if run is not None:
                run.due = 0.0

    # ------------------------------------------------------------------ lifecycle

    def start(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._loop, name="vitals", daemon=True)
            self._thread.start()

    def shutdown(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)
        for run in self._runs.values():
            if run.client is not None:
                run.client.close()

    def _loop(self) -> None:
        while not self._stop.wait(_CHECK):
            self.sample()

    # ------------------------------------------------------------------ measures

    def sample(self) -> None:
        """Measures the servers whose turn it is (called by the thread, or by tests)."""
        try:
            targets = self.targets()
        except Exception:
            logger.exception("Could not list the servers to diagnose")
            return
        self._leave({target.server_id for target in targets})
        for target in targets:
            try:
                config = self.config(target.server_id)
                if config.level is VitalsLevel.OFF:
                    self._leave({t.server_id for t in targets} - {target.server_id})
                    continue
                run = self._run(target)
                if run is not None and self.monotonic() >= run.due:
                    run.due = self.monotonic() + config.interval_seconds
                    self._measure(target.server_id, run, config)
            except Exception:
                logger.exception("Could not diagnose server %s", target.server_id)

    def _leave(self, still: set[str]) -> None:
        """Those that stopped: nothing is known of them any more."""
        with self._lock:
            gone = [self._runs.pop(server_id) for server_id in self._runs.keys() - still]
        for run in gone:
            if run.client is not None:
                run.client.close()

    def _run(self, target: Target) -> _Run | None:
        with self._lock:
            known = self._runs.get(target.server_id)
        if known is not None and known.pid == target.pid:
            return known
        try:
            process = psutil.Process(target.pid)
            if process.create_time() > target.started_at.timestamp() + REUSED_PID_MARGIN:
                return None  # another program took this PID
        except psutil.Error:
            return None
        with self.database.session() as session:
            server = session.get(Server, target.server_id)
            if server is None:
                return None
            run = _Run(target, process, server.software, server.java_major)
        directory = self.layout.server_dir(target.server_id)
        run.gc = GcLog(directory)
        run.pausing = _pauses_when_empty(directory)
        with self._lock:
            self._runs[target.server_id] = run
        if known is not None and known.client is not None:
            known.client.close()
        return run

    def _measure(self, server_id: str, run: _Run, config: VitalsConfig) -> None:
        pauses = self._read_gc(run)
        sample = VitalsSample(self.clock())
        client = self._connect(server_id, run)
        if client is not None:
            try:
                sample = self._ask(server_id, run, client)
            except RconError as exc:
                logger.debug("Server %s did not answer: %s", server_id, exc)
                with self._lock:
                    run.missing = run.heap_missing = Missing.NO_ANSWER
        if client is not None or run.samples:
            with self._lock:
                run.samples.append(sample)
        self._judge(server_id, run, sample, pauses, config)

    def _read_gc(self, run: _Run) -> list[Pause]:
        with self._lock:
            pauses = run.gc.read() if run.gc is not None else None
            if pauses is not None:
                run.gc_missing = None
            else:
                run.gc_missing = Missing.JAVA if run.java < FIRST_JAVA else Missing.NEXT_START
        return pauses or []

    def _connect(self, server_id: str, run: _Run) -> RconClient | None:
        if run.client is not None:
            return run.client
        directory = self.layout.server_dir(server_id)
        found = vitals_setup.endpoint(directory)
        if found is not None and self.check(run.process, found):
            run.client = RconClient(found.port, found.password)
            return run.client
        if not self.is_ready(server_id):
            why = Missing.STARTING
        elif run.software is not ServerSoftware.PAPER:
            why = Missing.SOFTWARE
        elif found is None and not vitals_setup.stays_local(directory):
            why = Missing.VERSION
        else:
            why = Missing.NEXT_START
        with self._lock:
            run.missing = run.heap_missing = why
        if why in (Missing.SOFTWARE, Missing.VERSION):  # it stays so for this run
            run.due = self.monotonic() + 60
        return None

    def _ask(self, server_id: str, run: _Run, client: RconClient) -> VitalsSample:
        game_time = read_game_time(client.ask(GAME_TIME))
        now = self.monotonic()
        ticks = read_ticks(client.ask(TICK_QUERY))
        longest = read_longest(client.ask(TICK_TIMES))
        heap = read_heap(client.ask(HEAP))
        before, run.before = run.before, None if game_time is None else (game_time, now)
        if run.warm_at is None:
            pid, warm_at = self._warm.get(server_id, (0, 0.0))
            if pid != run.pid:
                up = (self.clock() - run.started_at).total_seconds()
                warm_at = now + (WARM_UP if up < JUST_STARTED else 0.0)
                self._warm[server_id] = (run.pid, warm_at)
            run.warm_at = warm_at

        tps: float | None = None
        still = False
        window = 2
        if before is not None and game_time is not None and now > before[1]:
            passed, elapsed = game_time - before[0], now - before[1]
            window = 0 if elapsed <= 5.5 else 1 if elapsed <= 10.5 else 2
            running = ticks is None or ticks.state is TickState.RUNNING
            still = passed == 0 and running
            if passed >= 0:
                target = 20.0 if ticks is None else ticks.target
                tps = passed / elapsed
                if ticks is None or ticks.state is not TickState.SPRINTING:
                    tps = min(tps, target)
                short = longest is not None and longest[window] < 1000 / target
                if running and run.pausing and tps < 0.95 * target and short:
                    tps = None  # it stood still for a part of that time: nothing was slow
            if run.was_still:
                tps = None
        run.was_still = still
        with self._lock:
            run.state = None if ticks is None else ticks.state
            run.target_tps = None if ticks is None else ticks.target
            run.heap_missing = Missing.VERSION if heap is None else None
            if still:
                run.missing = Missing.PAUSED
            elif ticks is None and tps is None:
                run.missing = Missing.VERSION if game_time is None else Missing.WAITING
            else:
                run.missing = None
        sample = VitalsSample(self.clock(), heap=heap)
        if still:
            return sample
        sample = replace(sample, tps=None if tps is None else round(tps, 1))
        if longest is not None:
            sample = replace(sample, longest_ms=longest[window])
        if ticks is not None:
            sample = replace(
                sample, average_ms=ticks.average_ms, p95_ms=ticks.p95_ms, p99_ms=ticks.p99_ms
            )
        return sample

    # ------------------------------------------------------------------ slowdowns

    def _judge(
        self,
        server_id: str,
        run: _Run,
        sample: VitalsSample,
        pauses: list[Pause],
        config: VitalsConfig,
    ) -> None:
        """A slowdown lasts as long as the measures are bad, one after the other."""
        if sample.tps is None or run.warm_at is None or self.monotonic() < run.warm_at:
            return  # unknown is neither good nor bad
        running = run.state in (None, TickState.RUNNING)  # not when somebody froze the game
        # a rate that was lowered on purpose (« /tick rate ») is no slowdown
        low = running and sample.tps < config.slow_tps * (run.target_tps or 20.0) / 20.0
        long = sample.longest_ms is not None and sample.longest_ms >= config.slow_tick_ms
        if not low and not long:
            run.slow = None
            return
        gc_ms = max((pause.ms for pause in pauses), default=None)
        with self.database.session() as session:
            row = None if run.slow is None else session.get(ServerSlowdown, run.slow)
            if row is None:
                around = self.around(server_id)
                row = ServerSlowdown(
                    server_id=server_id,
                    started_at=sample.at,
                    ended_at=sample.at,
                    lowest_tps=sample.tps,
                    longest_tick_ms=sample.longest_ms,
                    gc_ms=gc_ms,
                    players=around.players,
                    during=list(around.during),
                )
                session.add(row)
                session.flush()
                self._prune(session, server_id, sample.at)
            else:
                row.ended_at = sample.at
                row.lowest_tps = _least(row.lowest_tps, sample.tps)
                row.longest_tick_ms = _most(row.longest_tick_ms, sample.longest_ms)
                row.gc_ms = _most(row.gc_ms, gc_ms)
            session.commit()
            run.slow = row.id

    @staticmethod
    def _prune(session: Session, server_id: str, now: datetime) -> None:
        mine = ServerSlowdown.server_id == server_id
        old = ServerSlowdown.started_at < now - timedelta(days=KEPT_DAYS)
        kept = select(ServerSlowdown.id).where(mine).order_by(ServerSlowdown.id.desc())
        kept = kept.limit(KEPT_SLOWDOWNS)
        session.execute(
            delete(ServerSlowdown).where(mine, or_(old, ServerSlowdown.id.not_in(kept)))
        )

    # ------------------------------------------------------------------ readers

    def reading(self, server_id: str, pid: int | None) -> Reading | None:
        """None: this run was not measured yet, or the server is stopped."""
        with self._lock:
            run = self._runs.get(server_id)
            if run is None or run.pid != pid:
                return None
            gc = run.gc.summary(self.clock()) if run.gc and run.gc_missing is None else None
            return Reading(
                samples=list(run.samples),
                missing=run.missing,
                state=run.state,
                target_tps=run.target_tps,
                heap_missing=run.heap_missing,
                gc=gc,
                gc_missing=run.gc_missing,
            )

    def client(self, server_id: str, pid: int) -> RconClient | Missing:
        """The line to a running server, for a question that somebody asks now."""
        if server_id not in {target.server_id for target in self.targets()}:
            return Missing.STOPPED  # or about to be
        with self._lock:
            run = self._runs.get(server_id)
            if run is None or run.pid != pid:
                return Missing.WAITING
            return run.client or run.missing or Missing.NO_ANSWER

    @staticmethod
    def slowdowns(session: Session, server_id: str, limit: int = 50) -> list[ServerSlowdown]:
        """Newest first."""
        query = select(ServerSlowdown).where(ServerSlowdown.server_id == server_id)
        query = query.order_by(ServerSlowdown.started_at.desc(), ServerSlowdown.id.desc())
        return list(session.scalars(query.limit(limit)))


def _least(first: float | None, second: float | None) -> float | None:
    return min((v for v in (first, second) if v is not None), default=None)


def _most(first: float | None, second: float | None) -> float | None:
    return max((v for v in (first, second) if v is not None), default=None)


def _pauses_when_empty(directory: Path) -> bool:
    value = read_properties(directory / PROPERTIES_FILE).get("pause-when-empty-seconds", "0")
    return value.isascii() and value.isdigit() and int(value) > 0
