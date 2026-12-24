"""Allowing a server's port in the Windows firewall (ADR 0032).

Windows asks the user (UAC) before ``netsh`` runs as administrator: MineControl
itself never runs elevated. The arguments are fixed; only the rule's name (the
server's, without quotes) and the port (an integer) change. Private networks
only: the box already forwards the port from the Internet.
"""

import ctypes
import sys
from collections.abc import Callable
from ctypes import wintypes

from minecontrol.core.system import WINDOWS
from minecontrol.services.errors import ConflictError, UnavailableError

NETSH = "netsh"
WAIT_MILLISECONDS = 30_000
ERROR_CANCELLED = 1223  # the user said no to UAC
SEE_MASK_NOCLOSEPROCESS = 0x00000040
SW_HIDE = 0


class FirewallError(ConflictError):
    pass


AllowPort = Callable[[str, int], None]


def rule_arguments(name: str, port: int) -> str:
    if not 1 <= port <= 65535:
        raise ValueError(f"Invalid port: {port}")
    clean = "".join(ch for ch in name if ch not in '"\r\n')[:64]
    return (
        f'advfirewall firewall add rule name="MineControl - {clean}" dir=in action=allow '
        f"protocol=TCP localport={port} profile=private"
    )


class _ShellExecuteInfo(ctypes.Structure):
    _fields_ = (
        ("cbSize", wintypes.DWORD),
        ("fMask", ctypes.c_ulong),
        ("hwnd", wintypes.HWND),
        ("lpVerb", wintypes.LPCWSTR),
        ("lpFile", wintypes.LPCWSTR),
        ("lpParameters", wintypes.LPCWSTR),
        ("lpDirectory", wintypes.LPCWSTR),
        ("nShow", ctypes.c_int),
        ("hInstApp", wintypes.HINSTANCE),
        ("lpIDList", ctypes.c_void_p),
        ("lpClass", wintypes.LPCWSTR),
        ("hkeyClass", wintypes.HKEY),
        ("dwHotKey", wintypes.DWORD),
        ("hIconOrMonitor", wintypes.HANDLE),
        ("hProcess", wintypes.HANDLE),
    )


def run_elevated(executable: str, arguments: str) -> int:  # pragma: no cover - Windows UAC
    """Run as administrator after the UAC prompt; the exit code, or ``ERROR_CANCELLED``."""
    if sys.platform != "win32":
        raise OSError("Windows only")
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    info = _ShellExecuteInfo()
    info.cbSize = ctypes.sizeof(info)
    info.fMask = SEE_MASK_NOCLOSEPROCESS
    info.lpVerb = "runas"
    info.lpFile = executable
    info.lpParameters = arguments
    info.nShow = SW_HIDE
    if not shell32.ShellExecuteExW(ctypes.byref(info)):
        return ctypes.get_last_error() or ERROR_CANCELLED
    try:
        kernel32.WaitForSingleObject(info.hProcess, WAIT_MILLISECONDS)
        code = wintypes.DWORD()
        if not kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(code)):
            return -1
        return int(code.value)
    finally:
        kernel32.CloseHandle(info.hProcess)


def allow_port(name: str, port: int, run: Callable[[str, str], int] = run_elevated) -> None:
    if not WINDOWS and run is run_elevated:
        raise UnavailableError(
            "firewall_not_managed", "MineControl ne modifie pas le pare-feu de cette machine."
        )
    try:
        code = run(NETSH, rule_arguments(name, port))
    except OSError as exc:
        raise UnavailableError(
            "firewall_failed", "Le pare-feu Windows n'a pas pu être modifié."
        ) from exc
    if code == ERROR_CANCELLED:
        raise FirewallError("firewall_cancelled", "Autorisation refusée dans Windows.")
    if code != 0:
        raise UnavailableError(
            "firewall_failed", f"Le pare-feu Windows a refusé la règle (code {code})."
        )
