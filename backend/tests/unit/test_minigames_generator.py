"""The generator of the minigames (tools/minigames), without building anything."""

import os
import subprocess
import sys
from pathlib import Path

GENERATOR = Path(__file__).parents[3] / "tools/minigames"

WATCHED = """
import os, sys
done = []
def watch(event, args):
    if event == "open":
        mode, flags = args[1], args[2]
        writes = isinstance(mode, str) and set(mode) & set("wax+")
        if writes or (flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT):
            done.append(f"{event} {args[0]}")
    elif event.split(".")[0] in ("subprocess", "shutil", "tempfile", "socket") or event in (
        "os.mkdir", "os.remove", "os.rename", "os.rmdir", "os.system", "os.startfile", "os.fork",
        "_winapi.CreateProcess",
    ):
        done.append(event)
sys.addaudithook(watch)
import build
assert callable(build.main) and isinstance(build.REVISION, int)
sys.exit("\\n".join(done) or 0)
"""


def test_importing_the_generator_does_nothing() -> None:
    """No file written, no process started, no temporary folder: only « main » builds."""
    done = subprocess.run(  # noqa: S603
        [sys.executable, "-X", "utf8", "-c", WATCHED],
        cwd=GENERATOR,
        env=os.environ | {"PYTHONPATH": str(GENERATOR), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert done.returncode == 0, done.stderr
