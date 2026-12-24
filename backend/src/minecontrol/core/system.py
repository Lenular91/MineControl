"""What differs between Windows, where MineControl runs behind a window, and Linux,
where it runs as a service on a machine without a screen (ADR 0065)."""

import subprocess
import sys
from pathlib import Path

WINDOWS = sys.platform == "win32"
JAVA_FILE = "java.exe" if WINDOWS else "java"
# Where the packages of the system (apt) put their Java; Windows has no such place.
SYSTEM_JAVA_DIR = None if WINDOWS else Path("/usr/lib/jvm")
# Written by the installers of Forge and NeoForge, one for each kind of system.
LOADER_ARGS_FILE = "win_args.txt" if WINDOWS else "unix_args.txt"

if sys.platform == "win32":
    NO_WINDOW = subprocess.CREATE_NO_WINDOW
    # Out of reach of a Ctrl+C in the backend's console. On Linux, Popen gets
    # start_new_session=True for the same reason (Windows ignores it).
    ISOLATED = subprocess.CREATE_NEW_PROCESS_GROUP | NO_WINDOW
else:
    NO_WINDOW = 0
    ISOLATED = 0
