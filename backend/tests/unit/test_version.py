"""One version for the whole app, read from pyproject.toml (ADR 0041)."""

import json
import tomllib
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _backend_version() -> str:
    data = tomllib.loads((ROOT / "backend" / "pyproject.toml").read_text(encoding="utf-8"))
    return str(data["project"]["version"])


def test_version_is_1_0_0() -> None:
    assert _backend_version() == "1.0.0"
    assert version("minecontrol") == "1.0.0"


def test_frontend_version_matches_backend() -> None:
    package = json.loads((ROOT / "frontend" / "package.json").read_text(encoding="utf-8"))
    assert package["version"] == _backend_version()
