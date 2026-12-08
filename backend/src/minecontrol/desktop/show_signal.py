"""« Show yourself »: a second launch wakes the running MineControl (ADR 0030).

A named Windows event, local to the session: no network, no API route.
"""

import ctypes
import threading
from collections.abc import Callable
from ctypes import wintypes

SHOW_EVENT_NAME = r"Local\MineControl.Show"
EVENT_MODIFY_STATE = 0x0002
WAIT_OBJECT_0 = 0
POLL_MS = 500

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateEventW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR)
_kernel32.CreateEventW.restype = wintypes.HANDLE
_kernel32.OpenEventW.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR)
_kernel32.OpenEventW.restype = wintypes.HANDLE
_kernel32.SetEvent.argtypes = (wintypes.HANDLE,)
_kernel32.SetEvent.restype = wintypes.BOOL
_kernel32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
_kernel32.WaitForSingleObject.restype = wintypes.DWORD
_kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
_kernel32.CloseHandle.restype = wintypes.BOOL


class ShowSignal:
    def __init__(self, name: str = SHOW_EVENT_NAME) -> None:
        self.name = name
        self._handle: int | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def notify(self) -> bool:
        """Wake the running instance; False if none is listening."""
        handle = _kernel32.OpenEventW(EVENT_MODIFY_STATE, False, self.name)
        if not handle:
            return False
        try:
            return bool(_kernel32.SetEvent(handle))
        finally:
            _kernel32.CloseHandle(handle)

    def listen(self, callback: Callable[[], None]) -> None:
        """Call ``callback`` (from a daemon thread) each time another launch notifies."""
        handle = _kernel32.CreateEventW(None, False, False, self.name)  # auto-reset
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        self._handle = handle

        def wait() -> None:
            while not self._stop.is_set():
                if _kernel32.WaitForSingleObject(handle, POLL_MS) == WAIT_OBJECT_0:
                    callback()

        self._thread = threading.Thread(target=wait, name="minecontrol-show", daemon=True)
        self._thread.start()

    def close(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(2 * POLL_MS / 1000)
            self._thread = None
        if self._handle is not None:
            _kernel32.CloseHandle(self._handle)
            self._handle = None
