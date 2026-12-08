"""The application window's size and place, remembered between launches (ADR 0030).

Anything unreadable falls back to the defaults: a lost window size must never
keep MineControl from opening.
"""

import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path

DEFAULT_WIDTH = 1280
DEFAULT_HEIGHT = 800
MIN_WIDTH = 960
MIN_HEIGHT = 600

# (left, top, width, height) of each screen
Screen = tuple[int, int, int, int]


@dataclass(frozen=True)
class WindowState:
    width: int = DEFAULT_WIDTH
    height: int = DEFAULT_HEIGHT
    x: int | None = None
    y: int | None = None
    maximized: bool = False


def _on_a_screen(x: int, y: int, screens: Sequence[Screen]) -> bool:
    return any(
        left <= x < left + width and top <= y < top + height for left, top, width, height in screens
    )


def _parse(raw: object) -> WindowState:
    if not isinstance(raw, dict):
        raise TypeError("not an object")
    width, height = raw.get("width", DEFAULT_WIDTH), raw.get("height", DEFAULT_HEIGHT)
    x, y = raw.get("x"), raw.get("y")
    maximized = raw.get("maximized", False)
    numbers = (width, height, *(v for v in (x, y) if v is not None))
    if any(isinstance(v, bool) or not isinstance(v, int) for v in numbers):
        raise TypeError("not integers")
    if not isinstance(maximized, bool) or (x is None) != (y is None):
        raise TypeError("bad position or flag")
    return WindowState(width=width, height=height, x=x, y=y, maximized=maximized)


def load_window_state(path: Path, screens: Sequence[Screen]) -> WindowState:
    try:
        state = _parse(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        return WindowState()
    state = replace(state, width=max(state.width, MIN_WIDTH), height=max(state.height, MIN_HEIGHT))
    if state.x is not None and state.y is not None and not _on_a_screen(state.x, state.y, screens):
        state = replace(state, x=None, y=None)
    return state


def save_window_state(path: Path, state: WindowState) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f"{path.name}.tmp")
    partial.write_text(json.dumps(asdict(state)), encoding="utf-8")
    partial.replace(path)
