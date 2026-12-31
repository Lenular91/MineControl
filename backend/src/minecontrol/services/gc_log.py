"""How often Java stops the game to clean its memory, read in the log it writes (ADR 0104).

Java 9 and later can write one line for each collection in a file of its own. It costs
nothing to speak of: a server collects every few seconds at most. The file is at most 2 MB,
twice, in the ``logs`` folder, which backups leave out.

A collection that stops the game is a « pause ». What Java does beside the game is not.
"""

import contextlib
import re
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

NAME = "minecontrol-gc.log"
FILE = f"logs/{NAME}"  # relative to the server's folder: a drive's colon would cut the option
_OPTION = f"-Xlog:gc:file={FILE}:time:filecount=1,filesize=2M"
FIRST_JAVA = 9
_FIRST_ASYNC_JAVA = 17
KEPT = timedelta(hours=1)
_MAX_READ = 4 * 2**20
_UNITS = {"K": 2**10, "M": 2**20, "G": 2**30}
_LINE = re.compile(
    r"^\[(?P<at>\d{4}-\d\d-\d\dT[\d:.]+[+-]\d{4})\].*?\bPause (?P<kind>.+?) "
    r"(?P<before>\d+)(?P<u1>[KMG])->(?P<after>\d+)(?P<u2>[KMG])\((?P<total>\d+)(?P<u3>[KMG])\) "
    r"(?P<ms>\d+(?:[.,]\d+)?)ms\s*$"
)


@dataclass(frozen=True, slots=True)
class Pause:
    at: datetime
    full: bool  # the whole memory at once: the longest kind
    after: int  # bytes still used by the game
    committed: int
    ms: float


@dataclass(frozen=True, slots=True)
class GcSummary:
    """Since the start of the server, then over the last ``minutes``."""

    pauses: int
    total_ms: float
    longest_ms: float | None
    full: int
    minutes: int
    recent_pauses: int
    recent_total_ms: float
    recent_average_ms: float | None
    recent_longest_ms: float | None
    last: Pause | None


def prepare(directory: Path, java_major: int) -> tuple[str, ...]:
    """The options to start with. None when the file cannot be written: Java would refuse
    to start, and a server that runs is worth more than its statistics."""
    if java_major < FIRST_JAVA:
        return ()
    folder = directory / "logs"
    try:
        folder.mkdir(exist_ok=True)
        if folder.is_symlink() or folder.is_junction():
            return ()
        for path in (folder / NAME, folder / f"{NAME}.0"):
            path.unlink(missing_ok=True)  # that of the last run
        with (folder / NAME).open("xb"):
            pass
        (folder / NAME).unlink()
    except OSError:
        return ()
    return (_OPTION, *(("-Xlog:async",) if java_major >= _FIRST_ASYNC_JAVA else ()))


def read_pause(line: str) -> Pause | None:
    found = _LINE.match(line)
    if found is None:
        return None
    try:
        at = datetime.fromisoformat(found["at"])
    except ValueError:
        return None
    return Pause(
        at=at,
        full=found["kind"].startswith("Full"),
        after=int(found["after"]) * _UNITS[found["u2"]],
        committed=int(found["total"]) * _UNITS[found["u3"]],
        ms=float(found["ms"].replace(",", ".")),
    )


class GcLog:
    """Reads what was added since the last time. Not thread-safe: one reader."""

    def __init__(self, directory: Path) -> None:
        self.path = directory / FILE
        self._offset = 0
        self._rest = b""
        self._recent: deque[Pause] = deque()
        self._last: Pause | None = None
        self._pauses = 0
        self._full = 0
        self._total_ms = 0.0
        self._longest_ms: float | None = None

    def read(self) -> list[Pause] | None:
        """The pauses since the last time; None: this server writes no such file."""
        data = b""
        try:
            if self.path.stat().st_size < self._offset:
                # Java began another file: the end of the older one comes first
                with contextlib.suppress(OSError):
                    data = self._from(self.path.with_name(f"{NAME}.0"), self._offset)
                self._offset = 0
            fresh = self._from(self.path, self._offset)
        except OSError:
            return None
        self._offset += len(fresh)
        data += fresh
        return self._take(data)

    @staticmethod
    def _from(path: Path, offset: int) -> bytes:
        with path.open("rb") as file:
            file.seek(offset)
            return file.read(_MAX_READ)

    def _take(self, data: bytes) -> list[Pause]:
        *lines, self._rest = (self._rest + data).split(b"\n")
        found = [
            pause
            for line in lines
            if (pause := read_pause(line.decode("utf-8", errors="replace").rstrip("\r")))
        ]
        for pause in found:
            self._pauses += 1
            self._full += pause.full
            self._total_ms += pause.ms
            self._longest_ms = max(self._longest_ms or 0.0, pause.ms)
            self._recent.append(pause)
            self._last = pause
        while self._recent and self._recent[-1].at - self._recent[0].at > KEPT:
            self._recent.popleft()
        return found

    def summary(self, now: datetime, minutes: int = 10) -> GcSummary:
        recent = [
            pause.ms for pause in self._recent if now - pause.at <= timedelta(minutes=minutes)
        ]
        return GcSummary(
            pauses=self._pauses,
            total_ms=round(self._total_ms, 1),
            longest_ms=self._longest_ms,
            full=self._full,
            minutes=minutes,
            recent_pauses=len(recent),
            recent_total_ms=round(sum(recent), 1),
            recent_average_ms=round(sum(recent) / len(recent), 1) if recent else None,
            recent_longest_ms=max(recent, default=None),
            last=self._last,
        )
