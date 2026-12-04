import os
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Never touch the real %LOCALAPPDATA%\\MineControl nor inherit MINECONTROL_* settings."""
    for name in list(os.environ):
        if name.upper().startswith("MINECONTROL_"):
            monkeypatch.delenv(name)
    local_app_data = tmp_path / "LocalAppData"
    monkeypatch.setenv("LOCALAPPDATA", str(local_app_data))
    return local_app_data
