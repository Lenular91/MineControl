"""MineControl's own window (desktop/app_window.py), with a fake pywebview."""

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from minecontrol.desktop.app_window import AppWindow, WindowUnavailableError
from minecontrol.desktop.window_state import WindowState, load_window_state, save_window_state


class FakeEvent:
    def __init__(self) -> None:
        self.handlers: list[Any] = []

    def __iadd__(self, handler: Any) -> "FakeEvent":
        self.handlers.append(handler)
        return self

    def fire(self) -> Any:
        return [handler() for handler in self.handlers]


class FakeWindow:
    def __init__(self, calls: list[str]) -> None:
        self.calls = calls
        self.width, self.height, self.x, self.y = 1300, 850, 40, 30
        self.events = SimpleNamespace(
            closing=FakeEvent(), minimized=FakeEvent(), maximized=FakeEvent(), restored=FakeEvent()
        )

    def hide(self) -> None:
        self.calls.append("hide")

    def show(self) -> None:
        self.calls.append("show")

    def restore(self) -> None:
        self.calls.append("restore")

    def maximize(self) -> None:
        self.calls.append("maximize")

    def destroy(self) -> None:
        self.calls.append("destroy")


class FakeWebview:
    def __init__(self) -> None:
        self.settings: dict[str, Any] = {
            "ALLOW_DOWNLOADS": False,
            "OPEN_EXTERNAL_LINKS_IN_BROWSER": False,
        }
        self.screens = [SimpleNamespace(x=0, y=0, width=1920, height=1080)]
        self.calls: list[str] = []
        self.created: dict[str, Any] = {}
        self.started: dict[str, Any] = {}
        self.window = FakeWindow(self.calls)

    def create_window(self, title: str, url: str, **options: Any) -> FakeWindow:
        self.created = {"title": title, "url": url, **options}
        return self.window

    def start(self, **options: Any) -> None:
        self.started = options


def _window(tmp_path: Path, webview: FakeWebview) -> AppWindow:
    return AppWindow(
        "http://127.0.0.1:8123/",
        tmp_path / "window.json",
        tmp_path / "webview",
        webview_module=webview,
    )


def test_window_settings_allow_downloads_and_external_links(tmp_path: Path) -> None:
    webview = FakeWebview()
    _window(tmp_path, webview).start(hidden=False)
    assert webview.settings["ALLOW_DOWNLOADS"] is True
    assert webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] is True
    assert webview.started["debug"] is False
    assert webview.started["private_mode"] is False  # the interface keeps its local storage
    assert webview.started["storage_path"] == str(tmp_path / "webview")
    assert webview.created["title"] == "MineControl"
    assert webview.created["url"] == "http://127.0.0.1:8123/"
    assert webview.created["min_size"] == (960, 600)
    assert webview.created["hidden"] is False


def test_window_uses_saved_state(tmp_path: Path) -> None:
    save_window_state(tmp_path / "window.json", WindowState(1500, 900, 10, 20, maximized=True))
    webview = FakeWebview()
    _window(tmp_path, webview).start(hidden=True)
    created = webview.created
    assert (created["width"], created["height"], created["x"], created["y"]) == (1500, 900, 10, 20)
    assert created["maximized"] is True
    assert created["hidden"] is True


def test_closing_hides_instead_of_quitting(tmp_path: Path) -> None:
    webview = FakeWebview()
    window = _window(tmp_path, webview)
    window.start(hidden=False)
    assert webview.window.events.closing.fire() == [False]  # close cancelled
    assert webview.calls == ["hide"]
    saved = load_window_state(tmp_path / "window.json", [(0, 0, 1920, 1080)])
    assert saved == WindowState(1300, 850, 40, 30)


def test_destroy_lets_the_window_close(tmp_path: Path) -> None:
    webview = FakeWebview()
    window = _window(tmp_path, webview)
    window.start(hidden=False)
    window.destroy()
    assert webview.window.events.closing.fire() == [True]
    assert webview.calls == ["destroy"]


def test_show_restores_a_minimized_maximized_window(tmp_path: Path) -> None:
    webview = FakeWebview()
    window = _window(tmp_path, webview)
    window.start(hidden=False)
    webview.window.events.maximized.fire()
    webview.window.events.minimized.fire()
    window.show()
    assert webview.calls == ["show", "restore", "maximize"]


def test_window_failure_is_reported(tmp_path: Path) -> None:
    webview = FakeWebview()

    def fail(**options: Any) -> None:
        raise RuntimeError("WebView2 runtime not found")

    webview.start = fail  # type: ignore[method-assign]
    with pytest.raises(WindowUnavailableError, match="WebView2"):
        _window(tmp_path, webview).start(hidden=False)
