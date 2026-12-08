"""« Démarrer avec Windows »: a value under the user's Run key, off by default.

The menu's check box shows whether the value is there: nothing else is stored.
"""

import winreg
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "MineControl"


def startup_command(pythonw: Path) -> str:
    """What Windows runs at sign-in: MineControl in the background, no browser."""
    return f'"{pythonw}" -m minecontrol.tray --no-browser'


class StartupEntry:
    """The Run value of the current user (HKEY_CURRENT_USER only)."""

    def __init__(self, key_path: str = RUN_KEY, value_name: str = VALUE_NAME) -> None:
        self.key_path = key_path
        self.value_name = value_name

    def is_enabled(self) -> bool:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.key_path) as key:
                winreg.QueryValueEx(key, self.value_name)
        except FileNotFoundError:
            return False
        return True

    def enable(self, command: str) -> None:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, self.key_path) as key:
            winreg.SetValueEx(key, self.value_name, 0, winreg.REG_SZ, command)

    def disable(self) -> None:
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, self.key_path, 0, winreg.KEY_SET_VALUE
            ) as key:
                winreg.DeleteValue(key, self.value_name)
        except FileNotFoundError:
            pass
