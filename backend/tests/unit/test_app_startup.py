from pathlib import Path

from fastapi.testclient import TestClient

from minecontrol.core.config import Settings
from minecontrol.main import create_app


def test_startup_creates_data_layout_in_configured_directory(tmp_path: Path) -> None:
    data_dir = tmp_path / "Data"
    app = create_app(Settings(data_dir=data_dir))

    assert not data_dir.exists()
    with TestClient(app):
        assert (data_dir / "database").is_dir()
        assert (data_dir / "servers").is_dir()

    assert app.state.settings.data_dir == data_dir.resolve()


def test_default_app_uses_localappdata(isolated_environment: Path) -> None:
    with TestClient(create_app()):
        assert (isolated_environment / "MineControl" / "servers").is_dir()
