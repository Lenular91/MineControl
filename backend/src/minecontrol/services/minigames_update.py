"""The files of the minigames, updated on a stopped server (ADR 0054, 0103).

An update replaces MineControl's own files: the data pack and the settings of the plugins.
It never opens the worlds, the players' data nor the database's rounds. The replacement is
that of ``file_swap``: the whole new version or the whole older one, whatever happens. It
is noted in the database once it is over; an update that was cut is ended at MineControl's
next start, or before the server's, and noted then.
"""

import logging
import threading
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from minecontrol.core.paths import DataLayout
from minecontrol.db.database import Database
from minecontrol.db.models import (
    EventLevel,
    InstalledPlugin,
    InstallState,
    MinigamesUpdate,
    Server,
    UpdateOutcome,
)
from minecontrol.db.types import utc_now
from minecontrol.services.backup_archive import check_free_space
from minecontrol.services.backups import BackupManager
from minecontrol.services.errors import (
    ConflictError,
    NotFoundError,
    RuleViolationError,
    ServiceError,
)
from minecontrol.services.events import EventService
from minecontrol.services.file_manager import FileManager
from minecontrol.services.file_swap import (
    WORK,
    DamagedFilesError,
    Journal,
    Outcome,
    Swap,
    is_pending,
    recover,
)
from minecontrol.services.lifecycle import ServerStatus
from minecontrol.services.minigames import (
    PREVIOUS,
    FilesCheck,
    check_files,
    current_datapack,
    installed_revision,
    minigames_bundle,
    plugin_files,
    prepare_return,
    prepare_update,
    previous_version,
)
from minecontrol.services.performance_mods import (
    PerformanceMod,
    PerformanceResult,
    addon_rows,
)
from minecontrol.services.servers import ServerService

logger = logging.getLogger(__name__)

NEEDED_BYTES = 200 * 2**20  # the new files beside the older ones
HISTORY = 20
_COLUMNS = (
    "source",
    "project_id",
    "project_name",
    "version_id",
    "version_name",
    "file_name",
    "size_bytes",
    "algorithm",
    "digest",
)
Install = Callable[[Path, Sequence[PerformanceMod]], PerformanceResult]
Prepare = Callable[[Session, Server, Path, Swap], tuple[list[str], list[str], dict[str, str]]]


class UpdateStep(StrEnum):
    BACKUP = "backup"
    PREPARE = "prepare"
    CHECK = "check"
    REPLACE = "replace"


def _row(plugin: InstalledPlugin) -> dict[str, Any]:
    return {name: getattr(plugin, name) for name in _COLUMNS}


