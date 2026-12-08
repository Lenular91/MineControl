"""The tray icon's menu and the desktop entry point (desktop/tray_icon.py, tray.py)."""

import os
from pathlib import Path

import pytest

from minecontrol import tray
from minecontrol.desktop.instance import SingleInstance
from minecontrol.desktop.server import BackgroundServer, LaunchError, configure_logging
from minecontrol.desktop.startup import StartupEntry, startup_command
from minecontrol.desktop.tray_icon import TrayIcon, load_image

PYTHONW = Path("p/pythonw.exe")


class FakeServer:
    url = "http://127.0.0.1:8123/"

    def __init__(self, events: list[str] | None = None) -> None:
        self.events = events if events is not None else []

    def stop(self, timeout: float = 600.0) -> None:
        self.events.append("server.stop")


class FakeStartup(StartupEntry):
    def __init__(self) -> None:
        super().__init__("unused", "unused")
        self.command: str | None = None

    def is_enabled(self) -> bool:
        return self.command is not None

    def enable(self, command: str) -> None:
        self.command = command

    def disable(self) -> None:
        self.command = None


class FakeIcon:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.title = "MineControl"

    def stop(self) -> None:
        self.events.append(f"icon.stop ({self.title})")


def test_menu_labels_and_default() -> None:
    icon = TrayIcon(FakeServer(), FakeStartup(), PYTHONW, open_url=lambda url: None)
    assert [label for label, _ in icon.menu_items()] == [
        "Ouvrir MineControl",
        "Démarrer avec Windows",
        "Quitter",
    ]
    assert load_image().size == (64, 64)


def test_open_opens_the_interface() -> None:
    opened: list[str] = []
    TrayIcon(FakeServer(), FakeStartup(), PYTHONW, open_url=opened.append).open()
    assert opened == ["http://127.0.0.1:8123/"]


def test_toggle_start_with_windows() -> None:
    startup = FakeStartup()
    icon = TrayIcon(FakeServer(), startup, PYTHONW, open_url=lambda url: None)
    icon.toggle_startup()
    assert startup.command == startup_command(PYTHONW)
    icon.toggle_startup()
    assert startup.command is None


def test_quit_stops_the_server_then_the_icon() -> None:
    events: list[str] = []
    icon = TrayIcon(FakeServer(events), FakeStartup(), PYTHONW, open_url=lambda url: None)
    icon._icon = FakeIcon(events)
    icon.quit()
    assert events == ["server.stop", "icon.stop (MineControl — arrêt en cours…)"]


def test_main_opens_browser_when_already_running(monkeypatch: pytest.MonkeyPatch) -> None:
    opened: list[str] = []
    started: list[int] = []
    monkeypatch.setattr(SingleInstance, "acquire", lambda self: False)
    monkeypatch.setattr(BackgroundServer, "start", lambda self, timeout=60.0: started.append(1))
    monkeypatch.setattr("webbrowser.open", opened.append)
    assert tray.main([]) == 0
    assert started == []
    assert opened == ["http://127.0.0.1:8000/"]


def test_main_shows_launch_errors(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("MINECONTROL_DATA_DIR", str(tmp_path / "Data"))
    errors: list[tuple[str, str]] = []
    released: list[bool] = []

    def fail(self: BackgroundServer, timeout: float = 60.0) -> None:
        raise LaunchError("Le port 8000 est déjà utilisé.")

    monkeypatch.setattr(SingleInstance, "acquire", lambda self: True)
    monkeypatch.setattr(SingleInstance, "release", lambda self: released.append(True))
    monkeypatch.setattr(BackgroundServer, "start", fail)
    monkeypatch.setattr(tray, "show_error", lambda title, message: errors.append((title, message)))
    try:
        assert tray.main(["--no-browser"]) == 1
    finally:
        configure_logging(None)
    assert errors == [("MineControl", "Le port 8000 est déjà utilisé.")]
    assert released == [True]


def test_installed_copy_serves_its_bundled_frontend(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "python").mkdir()
    (tmp_path / "frontend").mkdir()
    monkeypatch.delenv("MINECONTROL_FRONTEND_DIR")
    tray.use_bundled_frontend(tmp_path / "python" / "pythonw.exe")
    assert os.environ["MINECONTROL_FRONTEND_DIR"] == str((tmp_path / "frontend").resolve())


def test_development_copy_keeps_the_default_frontend(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("MINECONTROL_FRONTEND_DIR")
    tray.use_bundled_frontend(tmp_path / ".venv" / "Scripts" / "pythonw.exe")
    assert "MINECONTROL_FRONTEND_DIR" not in os.environ
