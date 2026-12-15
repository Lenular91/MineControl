"""Pausing a running server's saves while its folder is copied (ADR 0018).

Before the copy: ``save-off`` (the server stops writing its worlds), then
``save-all flush`` (it writes everything now, and waits for the disk), and
MineControl waits for the server to say it saved. After the copy, whatever
happened: ``save-on``.

These commands exist in every version: ``flush`` was added in 1.7 and is
ignored before. The confirmation is ``Saved the game`` (1.13+), ``Saved the
world`` (1.7 to 1.12) or ``Save complete.`` (older); only a line written by
the server counts, not a player writing it in the chat.
"""

import contextlib
import re
import threading
import time

from minecontrol.services.backup_archive import BackupCancelledError
from minecontrol.services.errors import ConflictError
from minecontrol.services.processes import ProcessManager, ProcessState

SAVE_TIMEOUT = 120.0  # a big world can take a while to flush
POLL = 0.1
# Minecraft 26.x prefixes the answer with « System chat: » (seen on 26.3).
_SAVED = re.compile(
    r"^(?:\[[^\]]*\] ?){1,2}: (?:System chat: )?(?:Saved the (?:game|world)|Save complete\.?)$"
)


class ConsoleSaver:
    """Drives the saves of one server MineControl started, through its console."""

    def __init__(self, processes: ProcessManager, *, timeout: float | None = None) -> None:
        self.processes = processes
        self.timeout = SAVE_TIMEOUT if timeout is None else timeout

    def pid(self, server_id: str) -> int | None:
        """The process of a server that is up and ready; None otherwise."""
        info = self.processes.info(server_id)
        return info.pid if info is not None and info.state is ProcessState.RUNNING else None

    def pause(self, server_id: str, cancel: threading.Event) -> None:
        """``save-off`` then ``save-all flush``, until the server says it saved."""
        console = self.processes.console
        mark = self._last_seq(server_id)
        self.processes.send_command(server_id, "save-off")
        self.processes.send_command(server_id, "save-all flush")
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
