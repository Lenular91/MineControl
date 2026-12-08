"""« Démarrer avec Windows » (desktop/startup.py), on a throwaway registry key."""

import uuid
import winreg
from pathlib import Path

from minecontrol.desktop.startup import StartupEntry, startup_command


def test_startup_command_quotes_path_with_spaces() -> None:
    command = startup_command(Path(r"C:\Program Files\MineControl\python\pythonw.exe"))
    assert command == (
        r'"C:\Program Files\MineControl\python\pythonw.exe" -m minecontrol.tray --no-browser'
    )


def test_startup_entry_round_trip() -> None:
    # never the real Run key
    entry = StartupEntry(rf"Software\MineControlTests\{uuid.uuid4().hex}", "MineControl")
    try:
        assert entry.is_enabled() is False
        entry.disable()  # absent: no error
        entry.enable("cmd")
        assert entry.is_enabled() is True
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, entry.key_path) as key:
            assert winreg.QueryValueEx(key, "MineControl") == ("cmd", winreg.REG_SZ)
        entry.disable()
        assert entry.is_enabled() is False
    finally:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, entry.key_path)
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, r"Software\MineControlTests")