class MinigamesUpdates:
    def __init__(
        self,
        database: Database,
        layout: DataLayout,
        backups: BackupManager,
        now: Callable[[], datetime] = utc_now,
    ) -> None:
        self.database = database
        self.layout = layout
        self.backups = backups
        self.now = now
        self._steps: dict[str, UpdateStep] = {}
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ queries

    def step(self, server_id: str) -> UpdateStep | None:
        """What the update of this server is doing now."""
        return self._steps.get(server_id)

    def history(self, session: Session, server_id: str) -> list[MinigamesUpdate]:
        """Newest first."""
        query = select(MinigamesUpdate).where(MinigamesUpdate.server_id == server_id)
        query = query.order_by(MinigamesUpdate.started_at.desc()).limit(HISTORY)
        return list(session.scalars(query))

    def revisions(self, server_id: str) -> tuple[int, int | None]:
        """The installed one, and the one it is possible to go back to."""
        directory = self.layout.server_dir(server_id)
        installed = installed_revision(current_datapack(directory))
        previous = previous_version(directory)
        if previous is None or previous[2] == installed:  # that one only repaired the files
            return installed, None
        return installed, previous[2]

    def check(self, server_id: str) -> FilesCheck | None:
        return check_files(self.layout.server_dir(server_id))

    # ------------------------------------------------------------------ orders

    def update(
        self, server_id: str, files: FileManager, install: Install, *, backup: bool = False
    ) -> None:
        """This version's files. A plugin that the server was never given comes with them."""

        def prepare(
            session: Session, server: Server, directory: Path, swap: Swap
        ) -> tuple[list[str], list[str], dict[str, str]]:
            jars = {p.project_id: p.file_name for p in server.installed_plugins}
            new = [p for p in minigames_bundle().plugins if p.project_id not in jars]
            added = install(swap.new, new) if new else PerformanceResult()
            swap.tell(
                to=minigames_bundle().revision,
                plugins_added=[_row(row) for row in addon_rows(server_id, added)],
            )
            come = {i.project_id: swap.new / "plugins" / i.file_name for i in added.installed}
            names, written = prepare_update(
                directory, swap.new, plugin_files(directory, jars, come)
            )
            return names, [], written

        self._run(server_id, files, prepare, backup=backup)

    def go_back(self, server_id: str, files: FileManager, revision: int) -> None:
        """The version that the last update replaced. The scores, the records, the players
        and the worlds are not those of that day: they stay as they are."""

        def prepare(
            session: Session, server: Server, directory: Path, swap: Swap
        ) -> tuple[list[str], list[str], dict[str, str]]:
            found = previous_version(directory)
            if found is None or found[2] != revision:
                raise ConflictError(
                    "no_previous_version", "There is no such version to go back to."
                )
            previous, note, _ = found
            swap.tell(
                to=revision,
                plugins_added=note.info.get("plugins_removed", []),
                plugins_removed=note.info.get("plugins_added", []),
            )
            names, removed = prepare_return(directory, previous, note, swap.new)
            return names, removed, {}

        self._run(server_id, files, prepare, backup=False)

    def _run(self, server_id: str, files: FileManager, prepare: Prepare, *, backup: bool) -> None:
        server = self._server(files.servers.session, server_id)
        if files.installer.is_installing(server_id):
            raise ConflictError("install_running", "Wait for the installation to finish.")
        directory = self.layout.server_dir(server_id)
        if server.install_state is not InstallState.INSTALLED or not directory.is_dir():
            raise RuleViolationError("server_not_installed", "Install the server first.")
        with self._stepping(server_id, UpdateStep.BACKUP if backup else UpdateStep.PREPARE):
            if backup:
                self._stopped(files, server_id)
                self.backups.backup_now(
                    server, "Avant la mise à jour des mini-jeux", threading.Event()
                )
                self._steps[server_id] = UpdateStep.PREPARE
            # Neither a backup nor a start until it is over
            with self.backups.world_change(server_id):
                self._stopped(files, server_id)
                self._recover(server_id, directory)
                try:
                    self._replace(files.servers.session, server, directory, prepare)
                except DamagedFilesError as exc:
                    raise ConflictError(
                        "update_damaged", "A file was not written correctly: nothing changed."
                    ) from exc
                except OSError as exc:
                    raise ConflictError(
                        "server_files_in_use", "A file of this server is used by another program."
                    ) from exc

    def _replace(self, session: Session, server: Server, directory: Path, prepare: Prepare) -> None:
        check_free_space(directory, NEEDED_BYTES)
        before = installed_revision(current_datapack(directory))
        swap = Swap.begin(directory, PREVIOUS, self.now(), {"from": before, "to": before})
        try:
            names, removed, expected = prepare(session, server, directory, swap)
            self._steps[server.id] = UpdateStep.CHECK
            swap.tell(files=swap.seal(expected))
            self._steps[server.id] = UpdateStep.REPLACE
            swap.replace(names, removed)
        except BaseException as exc:
            code = exc.code if isinstance(exc, ServiceError) else type(exc).__name__
            self._note_failure(server.id, swap, code)
            raise
        swap.keep_previous()
        self._note(session, server, swap.journal, UpdateOutcome.DONE)
        swap.close()

    def _note_failure(self, server_id: str, swap: Swap, code: str) -> None:
        """The files are back already. If even that failed, the journal stays: it is
        ended at the next start."""
        try:
            if is_pending(swap.directory) and swap.journal.entries:
                swap.undo()
            with self.database.session() as session:
                server = session.get(Server, server_id)
                if server is not None:
                    self._note(session, server, swap.journal, UpdateOutcome.UNDONE, code)
            swap.close()
        except Exception:
            logger.exception("The update of server %s could not be undone yet", server_id)

    # ------------------------------------------------------------------ after a cut

    def recover_all(self) -> None:
        """At MineControl's start, before any server's."""
        try:
            found = [path for path in self.layout.servers_dir.iterdir() if (path / WORK).exists()]
        except OSError:
            return
        for directory in found:
            self.recover(directory.name)

    def recover(self, server_id: str) -> None:
        """Before a server starts too: it stays stopped while its files are in between."""
        directory = self.layout.server_dir(server_id)
        if not (directory / WORK).exists():
            return
        try:
            self._recover(server_id, directory)
        except Exception:
            logger.exception("The update of server %s that was cut is still to be ended", server_id)

    def _recover(self, server_id: str, directory: Path) -> None:
        with self._lock:
            done = recover(directory, PREVIOUS)
            if done is None:
                return
            swap, outcome = done
            with self.database.session() as session:
                server = session.get(Server, server_id)
                if server is not None:
                    finished = outcome is Outcome.FINISHED
                    self._note(
                        session,
                        server,
                        swap.journal,
                        UpdateOutcome.RECOVERED_DONE
                        if finished
                        else UpdateOutcome.RECOVERED_UNDONE,
                    )
            swap.close()

    # ------------------------------------------------------------------ helpers

    def _note(
        self,
        session: Session,
        server: Server,
        journal: Journal,
        outcome: UpdateOutcome,
        code: str | None = None,
    ) -> None:
        """Once for each journal: a cut may come between this and the end."""
        if session.get(MinigamesUpdate, journal.id) is not None:
            return
        info = journal.info
        done = outcome in (UpdateOutcome.DONE, UpdateOutcome.RECOVERED_DONE)
        if done:
            gone = [row["project_id"] for row in info.get("plugins_removed", [])]
            session.execute(
                delete(InstalledPlugin).where(
                    InstalledPlugin.server_id == server.id, InstalledPlugin.project_id.in_(gone)
                )
            )
            known = {plugin.project_id for plugin in server.installed_plugins}
            session.add_all(
                InstalledPlugin(server_id=server.id, **row)
                for row in info.get("plugins_added", [])
                if row["project_id"] not in known
            )
        before, after = int(info["from"]), int(info["to"])
        session.add(
            MinigamesUpdate(
                id=journal.id,
                server_id=server.id,
                started_at=datetime.fromisoformat(journal.started_at),
                ended_at=self.now(),
                from_revision=before,
                to_revision=after,
                outcome=outcome,
                files=int(info.get("files", 0)),
                error_code=code,
            )
        )
        kind, level, text = _EVENTS[outcome]
        if outcome is UpdateOutcome.DONE and after < before:
            kind, text = "minigames.reverted", f"Mini-jeux remis à la version {after}"
        EventService(session).record(level, kind, text, server)
        session.commit()

    @contextmanager
    def _stepping(self, server_id: str, first: UpdateStep) -> Iterator[None]:
        with self._lock:
            if server_id in self._steps:
                raise ConflictError("update_running", "This server is already being updated.")
            self._steps[server_id] = first
        try:
            yield
        finally:
            self._steps.pop(server_id, None)

    @staticmethod
    def _stopped(files: FileManager, server_id: str) -> None:
        if files.lifecycle.status(server_id).status is not ServerStatus.STOPPED:
            raise ConflictError("server_running", "Stop the server first.")

    @staticmethod
    def _server(session: Session, server_id: str) -> Server:
        server = ServerService(session, system_memory_mb=0).get(server_id)
        if not server.minigames:
            raise NotFoundError("not_minigames", "This server was not made for minigames.")
        return server


_EVENTS = {
    UpdateOutcome.DONE: ("minigames.updated", EventLevel.INFO, "Mini-jeux mis à jour"),
    UpdateOutcome.UNDONE: (
        "minigames.update_undone",
        EventLevel.WARNING,
        "Mise à jour des mini-jeux annulée, rien n'a changé",
    ),
    UpdateOutcome.RECOVERED_DONE: (
        "minigames.updated",
        EventLevel.INFO,
        "Mise à jour des mini-jeux terminée après une coupure",
    ),
    UpdateOutcome.RECOVERED_UNDONE: (
        "minigames.update_undone",
        EventLevel.WARNING,
        "Mise à jour des mini-jeux coupée : l'ancienne version a été remise",
    ),
}
