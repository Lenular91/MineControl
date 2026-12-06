"""Ticks per second of a running server, measured when the user asks (ADR 0021).

No version gives the tick rate without a console command: the management
protocol (MSMP) has none. So, on demand only:

- **Paper**: ``tps`` answers ``TPS from last 1m, 5m, 15m: 20.0, 20.0, 20.0``;
  the 1-minute value is kept.
- **Vanilla 1.20.3+** (``/tick``, snapshot 23w43a): ``tick query`` gives the
  state, the target rate and the average time per tick (MSPT); the rate is
  the target, or less when a tick takes longer than its share of a second.
- Older Vanilla versions have no such command: ``tps_unsupported``.

The command goes through ``Lifecycle.send_internal``: it is echoed in the
console, so the user sees what was sent, but kept out of their history. Only
lines written by the server after it was sent are read, and only lines that
start with the logger's prefix: a player writing the same words in the chat
does not count. The last measure of each server is kept in memory, for the
current run only.
"""

import re
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum

from minecontrol.db.models import ServerSoftware
from minecontrol.db.types import utc_now
from minecontrol.services.catalog import VersionSummary
from minecontrol.services.console import ConsoleHub
from minecontrol.services.errors import RuleViolationError, UnavailableError
from minecontrol.services.lifecycle import Lifecycle

ANSWER_TIMEOUT = 3.0
ANSWER_POLL = 0.1
PAPER_COMMAND = "tps"
VANILLA_COMMAND = "tick query"
FIRST_TICK_COMMAND = datetime(2023, 10, 25, tzinfo=UTC)  # 23w43a added /tick

# "[12:00:00 INFO]: …" (Paper) or "[12:00:00] [Server thread/INFO]: …" (Vanilla),
# then "System chat: " where the server logs its own messages that way
# (Vanilla 26.x, seen in a real run). A player's message ("<Bob> …") does not
# match: only the server writes "System chat:" right after the prefix.
_PREFIX = r"^(?:\[[^\]]*\] ?){1,2}: (?:System chat: )?"
_NUMBER = r"\d{1,6}(?:[.,]\d{1,6})?"
_PAPER = re.compile(
    _PREFIX + rf"TPS from last 1m, 5m, 15m: \*?(?P<one>{_NUMBER}), \*?{_NUMBER}, \*?{_NUMBER}\s*$"
)
_STATE = re.compile(_PREFIX + r"The game is (?P<state>.{1,80}?)\.?\s*$")
_RATE = re.compile(_PREFIX + r"Target tick rate: (?P<rate>" + _NUMBER + r") per second")
_MSPT = re.compile(r"^(?:" + _PREFIX[1:] + r")?Average time per tick: (?P<mspt>" + _NUMBER + r")ms")


class TickState(StrEnum):
    NORMAL = "normal"
    LAGGING = "lagging"  # cannot keep up with the target rate
    FROZEN = "frozen"  # /tick freeze
    SPRINTING = "sprinting"  # /tick sprint


@dataclass(frozen=True, slots=True)
class TpsReading:
    tps: float
    target: float
    mspt: float | None  # average time per tick (Vanilla only)
    state: TickState | None  # Vanilla only
    command: str
    measured_at: datetime


def _number(text: str) -> float:
    return float(text.replace(",", "."))


def _state(text: str) -> TickState | None:
    if text.startswith("running normally"):
        return TickState.NORMAL
    if text.startswith("running, but"):
        return TickState.LAGGING
    if text.startswith("frozen"):
        return TickState.FROZEN
    if text.startswith("sprinting"):
        return TickState.SPRINTING
    return None


def parse_paper(lines: Sequence[str], at: datetime) -> TpsReading | None:
    for line in lines:
        match = _PAPER.search(line)
        if match:
            return TpsReading(
                tps=min(_number(match["one"]), 20.0),
                target=20.0,
                mspt=None,
                state=None,
                command=PAPER_COMMAND,
                measured_at=at,
            )
    return None


def parse_tick_query(lines: Sequence[str], at: datetime) -> TpsReading | None:
    """The answer once its rate and its average time per tick were both read."""
    state: TickState | None = None
    rate: float | None = None
    for line in lines:
        if state is None and (match := _STATE.search(line)):
            state = _state(match["state"])
        elif rate is None and (match := _RATE.search(line)):
            rate = _number(match["rate"])
        elif rate is not None and (match := _MSPT.search(line)):
            mspt = _number(match["mspt"])
            if state is TickState.FROZEN:
                tps = 0.0
            elif state is TickState.SPRINTING or mspt <= 0:
                tps = rate
            else:
                tps = min(rate, 1000.0 / mspt)
            return TpsReading(
                tps=round(tps, 2),
                target=rate,
                mspt=mspt,
                state=state,
                command=VANILLA_COMMAND,
                measured_at=at,
            )
    return None


def command_for(software: ServerSoftware, version: Callable[[], VersionSummary]) -> str:
    """The command answering with the tick rate; ``version`` is read for Vanilla only."""
    if software is ServerSoftware.PAPER:
        return PAPER_COMMAND
    if version().released_at >= FIRST_TICK_COMMAND:
        return VANILLA_COMMAND
    raise RuleViolationError(
        "tps_unsupported",
        "This Minecraft version cannot report its tick rate: /tick came with 1.20.3.",
    )


class TpsReadings:
    """The last measure of each server, thread-safe; in memory only."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._readings: dict[str, TpsReading] = {}

    def put(self, server_id: str, reading: TpsReading) -> None:
        with self._lock:
            self._readings[server_id] = reading

    def last(self, server_id: str) -> TpsReading | None:
        """The last measure, of whatever run."""
        with self._lock:
            return self._readings.get(server_id)

    def since(self, server_id: str, started_at: datetime) -> TpsReading | None:
        """The last measure, if taken during the run started at ``started_at``."""
        with self._lock:
            reading = self._readings.get(server_id)
        return reading if reading is not None and reading.measured_at >= started_at else None


class TpsProbe:
    def __init__(
        self,
        lifecycle: Lifecycle,
        readings: TpsReadings,
        *,
        timeout: float = ANSWER_TIMEOUT,
        poll: float = ANSWER_POLL,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.lifecycle = lifecycle
        self.console: ConsoleHub = lifecycle.processes.console
        self.readings = readings
        self.version_info: Callable[[str], VersionSummary] = lifecycle.processes.version_info
        self.timeout = timeout
        self.poll = poll
        self.clock = clock

    def measure(self, server_id: str) -> TpsReading:
        server = self.lifecycle.servers.get(server_id)
        command = command_for(server.software, lambda: self.version_info(server.minecraft_version))
        parse = parse_paper if command == PAPER_COMMAND else parse_tick_query

        before = self.console.read(server_id)
        after = before.lines[-1].seq if before.lines else 0
        self.lifecycle.send_internal(server_id, command)

        deadline = time.monotonic() + self.timeout
        while True:
            read = self.console.read(server_id, run=before.run, after=after)
            reading = parse([line.text for line in read.lines], self.clock())
            if reading is not None:
                self.readings.put(server_id, reading)
                return reading
            if read.reset or not read.live or time.monotonic() >= deadline:
                raise UnavailableError(
                    "tps_no_answer",
                    "The server did not answer in time: look at its console.",
                )
            time.sleep(self.poll)
