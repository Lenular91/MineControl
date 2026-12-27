"""Console output of the servers, for live readers (ADR 0010).

A server's output is read by a thread (``ProcessManager``) and appended here.
Each line gets a sequence number, unique for the life of MineControl, so a
reader can ask for "everything after line N" and know if it missed some.

Readers never slow a server down:

- lines are kept in a bounded buffer per server (the last ``MAX_LINES``);
- a reader is only *woken up* (an ``asyncio.Event`` set from the thread, at
  most once until it reads); it then reads what it has not seen yet;
- a reader too slow to keep up finds its next line gone from the buffer: it
  gets a reset with the whole buffer instead.

Lines are cleaned before they are stored: ANSI colour codes and control
characters are removed, and very long lines are cut.

A server that has not run since MineControl started has nothing in memory:
readers get the end of its ``logs/latest.log`` instead (the last run).
"""

import asyncio
import contextlib
import os
import re
import threading
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Protocol

from minecontrol.core.paths import DataLayout
from minecontrol.services import titles

MAX_LINES = 2000
MAX_LINE_CHARS = 4096
TRUNCATED = " […]"

_ANSI = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|[@-Z\\-_])")
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def clean(text: str) -> str:
    """Printable text: no ANSI codes, no control characters, bounded length."""
    text = _CONTROL.sub("", _ANSI.sub("", text)).replace("\t", "    ")
    if len(text) > MAX_LINE_CHARS:
        text = text[: MAX_LINE_CHARS - len(TRUNCATED)] + TRUNCATED
    return text


@dataclass(frozen=True, slots=True)
class ConsoleLine:
    seq: int
    text: str


@dataclass(frozen=True, slots=True)
class ConsoleRead:
    """What a reader gets: new lines, or the whole buffer when it lost track."""

    run: int  # changes at each start of the server
    lines: tuple[ConsoleLine, ...]
    reset: bool  # True: replace everything shown so far with ``lines``
    live: bool  # the server's process is running


class Subscription:
    """A reader of one server's console, living in an asyncio event loop."""

    def __init__(self, hub: "ConsoleHub", server_id: str, loop: asyncio.AbstractEventLoop) -> None:
        self.hub = hub
        self.server_id = server_id
        self._loop = loop
        self._event = asyncio.Event()
        self._pending = False  # guarded by the hub's lock

    async def wait(self) -> None:
        """Until something changed since the last wait (or forever if nothing does)."""
        await self._event.wait()
        self._event.clear()

    def close(self) -> None:
        self.hub.unsubscribe(self)

    def _notify(self) -> None:
        """Called by the hub, under its lock, from any thread."""
        if self._pending:
            return  # already woken up and not read yet: one wake-up is enough
        self._pending = True
        with contextlib.suppress(RuntimeError):  # the loop is closed: nobody listens
            self._loop.call_soon_threadsafe(self._wake)

    def _wake(self) -> None:
        with self.hub._lock:
            self._pending = False
        self._event.set()


class ConsoleListener(Protocol):
    """Told about every run and line, from the thread reading the server."""

    def begin(self, server_id: str) -> None: ...
    def line(self, server_id: str, text: str) -> None: ...
    def end(self, server_id: str) -> None: ...


class _Console:
    def __init__(self, max_lines: int) -> None:
        self.run = 0
        self.lines: deque[ConsoleLine] = deque(maxlen=max_lines)
        self.live = False


