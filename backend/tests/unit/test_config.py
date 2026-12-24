from pathlib import Path

import pytest
from pydantic import ValidationError

from minecontrol.core.config import DEFAULT_PORT, Settings


def test_default_data_dir_is_minecontrol_under_localappdata(isolated_environment: Path) -> None:
    settings = Settings()

    assert settings.data_dir == (isolated_environment / "MineControl").resolve()
    assert settings.port == DEFAULT_PORT


def test_data_dir_can_be_overridden_by_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MINECONTROL_DATA_DIR", str(tmp_path / "Custom Data"))

    assert Settings().data_dir == (tmp_path / "Custom Data").resolve()


def test_port_can_be_overridden_by_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MINECONTROL_PORT", "8123")

    assert Settings().port == 8123


@pytest.mark.parametrize("variable", ["MINECONTROL_PORT", "MINECONTROL_DEV_FRONTEND_PORT"])
@pytest.mark.parametrize("port", ["0", "65536", "http"])
def test_invalid_port_is_rejected(
    monkeypatch: pytest.MonkeyPatch, variable: str, port: str
) -> None:
    monkeypatch.setenv(variable, port)

    with pytest.raises(ValidationError):
        Settings()


def test_dev_frontend_port_defaults_to_vite_and_can_be_overridden(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert Settings().dev_frontend_port == 5173

    monkeypatch.setenv("MINECONTROL_DEV_FRONTEND_PORT", "3000")

    assert Settings().dev_frontend_port == 3000


@pytest.mark.parametrize(
    "data_dir",
    [
        "relative\\folder",
        "MineControlData",
        "C:relative",  # drive-relative: depends on the current directory of drive C
        "\\\\server\\share\\MineControl",  # UNC: SQLite and file locks are unsafe on shares
        "//server/share/MineControl",
        "\\\\?\\C:\\MineControl",
    ],
)
def test_unsafe_data_dir_is_rejected(data_dir: str) -> None:
    with pytest.raises(ValidationError):
        Settings(data_dir=Path(data_dir))


def test_settings_are_immutable() -> None:
    settings = Settings()

    with pytest.raises(ValidationError):
        settings.port = 9000


@pytest.mark.parametrize("suffix", ["MineControl", "MineControl/servers", "preview/../MineControl"])
def test_source_profile_refuses_installed_data_before_migration(
    isolated_environment: Path, monkeypatch: pytest.MonkeyPatch, suffix: str
) -> None:
    monkeypatch.setenv("MINECONTROL_SOURCE_PROFILE", "1")
    monkeypatch.setenv("MINECONTROL_DATA_DIR", str(isolated_environment / suffix))
    with pytest.raises(ValidationError, match="version installée"):
        Settings()
    assert not (isolated_environment / "MineControl").exists()


def test_source_profile_allows_separate_preview(isolated_environment: Path) -> None:
    path = isolated_environment / "MineControl-preview"
    assert Settings(source_profile=True, data_dir=path).data_dir == path.resolve()
