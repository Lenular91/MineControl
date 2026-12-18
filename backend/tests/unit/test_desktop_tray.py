"""The tray icon's menu and the desktop entry point (desktop/tray_icon.py, tray.py)."""

import os
from pathlib import Path

import pytest

from minecontrol import tray
from minecontrol.desktop.app_window import AppWindow, WindowUnavailableError
from minecontrol.desktop.instance import SingleInstance
from minecontrol.desktop.server import BackgroundServer, LaunchError, configure_logging
from minecontrol.desktop.show_signal import ShowSignal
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
        "Ouvrir dans le navigateur",
        "Démarrer avec Windows",
        "Quitter",
    ]
    assert load_image().size == (256, 256)


class FakeWindow:
    def __init__(self, events: list[str]) -> None:
        self.events = events

    def show(self) -> None:
        self.events.append("window.show")

    def destroy(self) -> None:
        self.events.append("window.destroy")


def test_open_without_window_opens_the_browser() -> None:
    opened: list[str] = []
    TrayIcon(FakeServer(), FakeStartup(), PYTHONW, open_url=opened.append).open()
    assert opened == ["http://127.0.0.1:8123/"]


def test_open_shows_the_window() -> None:
    events: list[str] = []
    opened: list[str] = []
    icon = TrayIcon(
        FakeServer(),
        FakeStartup(),
        PYTHONW,
        open_url=opened.append,
        window=FakeWindow(events),  # type: ignore[arg-type]
    )
    icon.open()
    assert events == ["window.show"]
    assert opened == []


def test_open_in_browser() -> None:
    opened: list[str] = []
    icon = TrayIcon(
        FakeServer(),
        FakeStartup(),
        PYTHONW,
        open_url=opened.append,
        window=FakeWindow([]),  # type: ignore[arg-type]
    )
    icon.open_in_browser()
    assert opened == ["http://127.0.0.1:8123/"]


def test_toggle_start_with_windows() -> None:
    startup = FakeStartup()
    icon = TrayIcon(FakeServer(), startup, PYTHONW, open_url=lambda url: None)
    icon.toggle_startup()
    assert startup.command == startup_command(PYTHONW)
    icon.toggle_startup()
    assert startup.command is None


def test_quit_stops_server_then_icon_then_window() -> None:
    events: list[str] = []
    icon = TrayIcon(
        FakeServer(events),
        FakeStartup(),
        PYTHONW,
        open_url=lambda url: None,
        window=FakeWindow(events),  # type: ignore[arg-type]
    )
    icon._icon = FakeIcon(events)
    icon.quit()
    assert events == [
        "server.stop",
        "icon.stop (MineControl — arrêt en cours…)",
        "window.destroy",
    ]
    assert icon.stopped.is_set()
    icon.close()  # idempotent: the icon is not stopped twice
    assert len(events) == 3


def test_main_opens_browser_when_already_running(monkeypatch: pytest.MonkeyPatch) -> None:
    opened: list[str] = []
    started: list[int] = []
    monkeypatch.setattr(SingleInstance, "acquire", lambda self: False)
    monkeypatch.setattr(ShowSignal, "notify", lambda self: False)  # older instance
    monkeypatch.setattr(BackgroundServer, "start", lambda self, timeout=60.0: started.append(1))
    monkeypatch.setattr("webbrowser.open", opened.append)
    assert tray.main([]) == 0
    assert started == []
    assert opened == ["http://127.0.0.1:8000/"]


def test_main_signals_running_instance(monkeypatch: pytest.MonkeyPatch) -> None:
    opened: list[str] = []
    monkeypatch.setattr(SingleInstance, "acquire", lambda self: False)
    monkeypatch.setattr(ShowSignal, "notify", lambda self: True)
    monkeypatch.setattr("webbrowser.open", opened.append)
    assert tray.main([]) == 0
    assert opened == []


def _no_backend(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("MINECONTROL_DATA_DIR", str(tmp_path / "Data"))
    monkeypatch.setattr(SingleInstance, "acquire", lambda self: True)
    monkeypatch.setattr(SingleInstance, "release", lambda self: None)
    monkeypatch.setattr(ShowSignal, "listen", lambda self, callback: None)
    monkeypatch.setattr(BackgroundServer, "start", lambda self, timeout=60.0: None)
    monkeypatch.setattr(BackgroundServer, "stop", lambda self, timeout=600.0: None)


def test_window_failure_falls_back_to_browser(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _no_backend(monkeypatch, tmp_path)
    opened: list[str] = []

    def no_window(self: AppWindow, hidden: bool) -> None:
        raise WindowUnavailableError("WebView2 runtime not found")

    monkeypatch.setattr(AppWindow, "start", no_window)
    # the detached icon is « quit » at once, so main does not wait
    monkeypatch.setattr(TrayIcon, "run_detached", lambda self: self.stopped.set())
    monkeypatch.setattr("webbrowser.open", opened.append)
    try:
        assert tray.main([]) == 0
    finally:
        configure_logging(None)
    assert opened == ["http://127.0.0.1:8000/"]


def test_main_opens_the_window_hidden_when_started_with_windows(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _no_backend(monkeypatch, tmp_path)
    shown: list[bool] = []
    monkeypatch.setattr(AppWindow, "start", lambda self, hidden: shown.append(hidden))
    monkeypatch.setattr(TrayIcon, "run_detached", lambda self: None)
    try:
        assert tray.main(["--no-browser"]) == 0
    finally:
        configure_logging(None)
    assert shown == [True]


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


def test_preview_does_not_change_windows_startup() -> None:
    icon = TrayIcon(FakeServer(), None, PYTHONW)
    assert "Démarrer avec Windows" not in [label for label, _ in icon.menu_items()]
    icon.toggle_startup()


def test_preview_cannot_wake_the_installed_app(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MINECONTROL_SOURCE_PROFILE", "1")
    monkeypatch.setenv("MINECONTROL_DATA_DIR", str(tmp_path / "Preview"))
    seen: list[str] = []

    def busy(instance: SingleInstance) -> bool:
        seen.append(instance.name)
        return False

    def notify(signal: ShowSignal) -> bool:
        seen.append(signal.name)
        return True

    monkeypatch.setattr(SingleInstance, "acquire", busy)
    monkeypatch.setattr(ShowSignal, "notify", notify)
    assert tray.main([]) == 0
    assert seen == [SingleInstance().name + ".Preview", ShowSignal().name + ".Preview"]