class ConsoleHub:
    def __init__(
        self, max_lines: int = MAX_LINES, listeners: Sequence[ConsoleListener] = ()
    ) -> None:
        self.max_lines = max_lines
        self.listeners = tuple(listeners)
        self._lock = threading.Lock()
        self._consoles: dict[str, _Console] = {}
        self._subscribers: dict[str, set[Subscription]] = {}
        self._next_seq = 1

    # ------------------------------------------------------------------ writers (any thread)

    def begin(self, server_id: str) -> None:
        """A new run of the server: its previous output is dropped."""
        with self._lock:
            console = self._console(server_id)
            console.run += 1
            console.lines.clear()
            console.live = True
            self._notify(server_id)
        for listener in self.listeners:
            listener.begin(server_id)

    def append(self, server_id: str, raw: str) -> ConsoleLine:
        with self._lock:
            line = ConsoleLine(self._next_seq, clean(raw))
            self._next_seq += 1
            self._console(server_id).lines.append(line)
            self._notify(server_id)
        bare = titles.without(line.text)  # names as every reader expects them
        for listener in self.listeners:
            listener.line(server_id, bare)
        return line

    def end(self, server_id: str) -> None:
        """The process exited; its output stays readable until the next run."""
        with self._lock:
            console = self._consoles.get(server_id)
            if console is not None:
                console.live = False
                self._notify(server_id)
        for listener in self.listeners:
            listener.end(server_id)

    def forget(self, server_id: str) -> None:
        """The server was deleted."""
        with self._lock:
            self._consoles.pop(server_id, None)
            self._notify(server_id)

    # ------------------------------------------------------------------ readers

    def lines(self, server_id: str) -> list[str]:
        with self._lock:
            console = self._consoles.get(server_id)
            return [line.text for line in console.lines] if console else []

    def read(self, server_id: str, *, run: int | None = None, after: int = 0) -> ConsoleRead:
        """Lines after ``after`` in run ``run``; a reset if the reader lost track."""
        with self._lock:
            console = self._consoles.get(server_id)
            if console is None:
                return ConsoleRead(run=0, lines=(), reset=run is not None and run != 0, live=False)
            lines = tuple(console.lines)
            # A new run, or lines dropped before the reader saw them: start over.
            if run != console.run or (lines and after + 1 < lines[0].seq):
                return ConsoleRead(console.run, lines, reset=True, live=console.live)
            return ConsoleRead(
                console.run,
                tuple(line for line in lines if line.seq > after),
                reset=False,
                live=console.live,
            )

    def subscribe(self, server_id: str) -> Subscription:
        """Must be called from the event loop the subscription will wait in."""
        subscription = Subscription(self, server_id, asyncio.get_running_loop())
        with self._lock:
            self._subscribers.setdefault(server_id, set()).add(subscription)
        return subscription

    def unsubscribe(self, subscription: Subscription) -> None:
        with self._lock:
            subscribers = self._subscribers.get(subscription.server_id)
            if subscribers is not None:
                subscribers.discard(subscription)
                if not subscribers:
                    del self._subscribers[subscription.server_id]

    # ------------------------------------------------------------------ helpers

    def _console(self, server_id: str) -> _Console:
        console = self._consoles.get(server_id)
        if console is None:
            console = self._consoles[server_id] = _Console(self.max_lines)
        return console

    def _notify(self, server_id: str) -> None:
        for subscription in self._subscribers.get(server_id, ()):
            subscription._notify()


# --------------------------------------------------------------------------- what readers are sent

LOG_FILE = ("logs", "latest.log")
MAX_LOG_BYTES = 1024 * 1024  # enough for MAX_LINES lines of a normal log


class ConsoleSource(StrEnum):
    MEMORY = "memory"  # output of the current (or last) run since MineControl started
    LOG_FILE = "log_file"  # logs/latest.log written by Minecraft: a run before that
    NONE = "none"  # nothing to show yet


@dataclass(frozen=True, slots=True)
class ConsoleUpdate:
    """One message for a reader: a full snapshot, or the lines it has not seen."""

    snapshot: bool
    run: int
    live: bool
    source: ConsoleSource
    after: int  # where to resume from: the last line number sent
    lines: tuple[ConsoleLine, ...]


def log_tail(path: Path, max_lines: int = MAX_LINES, max_bytes: int = MAX_LOG_BYTES) -> list[str]:
    """The last lines of a log file (read from its end), cleaned; empty if unreadable."""
    try:
        with path.open("rb") as file:
            size = file.seek(0, os.SEEK_END)
            file.seek(max(0, size - max_bytes))
            data = file.read(max_bytes)
    except OSError:
        return []
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")  # older versions on Windows
    lines = text.splitlines()
    if size > max_bytes and lines:
        lines = lines[1:]  # cut in the middle
    return [clean(line) for line in lines[-max_lines:]]


class ConsoleReader:
    """Builds what a reader is sent: live output first, else the last log file."""

    def __init__(self, hub: ConsoleHub, layout: DataLayout) -> None:
        self.hub = hub
        self.layout = layout

    def update(self, server_id: str, *, run: int | None = None, after: int = 0) -> ConsoleUpdate:
        """``run``/``after`` come from the reader's last update (None: first one)."""
        read = self.hub.read(server_id, run=run, after=after)
        if read.run == 0:  # no output since MineControl started
            if run == 0:  # already sent the log file
                return ConsoleUpdate(False, 0, False, ConsoleSource.NONE, 0, ())
            path = self.layout.server_dir(server_id).joinpath(*LOG_FILE)
            lines = tuple(ConsoleLine(0, text) for text in log_tail(path))
            source = ConsoleSource.LOG_FILE if lines else ConsoleSource.NONE
            return ConsoleUpdate(True, 0, False, source, 0, lines)
        last = read.lines[-1].seq if read.lines else (0 if read.reset else after)
        source = ConsoleSource.MEMORY
        return ConsoleUpdate(read.reset, read.run, read.live, source, last, read.lines)
