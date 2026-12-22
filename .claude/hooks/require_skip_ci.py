"""PreToolUse hook: refuse a git commit or merge without [skip ci].

Each push to main runs the Windows CI, which uses limited Actions minutes.
Start the CI by hand (workflow_dispatch) when it is wanted.
"""

import json
import re
import sys
from pathlib import Path

HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?\n\s*\2(?=\s|\)|$)", re.DOTALL)
GIT = re.compile(
    r"(?:^|[;&|\n({])\s*(?:\w+=\S*\s+)*git(?:\.exe)?"
    r"(?:\s+(?:-[Cc]\s+(?:\"[^\"]*\"|'[^']*'|\S+)|--?[\w-]+(?:=\S+)?))*"
    r"\s+(commit|merge)(?=\s|$)([^;&|\n]*)"
)
# These create no commit with a new message.
HARMLESS = re.compile(r"--(?:no-edit|dry-run|ff-only|abort|continue|quit|help)\b")
MESSAGE_FILE = re.compile(r"(?:\s-F\s*|\s--file[= ]\s*)(\"[^\"]+\"|'[^']+'|[^\s-]\S*)")


def allowed(command: str, cwd: str) -> bool:
    calls = [
        match
        for match in GIT.finditer(HEREDOC.sub(r" \3", command))
        if not HARMLESS.search(match[2])
    ]
    if not calls or "[skip ci]" in command.lower():
        return True
    for call in calls:
        found = MESSAGE_FILE.search(call[2])
        if found is None:
            return False
        try:
            text = Path(cwd, found[1].strip("\"'")).read_text(encoding="utf-8")
        except OSError:
            return False
        if "[skip ci]" not in text.lower():
            return False
    return True


def main() -> int:
    payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    command = payload.get("tool_input", {}).get("command") or ""
    if allowed(command, payload.get("cwd") or "."):
        return 0
    print(
        "Commit refused: add [skip ci] to the subject. A push to main would otherwise "
        "run the Windows CI and use the shared Actions minutes.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
