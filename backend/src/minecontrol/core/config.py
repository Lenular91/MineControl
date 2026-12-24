"""Application settings, read from ``MINECONTROL_*`` environment variables.

| Variable                      | Default                      |
|-------------------------------|------------------------------|
| MINECONTROL_DATA_DIR          | %LOCALAPPDATA%\\MineControl, |
|                               | ~/.local/share/MineControl   |
| MINECONTROL_PORT              | 8000                         |
| MINECONTROL_DEV_FRONTEND_PORT | 5173 (Vite dev server)       |
| MINECONTROL_FRONTEND_DIR      | <repository>\\frontend\\dist |

The bind address is deliberately not configurable: the administration API
only ever listens on 127.0.0.1. Both ports feed the browser Origin allowlist.
"""

import os
from pathlib import Path
from typing import Self

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from minecontrol.core.system import WINDOWS

APP_DIR_NAME = "MineControl"
DEFAULT_PORT = 8000
DEFAULT_DEV_FRONTEND_PORT = 5173
# backend/src/minecontrol/core/config.py → repository root
REPOSITORY_DIR = Path(__file__).resolve().parents[4]


def default_data_dir() -> Path:
    """``%LOCALAPPDATA%\\MineControl``: per-user, not roamed, outside OneDrive;
    on Linux, the user's own data folder."""
    if not WINDOWS:
        base = os.environ.get("XDG_DATA_HOME")
        return (Path(base) if base else Path.home() / ".local" / "share") / APP_DIR_NAME
    local_app_data = os.environ.get("LOCALAPPDATA")
    folder = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
    return folder / APP_DIR_NAME


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="MINECONTROL_",
        extra="ignore",
        frozen=True,
        validate_default=True,
    )

    source_profile: bool = False
    data_dir: Path = Field(default_factory=default_data_dir)
    port: int = Field(default=DEFAULT_PORT, ge=1, le=65535)
    dev_frontend_port: int = Field(default=DEFAULT_DEV_FRONTEND_PORT, ge=1, le=65535)
    # Built frontend served by the backend; ignored when it does not exist.
    frontend_dir: Path = Field(default=REPOSITORY_DIR / "frontend" / "dist")

    @field_validator("data_dir")
    @classmethod
    def _validate_data_dir(cls, value: Path) -> Path:
        raw = str(value)
        if raw.startswith(("\\\\", "//")):
            # SQLite and Windows file locking are unreliable on network shares;
            # this also rejects device paths such as \\?\ and \\.\
            raise ValueError("network (UNC) and device paths are not supported")
        expanded = value.expanduser()
        if not expanded.is_absolute():  # on Windows, that includes a drive
            raise ValueError(r"must be an absolute path, e.g. D:\MineControlData")
        return expanded.resolve()

    @model_validator(mode="after")
    def protect_installed_profile(self) -> Self:
        # Validate resolved paths before the application creates folders or
        # runs migrations, even for an inherited MINECONTROL_DATA_DIR.
        if self.source_profile and self.data_dir.is_relative_to(default_data_dir().resolve()):
            raise ValueError(
                "Le dossier de la version installée est réservé. Utilisez scripts\\preview.cmd "
                "ou choisissez un autre MINECONTROL_DATA_DIR."
            )
        return self
