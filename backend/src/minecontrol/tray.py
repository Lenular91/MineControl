"""Desktop entry point: ``pythonw -m minecontrol.tray`` (ADR 0029).

The backend runs in the background behind an icon near the clock; a second
launch only opens the interface of the one already running.
"""

import argparse
import os
import sys
import webbrowser
from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError

from minecontrol.core.config import Settings
from minecontrol.core.paths import DataLayout
from minecontrol.desktop.dialogs import show_error
from minecontrol.desktop.instance import SingleInstance
from minecontrol.desktop.server import BackgroundServer, LaunchError, configure_logging
from minecontrol.desktop.startup import StartupEntry
from minecontrol.desktop.tray_icon import TITLE, TrayIcon


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="minecontrol.tray")
    parser.add_argument(
        "--no-browser", action="store_true", help="do not open the interface (start with Windows)"
    )
    return parser.parse_args(argv)


def use_bundled_frontend(executable: Path) -> None:
    """Installed copy: serve the interface shipped next to the embedded Python.

    ``<install>\\python\\pythonw.exe`` and ``<install>\frontend``; an explicit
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
    instance = SingleInstance()
    if not instance.acquire():
        webbrowser.open(f"http://127.0.0.1:{settings.port}/")
        return 0
    server = BackgroundServer(settings)
    try:
        configure_logging(DataLayout(settings.data_dir).logs_dir)
        try:
            server.start()
        except LaunchError as exc:
            show_error(TITLE, exc.message)
            return 1
        if not args.no_browser:
            webbrowser.open(server.url)
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        TrayIcon(server, StartupEntry(), pythonw).run()
        return 0
    finally:
        server.stop()
        instance.release()


if __name__ == "__main__":
    raise SystemExit(main())
