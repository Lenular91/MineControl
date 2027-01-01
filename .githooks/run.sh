# The Python of the backend when it is there, else the one of the computer.
cd "$(git rev-parse --show-toplevel)" || exit 1
for python in backend/.venv/Scripts/python.exe backend/.venv/bin/python python python3; do
  command -v "$python" >/dev/null 2>&1 && exec "$python" -X utf8 .githooks/check_commit.py "$@"
done
echo "Commit refused: no Python found for .githooks/check_commit.py" >&2
exit 1
