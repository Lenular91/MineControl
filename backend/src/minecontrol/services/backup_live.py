"""Pausing a running server's saves while its folder is copied (ADR 0018).

Before the copy: ``save-off`` (the server stops writing its worlds), then
``save-all flush`` (it writes everything now, and waits for the disk), and
MineControl waits for the server to say it saved. After the copy, whatever
happened: ``save-on``.

These commands exist in every version: ``flush`` was added in 1.7 and is
ignored before. The confirmation is ``Saved the game`` (1.13+), ``Saved the
world`` (1.7 to 1.12) or ``Save complete.`` (older); only a line written by
the server counts, not a player writing it in the chat.

Paper 1.8.8 never ends ``save-all flush``: it repeats a line in its log until
its watchdog kills it (seen on build 445). Old Paper servers get ``save-all``;
their chunks are still written in the background after the confirmation, so
MineControl then waits for the region files to stop changing.
"""

import contextlib
import hashlib
import re
import threading
import time
from pathlib import Path

from minecontrol.services.backup_archive import BackupCancelledError
from minecontrol.services.errors import ConflictError
from minecontrol.services.processes import ProcessManager, ProcessState

SAVE_TIMEOUT = 120.0  # a big world can take a while to flush
POLL = 0.1
# Minecraft 26.x prefixes the answer with « System chat: » (seen on 26.3).
_SAVED = re.compile(
    r"^(?:\[[^\]]*\] ?){1,2}: (?:System chat: )?(?:Saved the (?:game|world)|Save complete\.?)$"
)


_VERSION = re.compile(r"1\.(\d+)(?!\d)")


def _flushes(software: str, version: str) -> bool:
    match = _VERSION.match(version)
    return software != "paper" or match is None or int(match[1]) >= 13


def save_all(software: str, version: str) -> str:
    """The command that writes the worlds now, safe for this server."""
    return "save-all flush" if _flushes(software, version) else "save-all"


def _regions(folder: Path) -> object:
    """Changes with every chunk written: the tables at the head of each region.

    The files' dates are not used: Windows updates them late while they are open."""
    heads: dict[str, bytes] = {}
    for path in folder.rglob("*.mca"):
        with contextlib.suppress(FileNotFoundError), path.open("rb") as stream:
            heads[str(path)] = hashlib.sha256(stream.read(8192)).digest()
    return heads


def wait_written(
    folder: Path,
    cancel: threading.Event,
    *,
    quiet: float = 2.0,
    poll: float = 0.5,
    timeout: float = SAVE_TIMEOUT,
) -> None:
    """Returns once no region of ``folder`` changed for ``quiet`` seconds."""
    deadline = time.monotonic() + timeout
    last, since = _regions(folder), time.monotonic()
    while time.monotonic() - since < quiet:
        if cancel.wait(poll):
            raise BackupCancelledError
        if time.monotonic() >= deadline:
            raise ConflictError("save_not_confirmed", "The worlds are still being written.")
        current = _regions(folder)
        if current != last:
            last, since = current, time.monotonic()


class ConsoleSaver:
    """Drives the saves of one server MineControl started, through its console."""

    def __init__(self, processes: ProcessManager, *, timeout: float | None = None) -> None:
        self.processes = processes
        self.timeout = SAVE_TIMEOUT if timeout is None else timeout

    def pid(self, server_id: str) -> int | None:
        """The process of a server that is up and ready; None otherwise."""
        info = self.processes.info(server_id)
        return info.pid if info is not None and info.state is ProcessState.RUNNING else None

    def pause(
        self, server_id: str, cancel: threading.Event, command: str = "save-all flush"
    ) -> None:
        """``save-off`` then ``command``, until the server says it saved."""
        console = self.processes.console
        mark = self._last_seq(server_id)
        self.processes.send_command(server_id, "save-off")
        self.processes.send_command(server_id, command)
        deadline = time.monotonic() + self.timeout
        while True:
            read = console.read(server_id, run=None)
            if any(line.seq > mark and _SAVED.match(line.text) for line in read.lines):
                return
            if cancel.is_set():
                raise BackupCancelledError
            if self.pid(server_id) is None:
                raise ConflictError("server_stopped", "The server stopped during the backup.")
            if time.monotonic() >= deadline:
                raise ConflictError(
                    "save_not_confirmed",
                    "The server did not confirm that it saved its worlds: see its console.",
                )
            time.sleep(POLL)

    def resume(self, server_id: str) -> None:
        """``save-on``, if the server still runs: never left without saves."""
        if self.pid(server_id) is None:
            return
        with contextlib.suppress(ConflictError):  # stopping meanwhile: it saves on its way out
            self.processes.send_command(server_id, "save-on")

    def _last_seq(self, server_id: str) -> int:
        lines = self.processes.console.read(server_id, run=None).lines
        return lines[-1].seq if lines else 0
