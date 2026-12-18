"""Desktop entry point: ``pythonw -m minecontrol.tray`` (ADR 0029, ADR 0030).

The backend runs in the background behind an icon near the clock, and the
interface opens in MineControl's own window (the browser if the window cannot
be created). A second launch only shows the window of the one already running.
"""

import argparse
import logging
import os
import sys
import webbrowser
from collections.abc import Sequence
from importlib import resources
from pathlib import Path

from pydantic import ValidationError

from minecontrol.core.config import Settings
from minecontrol.core.paths import DataLayout
from minecontrol.desktop.app_window import AppWindow, WindowUnavailableError
from minecontrol.desktop.dialogs import show_error
from minecontrol.desktop.instance import MUTEX_NAME, SingleInstance
from minecontrol.desktop.server import BackgroundServer, LaunchError, configure_logging
from minecontrol.desktop.show_signal import SHOW_EVENT_NAME, ShowSignal
from minecontrol.desktop.startup import StartupEntry
from minecontrol.desktop.tray_icon import TITLE, TrayIcon

logger = logging.getLogger(__name__)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="minecontrol.tray")
    parser.add_argument(
        "--no-browser", action="store_true", help="do not open the interface (start with Windows)"
    )
    return parser.parse_args(argv)


def use_bundled_frontend(executable: Path) -> None:
    """Installed copy: serve the interface shipped next to the embedded Python.

    The installer puts ``python`` and ``frontend`` side by side; an explicit
    MINECONTROL_FRONTEND_DIR still wins.
    """
    bundled = executable.resolve().parent.parent / "frontend"
    if bundled.is_dir():
        os.environ.setdefault("MINECONTROL_FRONTEND_DIR", str(bundled))


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    use_bundled_frontend(Path(sys.executable))
    try:
        settings = Settings()
    except ValidationError as exc:
        show_error(TITLE, f"La configuration de MineControl est invalide :\n{exc}")
        return 1
    suffix = ".Preview" if settings.source_profile else ""
    instance = SingleInstance(MUTEX_NAME + suffix)
    signal = ShowSignal(SHOW_EVENT_NAME + suffix)
    if not instance.acquire():
        # The running instance shows its window; an older one (or one without
        # a window) does not listen: open the browser instead.
        if not signal.notify():
            webbrowser.open(f"http://127.0.0.1:{settings.port}/")
        return 0
    server = BackgroundServer(settings)
    icon: TrayIcon | None = None
    try:
        layout = DataLayout(settings.data_dir)
        configure_logging(layout.logs_dir)
        try:
            server.start()
        except LaunchError as exc:
            show_error(TITLE, exc.message)
            return 1
        window = AppWindow(
            server.url,
            settings.data_dir / "window.json",
            settings.data_dir / "webview",
            icon=resources_path("MineControl.ico"),
        )
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        startup = None if settings.source_profile else StartupEntry()
        icon = TrayIcon(server, startup, pythonw, window=window)
        signal.listen(icon.open)
        icon.run_detached()
        try:
            window.start(hidden=args.no_browser)
        except WindowUnavailableError as exc:
            logger.warning("No application window, using the browser: %s", exc)
            icon.window = None
            if not args.no_browser:
                webbrowser.open(server.url)
            icon.stopped.wait()
        return 0
    finally:
        signal.close()
        server.stop()
        if icon is not None:
            icon.close()
        instance.release()


def resources_path(name: str) -> Path | None:
    """A file shipped in ``minecontrol.desktop`` (the window's icon)."""
    path = Path(str(resources.files("minecontrol.desktop").joinpath(name)))
    return path if path.is_file() else None


if __name__ == "__main__":
    raise SystemExit(main())
