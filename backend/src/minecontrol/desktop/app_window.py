"""MineControl in its own window, like a desktop application (ADR 0030).

pywebview shows the interface with WebView2, the Edge engine built into
Windows. Closing the window only hides it: MineControl keeps running behind
the tray icon, and « Quitter » is the only way to stop it.
"""

import ctypes
import logging
import threading
from pathlib import Path
from typing import Any

from minecontrol.desktop.window_state import (
    MIN_HEIGHT,
    MIN_WIDTH,
    WindowState,
    load_window_state,
    save_window_state,
)

logger = logging.getLogger(__name__)

TITLE = "MineControl"
BACKGROUND = "#180c25"  # the night of Hanami, the default theme: no white flash on show
APP_USER_MODEL_ID = "MineControl.App"  # taskbar: MineControl's icon, not Python's


class WindowUnavailableError(Exception):
    """The window cannot be created (WebView2 missing, pythonnet error...)."""


class AppWindow:
    def __init__(
        self,
        url: str,
        state_path: Path,
        storage_dir: Path,
        icon: Path | None = None,
        webview_module: Any = None,
    ) -> None:
        self.url = url
        self.state_path = state_path
        self.storage_dir = storage_dir
        self.icon = icon
        self._webview = webview_module
        self._window: Any = None
        self._state = WindowState()
        self._quitting = False
        self._minimized = False
        self._maximized = False
        self._lock = threading.Lock()

    def start(self, hidden: bool) -> None:
        """Create the window and run its loop: blocks the main thread until ``destroy``."""
        try:
            webview = self._webview
            if webview is None:
                import webview

                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
            webview.settings["ALLOW_DOWNLOADS"] = True
            webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
            screens = [(s.x, s.y, s.width, s.height) for s in webview.screens]
            self._state = load_window_state(self.state_path, screens)
            self._maximized = self._state.maximized
            window = webview.create_window(
                TITLE,
                self.url,
                width=self._state.width,
                height=self._state.height,
                x=self._state.x,
                y=self._state.y,
                min_size=(MIN_WIDTH, MIN_HEIGHT),
                hidden=hidden,
                maximized=self._state.maximized,
                background_color=BACKGROUND,
            )
            window.events.closing += self._on_closing
            window.events.minimized += self._on_minimized
            window.events.maximized += self._on_maximized
            window.events.restored += self._on_restored
            self._window = window
            self.storage_dir.mkdir(parents=True, exist_ok=True)
            webview.start(
                gui="edgechromium",
                debug=False,
                private_mode=False,  # keep the interface's local storage
                storage_path=str(self.storage_dir),
                icon=str(self.icon) if self.icon else None,
            )
        except Exception as exc:
            raise WindowUnavailableError(str(exc)) from exc

    def show(self) -> None:
        """Bring the window back (from the tray or a second launch); any thread."""
        window = self._window
        if window is None:
            return
        window.show()
        if self._minimized:
            window.restore()
            if self._maximized:
                window.maximize()

    def destroy(self) -> None:
        """« Quitter »: remember the window, close it, and let ``start`` return."""
        self._quitting = True
        window = self._window
        if window is not None:
            self._remember()
            window.destroy()

    def _on_closing(self) -> bool:
        if self._quitting:
            return True
        self._remember()
        self._window.hide()
        return False  # cancel: the window is only hidden

    def _on_minimized(self) -> None:
        self._minimized = True

    def _on_maximized(self) -> None:
        self._minimized = False
        self._maximized = True

    def _on_restored(self) -> None:
        self._minimized = False
        self._maximized = False

    def _remember(self) -> None:
        window = self._window
        with self._lock:
            try:
                if self._maximized or self._minimized:
                    # keep the last normal size and place, only the flag changes
                    state = WindowState(
                        self._state.width,
                        self._state.height,
                        self._state.x,
                        self._state.y,
                        maximized=self._maximized,
                    )
                else:
                    state = WindowState(window.width, window.height, window.x, window.y)
                self._state = state
                save_window_state(self.state_path, state)
            except Exception:
                logger.warning("Could not save the window's size and place", exc_info=True)
