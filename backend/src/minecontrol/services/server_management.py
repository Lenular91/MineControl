"""Changing, accepting the EULA of and deleting a server, files included.

``ServerService`` holds the rules (unique name and port, memory, stopped
server, confirmation); this module keeps the server folder in step:

- a change rewrites the keys MineControl manages in ``server.properties``;
- accepting the EULA writes ``eula.txt``;
- deleting moves the folder aside first (a rename, which fails cleanly if a
  file is in use), then deletes the database row, then the folder. If the row
  cannot be deleted, the folder is put back: a server is never half deleted.

Nothing happens while the server is being installed.
"""

import logging
import shutil
import uuid
from contextlib import AbstractContextManager, nullcontext
from pathlib import Path

from minecontrol.core.paths import DataLayout
from minecontrol.db.models import InstallState, Server
from minecontrol.services.backups import BackupManager
from minecontrol.services.console import ConsoleHub
from minecontrol.services.downloads import rename_with_retry
from minecontrol.services.errors import ConflictError
from minecontrol.services.metrics import MetricsSampler
from minecontrol.services.modpack_installs import kept_pack
from minecontrol.services.server_installs import ServerInstaller
from minecontrol.services.server_properties import (
    managed_properties,
    update_properties,
    write_eula,
)
from minecontrol.services.servers import ServerChanges, ServerService

logger = logging.getLogger(__name__)

TRASH_PREFIX = ".trash-"


class ServerManagement:
    def __init__(
        self,
        servers: ServerService,
        layout: DataLayout,
        installer: ServerInstaller,
        console: ConsoleHub | None = None,
        metrics: MetricsSampler | None = None,
        backups: BackupManager | None = None,
    ) -> None:
        self.servers = servers
        self.layout = layout
        self.installer = installer
        self.console = console
        self.metrics = metrics
        self.backups = backups

    def update(self, server_id: str, changes: ServerChanges) -> Server:
        self._ensure_not_installing(server_id)
        with self._no_backup(server_id):
            server = self.servers.update(server_id, changes)
            if self._installed(server):
                update_properties(self.layout.server_dir(server.id), managed_properties(server))
        return server

    def accept_eula(self, server_id: str) -> Server:
        """Only called after the user explicitly accepted the Minecraft EULA."""
        server = self.servers.accept_eula(server_id)
        if self._installed(server):
            write_eula(self.layout.server_dir(server.id))
        return server

    def delete(self, server_id: str, *, confirm_name: str) -> None:
        """Destructive: the caller must repeat the server name to confirm.

        Its backups are deleted with it.
        """
        self._ensure_not_installing(server_id)
        with self._no_backup(server_id):
            self._delete(server_id, confirm_name)

    def _delete(self, server_id: str, confirm_name: str) -> None:
        self.servers.check_deletable(server_id, confirm_name=confirm_name)
        directory = self.layout.server_dir(server_id)
        trash = self.layout.servers_dir / f"{TRASH_PREFIX}{uuid.uuid4().hex}"
        moved = False
        if directory.exists():
            try:
                rename_with_retry(directory, trash)
            except PermissionError as exc:
                raise ConflictError(
                    "server_files_in_use",
                    "Some server files are in use by another program: close it and retry.",
                ) from exc
            moved = True
        try:
            self.servers.delete(server_id, confirm_name=confirm_name)
        except Exception:
            if moved:
                rename_with_retry(trash, directory)  # put the files back
            raise
        self.installer.forget(server_id)
        if self.console is not None:
            self.console.forget(server_id)  # its output, and its readers are told
        if self.metrics is not None:
            self.metrics.forget(server_id)
        if self.backups is not None:
            self.backups.forget(server_id)
        kept_pack(self.layout, server_id).unlink(missing_ok=True)  # its modpack, if any
        if moved:
            shutil.rmtree(trash, ignore_errors=True)

    @staticmethod
    def cleanup(servers_dir: Path) -> None:
        """At startup: remove folders of deletions cut short."""
        if not servers_dir.is_dir():
            return
        for child in servers_dir.iterdir():
            if child.name.startswith(TRASH_PREFIX):
                shutil.rmtree(child, ignore_errors=True)

    def _no_backup(self, server_id: str) -> AbstractContextManager[None]:
        return nullcontext() if self.backups is None else self.backups.exclusive(server_id)

    def _ensure_not_installing(self, server_id: str) -> None:
        if self.installer.is_installing(server_id):
            raise ConflictError("install_running", "Wait for the installation to finish.")

    def _installed(self, server: Server) -> bool:
        return server.install_state is InstallState.INSTALLED and (
            self.layout.server_dir(server.id).is_dir()
        )
