"""One MineControl per Windows session, through a named mutex.

The installer looks for the same mutex (Inno Setup ``AppMutex``) to know that
MineControl is running before an update or an uninstall.
"""

import ctypes
from ctypes import wintypes
from types import TracebackType
from typing import Self

MUTEX_NAME = r"Local\MineControl.Tray"
ERROR_ALREADY_EXISTS = 183

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
_kernel32.CreateMutexW.restype = wintypes.HANDLE
_kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
_kernel32.CloseHandle.restype = wintypes.BOOL


class SingleInstance:
    """Holds the session's mutex while MineControl runs."""

    def __init__(self, name: str = MUTEX_NAME) -> None:
        self.name = name
        self.acquired = False
        self._handle: int | None = None

    def acquire(self) -> bool:
        """True if this is the only instance; False if another one holds the mutex."""
        handle = _kernel32.CreateMutexW(None, False, self.name)
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
            _kernel32.CloseHandle(handle)
            return False
        self._handle = handle
        self.acquired = True
        return True

    def release(self) -> None:
        if self._handle is not None:
            _kernel32.CloseHandle(self._handle)
            self._handle = None
        self.acquired = False

    def __enter__(self) -> Self:
        self.acquire()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.release()
