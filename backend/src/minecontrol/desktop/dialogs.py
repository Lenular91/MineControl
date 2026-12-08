"""Native Windows message boxes: without a console, errors must be seen somewhere."""

import ctypes

MB_OK = 0x0
MB_ICONERROR = 0x10


def show_error(title: str, message: str) -> None:
    ctypes.windll.user32.MessageBoxW(None, message, title, MB_OK | MB_ICONERROR)
