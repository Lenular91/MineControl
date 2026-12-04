import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from minecontrol.core.config import Settings
from minecontrol.main import create_app

# Requests must carry a loopback Host header: the API rejects any other host.
BASE_URL = "http://127.0.0.1:8000"


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Never touch the real %LOCALAPPDATA%\\MineControl nor inherit MINECONTROL_* settings."""
    for name in list(os.environ):
        if name.upper().startswith("MINECONTROL_"):
            monkeypatch.delenv(name)
    local_app_data = tmp_path / "LocalAppData"
    monkeypatch.setenv("LOCALAPPDATA", str(local_app_data))
    # Do not serve the repository's real frontend build (its catch-all route
    # would shadow routes that tests add after create_app()).
    monkeypatch.setenv("MINECONTROL_FRONTEND_DIR", str(tmp_path / "no-frontend-build"))
    return local_app_data


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(data_dir=tmp_path / "Data")


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings), base_url=BASE_URL) as test_client:
        yield test_client
