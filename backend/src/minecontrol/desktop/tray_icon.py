"""The icon near the Windows clock: open the interface, start with Windows, quit."""

import threading
import webbrowser
from collections.abc import Callable
from importlib import resources
from pathlib import Path
from typing import Any, Protocol

import pystray
from PIL import Image

from minecontrol.desktop.startup import StartupEntry, startup_command

TITLE = "MineControl"
STOPPING_TITLE = "MineControl — arrêt en cours…"
OPEN_LABEL = "Ouvrir MineControl"
STARTUP_LABEL = "Démarrer avec Windows"
QUIT_LABEL = "Quitter"


class _Server(Protocol):
    url: str

    def stop(self, timeout: float = ...) -> None: ...


def load_image() -> Image.Image:
    with resources.files("minecontrol.desktop").joinpath("MineControl.png").open("rb") as file:
        image = Image.open(file)
        image.load()
    return image


class TrayIcon:
    def __init__(
        self,
        server: _Server,
        startup: StartupEntry,
        pythonw: Path,
        open_url: Callable[[str], object] = webbrowser.open,
    ) -> None:
        self.server = server
        self.startup = startup
        self.pythonw = pythonw
        self.open_url = open_url
        self._icon: Any = None

    def menu_items(self) -> list[tuple[str, Callable[[], None]]]:
        return [
            (OPEN_LABEL, self.open),
            (STARTUP_LABEL, self.toggle_startup),
            (QUIT_LABEL, self.quit),
        ]

    def open(self) -> None:
        self.open_url(self.server.url)

    def toggle_startup(self) -> None:
        if self.startup.is_enabled():
            self.startup.disable()
        else:
            self.startup.enable(startup_command(self.pythonw))

    def quit(self) -> None:
        """Stop the backend (servers stopped gracefully, may take a while), then the icon."""
        if self._icon is not None:
            self._icon.title = STOPPING_TITLE
        self.server.stop()
        if self._icon is not None:
            self._icon.stop()

    def _quit_in_background(self) -> None:
        # Menu callbacks run on the icon's message loop: do not block it.
        threading.Thread(target=self.quit, name="minecontrol-quit").start()

    def run(self) -> None:
        """Show the icon; returns once « Quitter » has stopped everything."""
        menu = pystray.Menu(
            pystray.MenuItem(OPEN_LABEL, lambda: self.open(), default=True),
            pystray.MenuItem(
                STARTUP_LABEL,
                lambda: self.toggle_startup(),
                checked=lambda item: self.startup.is_enabled(),
            ),
            pystray.MenuItem(QUIT_LABEL, lambda: self._quit_in_background()),
        )
        self._icon = pystray.Icon("MineControl", load_image(), TITLE, menu)
        self._icon.run()
