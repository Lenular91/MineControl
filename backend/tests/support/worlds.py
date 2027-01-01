"""Worlds, and the archives they come in."""

import gzip
import io
import zipfile
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from minecontrol.services.backups import BackupManager
from support.servers import Setup, _create, _wait

LEVEL = gzip.compress(b"\x0a\x00\x00\x0a\x00\x04Data\x00\x00")
TERRAIN = "region/r.-1.0.mca"


def _zip(entries: dict[str, bytes]) -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path, data in entries.items():
            archive.writestr(path, data)
    return stream.getvalue()


class Site:
    def __init__(self, client: TestClient, setup: Setup, software: str = "vanilla") -> None:
        self.client = client
        self.id: str = _create(client, software=software).json()["id"]
        assert _wait(client, self.id)["phase"] == "done"
        self.path = setup.servers_dir / self.id
        self.base = f"/api/v1/servers/{self.id}/worlds"
        app: Any = client.app
        self.backups: BackupManager = app.state.backups
        self.world = self.path / "world"
        self.world.mkdir(exist_ok=True)
        (self.world / "level.dat").write_bytes(LEVEL)
        (self.world / "region").mkdir()
        (self.world / TERRAIN).write_bytes(b"terrain")

    def upload(self, data: bytes, name: str = "Essai", *, size: int | None = None) -> Any:
        return self.client.post(
            self.base + "/import",
            content=data,
            params={"name": name, "size": len(data) if size is None else size},
        )

    def copy(self, name: str = "Copie", source: str = "world") -> Any:
        return self.client.post(self.base + "/duplicate", json={"source": source, "name": name})

    def select(self, name: str, expected: str = "world") -> Any:
        return self.client.put(
            self.base + "/current", json={"name": name, "expected_current": expected}
        )

    def listing(self) -> dict[str, Any]:
        result: dict[str, Any] = self.client.get(self.base).json()
        return result


@pytest.fixture
def setup(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Setup:
    return Setup(client, tmp_path, monkeypatch)
