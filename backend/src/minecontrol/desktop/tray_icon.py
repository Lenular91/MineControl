"""The icon near the Windows clock: open the interface, start with Windows, quit."""

import threading
import webbrowser
from collections.abc import Callable
from importlib import resources
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

import pystray
from PIL import Image

from minecontrol.desktop.startup import StartupEntry, startup_command

if TYPE_CHECKING:
    from minecontrol.desktop.app_window import AppWindow

TITLE = "MineControl"
STOPPING_TITLE = "MineControl — arrêt en cours…"
OPEN_LABEL = "Ouvrir MineControl"
BROWSER_LABEL = "Ouvrir dans le navigateur"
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
        startup: StartupEntry | None,
        pythonw: Path,
        open_url: Callable[[str], object] = webbrowser.open,
        window: "AppWindow | None" = None,
    ) -> None:
        self.server = server
        self.startup = startup
        self.pythonw = pythonw
        self.open_url = open_url
        # None: no application window (phase 22 behaviour, or WebView2 missing)
        self.window = window
        self.stopped = threading.Event()
        self._icon: Any = None

    def menu_items(self) -> list[tuple[str, Callable[[], None]]]:
        return [
            (OPEN_LABEL, self.open),
            (BROWSER_LABEL, self.open_in_browser),
            *([(STARTUP_LABEL, self.toggle_startup)] if self.startup is not None else []),
            (QUIT_LABEL, self.quit),
        ]

    def open(self) -> None:
        if self.window is not None:
            self.window.show()
        else:
            self.open_in_browser()

    def open_in_browser(self) -> None:
        self.open_url(self.server.url)

    def toggle_startup(self) -> None:
        if self.startup is None:
            return
        if self.startup.is_enabled():
            self.startup.disable()
        else:
            self.startup.enable(startup_command(self.pythonw))

    def quit(self) -> None:
        """Stop the backend (servers stopped gracefully, may take a while), the icon, the window."""
        if self._icon is not None:
            self._icon.title = STOPPING_TITLE
        self.server.stop()
        self.close()
        if self.window is not None:
            self.window.destroy()

    def close(self) -> None:
        """Remove the icon (idempotent)."""
        if self._icon is not None and not self.stopped.is_set():
            self._icon.stop()
        self.stopped.set()

    def _quit_in_background(self) -> None:
        # Menu callbacks run on the icon's message loop: do not block it.
        threading.Thread(target=self.quit, name="minecontrol-quit").start()

    def _startup_enabled(self) -> bool:
        return self.startup is not None and self.startup.is_enabled()

    def _build(self) -> Any:
        items = []
        for label, action in self.menu_items():
            if label == STARTUP_LABEL:
                items.append(
                    pystray.MenuItem(label, action, checked=lambda item: self._startup_enabled())
                )
            elif label == QUIT_LABEL:
                items.append(pystray.MenuItem(label, self._quit_in_background))
            else:
                items.append(pystray.MenuItem(label, action, default=label == OPEN_LABEL))
        title = TITLE if self.startup is not None else "MineControl — Aperçu"
        self._icon = pystray.Icon("MineControl", load_image(), title, pystray.Menu(*items))
        return self._icon

    def run(self) -> None:
        """Show the icon; returns once « Quitter » has stopped everything."""
        self._build().run()

    def run_detached(self) -> None:
        """Show the icon from its own thread: the window needs the main thread."""
        self._build().run_detached()
