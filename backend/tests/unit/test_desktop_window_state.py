"""The window's size and place, remembered between launches (desktop/window_state.py)."""

from pathlib import Path

from minecontrol.desktop.window_state import WindowState, load_window_state, save_window_state

SCREEN = [(0, 0, 1920, 1080)]


def test_state_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "window.json"
    state = WindowState(width=1500, height=900, x=100, y=50, maximized=True)
    save_window_state(path, state)
    assert load_window_state(path, SCREEN) == state


def test_missing_state_uses_defaults(tmp_path: Path) -> None:
    assert load_window_state(tmp_path / "window.json", SCREEN) == WindowState()


def test_corrupt_state_uses_defaults(tmp_path: Path) -> None:
    path = tmp_path / "window.json"
    for content in ("{pas du json", '{"width": "x"}', "[1, 2]"):
        path.write_text(content, encoding="utf-8")
        assert load_window_state(path, SCREEN) == WindowState()


def test_offscreen_position_is_dropped(tmp_path: Path) -> None:
    path = tmp_path / "window.json"
    save_window_state(path, WindowState(width=1400, height=850, x=3000, y=40))
    assert load_window_state(path, SCREEN) == WindowState(width=1400, height=850)


def test_position_on_a_second_screen_is_kept(tmp_path: Path) -> None:
    path = tmp_path / "window.json"
    state = WindowState(x=-1500, y=200)
    save_window_state(path, state)
    assert load_window_state(path, [*SCREEN, (-1920, 0, 1920, 1080)]) == state


def test_size_is_at_least_the_minimum(tmp_path: Path) -> None:
    path = tmp_path / "window.json"
    save_window_state(path, WindowState(width=200, height=100))
    loaded = load_window_state(path, SCREEN)
    assert (loaded.width, loaded.height) == (960, 600)
