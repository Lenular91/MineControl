"""Plugins of a Paper server."""

import io
import zipfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from support.servers import _create, _wait


def _jar(path: Path, entries: Mapping[str, str | bytes]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    return path


def _server(client: TestClient, software: str) -> dict[str, Any]:
    created: dict[str, Any] = _create(client, software=software, name=software).json()
    _wait(client, created["id"])
    return created


def _code(response: Any) -> str:
    code: str = response.json()["error"]["code"]
    return code


def _plugin_bytes(name: str, entries: dict[str, str] | None = None) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for entry, data in (entries or {"plugin.yml": f"name: {name}\nversion: 1\n"}).items():
            archive.writestr(entry, data)
    return buffer.getvalue()
