"""PostToolUse hook: format and lint the backend Python file just edited.

Unused imports (F401) are left to the full check before a commit: an import is
often added one edit before the code that uses it.
"""

import json
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "backend"
RUFF = BACKEND / ".venv" / "Scripts" / "ruff.exe"


def main() -> int:
    payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    name = payload.get("tool_input", {}).get("file_path") or ""
    path = Path(name).resolve()
    if path.suffix != ".py" or not path.is_relative_to(BACKEND) or not path.is_file():
        return 0
    if ".venv" in path.parts:
        return 0
    if not RUFF.is_file():
        print("ruff is missing: run `uv sync` in backend/.", file=sys.stderr)
        return 1

    failures = []
    for args in (["check", "--fix", "--quiet", "--ignore", "F401"], ["format", "--quiet"]):
        done = subprocess.run(
            [str(RUFF), *args, str(path)],
            cwd=BACKEND,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        if done.returncode != 0:
            failures.append((done.stdout + done.stderr).strip())
    if failures:
        print("\n".join(failures), file=sys.stderr)
        return 2  # shown to Claude, which fixes the file
    return 0


if __name__ == "__main__":
    sys.exit(main())
