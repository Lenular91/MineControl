"""The backend in a background thread, for the tray launcher (ADR 0029).

``minecontrol`` (``__main__``) stays the console entry point; here uvicorn runs
in a thread so that the main thread can own the tray icon, and stopping it
runs the application's normal shutdown (servers stopped gracefully).
"""

import logging
import os
import socket
import threading
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

import httpx2
import uvicorn

from minecontrol.__main__ import HOST
from minecontrol.core.config import Settings
from minecontrol.core.paths import DataLayout
from minecontrol.main import create_app

LOG_FILE = "minecontrol.log"
LOG_MAX_BYTES = 5 * 1024 * 1024
LOG_BACKUPS = 3
HEALTH_POLL_SECONDS = 0.2

_LOG_HANDLER_NAME = "minecontrol-desktop"


class LaunchError(Exception):
    """MineControl could not start; ``message`` is shown to the user as is."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def port_is_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try:
            probe.bind((HOST, port))
        except OSError:
            return False
    return True


def configure_logging(logs_dir: Path | None) -> Path | None:
    """Send every log record to a rotating file in the data folder.

    Without a console (pythonw) there is nowhere else to read them. ``None``
    removes the handler again.
    """
    root = logging.getLogger()
    for handler in list(root.handlers):
        if handler.get_name() == _LOG_HANDLER_NAME:
            root.removeHandler(handler)
            handler.close()
    if logs_dir is None:
        return None
    logs_dir.mkdir(parents=True, exist_ok=True)
    path = logs_dir / LOG_FILE
    handler = RotatingFileHandler(
        path, maxBytes=LOG_MAX_BYTES, backupCount=LOG_BACKUPS, encoding="utf-8"
    )
    handler.set_name(_LOG_HANDLER_NAME)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root.addHandler(handler)
    if root.level == logging.NOTSET or root.level > logging.INFO:
        root.setLevel(logging.INFO)
    return path


class _ThreadServer(uvicorn.Server):
    def install_signal_handlers(self) -> None:
        """Signal handlers can only be installed by the main thread: the tray owns it."""


class BackgroundServer:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.url = f"http://{HOST}:{settings.port}/"
        self._server: _ThreadServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self, timeout: float = 60.0) -> None:
        port = self.settings.port
        if not port_is_free(port):
            raise LaunchError(
                f"Le port {port} est déjà utilisé par un autre programme "
                "(peut-être MineControl lancé depuis start.cmd). "
                "Fermez-le, puis relancez MineControl."
            )
        # Like __main__.main: the effective port reaches any later Settings().
        os.environ["MINECONTROL_PORT"] = str(port)
        config = uvicorn.Config(
            create_app(self.settings),
            host=HOST,
            port=port,
            workers=1,
            log_config=None,  # records go to the root logger (configure_logging)
        )
        self._server = _ThreadServer(config)
        self._thread = threading.Thread(
            target=self._server.run, name="minecontrol-backend", daemon=True
        )
        self._thread.start()
        self._wait_until_healthy(timeout)

    def _wait_until_healthy(self, timeout: float) -> None:
        deadline = time.monotonic() + timeout
        health = f"{self.url}api/v1/health"
        while time.monotonic() < deadline:
            if not self.running:
                raise LaunchError(
                    "MineControl n'a pas pu démarrer. Le détail est dans le journal "
                    f"{DataLayout(self.settings.data_dir).logs_dir / LOG_FILE}."
                )
            try:
                if httpx2.get(health, timeout=2.0).status_code == 200:
                    return
            except httpx2.HTTPError:
                pass
            time.sleep(HEALTH_POLL_SECONDS)
        self.stop()
        raise LaunchError(
            f"MineControl n'a pas répondu dans les {int(timeout)} secondes. "
            "Relancez-le ; si le problème continue, consultez le journal."
        )

    def stop(self, timeout: float = 600.0) -> None:
        """Ask uvicorn to exit and wait: the app's shutdown stops the servers gracefully."""
        if self._server is not None:
            self._server.should_exit = True
        if self._thread is not None:
            self._thread.join(timeout)
