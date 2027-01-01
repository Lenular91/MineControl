import os
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from minecontrol.core.config import Settings
from minecontrol.db.engine import build_engine
from minecontrol.db.migrate import migrate_database
from minecontrol.main import create_app

# So that a failed assert of a shared helper shows its values, as in a test file.
pytest.register_assert_rewrite("support")

# The window, the icon near the clock and the installer only exist on Windows.
if sys.platform != "win32":
    collect_ignore_glob = ["unit/test_desktop_*.py", "unit/test_build_installer.py"]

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
    monkeypatch.setenv("XDG_DATA_HOME", str(local_app_data))  # its name on Linux
    # Do not serve the repository's real frontend build (its catch-all route
    # would shadow routes that tests add after create_app()).
    monkeypatch.setenv("MINECONTROL_FRONTEND_DIR", str(tmp_path / "no-frontend-build"))
    return local_app_data


@pytest.fixture(autouse=True)
def no_box_discovery(monkeypatch: pytest.MonkeyPatch) -> None:
    """Never search the real network for a UPnP box (ADR 0032): none answers."""
    monkeypatch.setattr("minecontrol.services.upnp._search", lambda timeout: [])


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(data_dir=tmp_path / "Data")


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings), base_url=BASE_URL) as test_client:
        yield test_client


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    """A database migrated to the latest revision, like the app uses it."""
    database_file = tmp_path / "minecontrol.db"
    migrate_database(database_file, tmp_path / "backups")
    engine = build_engine(database_file)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with Session(engine, expire_on_commit=False) as session:
        yield session
