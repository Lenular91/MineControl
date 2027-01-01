"""The backend tests in ten processes, five at a time: 8 to 12 minutes instead of an hour. Run it in the background.

    backend/.venv/Scripts/python -X utf8 tools/dev/suite.py                every test
    backend/.venv/Scripts/python -X utf8 tools/dev/suite.py minigames      the files whose name holds this word
    backend/.venv/Scripts/python -X utf8 tools/dev/suite.py --slow 15      and the slowest tests

Says what failed, then the total. The code is 0 only when every process of pytest ended well, no failure nor error was counted
and every test ran. Temporary files are deleted at the end, and those of a run that was killed by the next one.
"""

import argparse
import collections
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psutil

BACKEND = Path(__file__).resolve().parents[2] / "backend"
PYTEST = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--color=no"]
TIME = re.compile(r"^\s*([\d.]+)s (?:call|setup|teardown)\s+(\S+)", re.MULTILINE)
COUNT = re.compile(r"(\d+) (passed|failed|skipped|xfailed|xpassed|error)s?\b")
PREFIX, MARKER, TOOL = "mc-suite-", "made-by-suite.json", "MineControl tools/dev/suite.py"


def sign(folder: Path) -> None:
    """Who made this folder: without this file, whole and right, nobody ever deletes it."""
    me = psutil.Process()
    who = {"tool": TOOL, "folder": folder.name, "computer": platform.node(), "pid": me.pid, "started": me.create_time()}
    (folder / MARKER).write_text(json.dumps(who), "utf-8")


def abandoned(folder: Path) -> bool:
    """Made by this script, here, by a run that has ended, and that none of its tests uses any more. When in doubt: no."""
    try:
        if folder.is_symlink() or folder.is_junction() or not folder.is_dir():
            return False
        who = json.loads((folder / MARKER).read_text("utf-8"))
        if (who["tool"], who["folder"], who["computer"]) != (TOOL, folder.name, platform.node()):
            return False
        pid, started = int(who["pid"]), float(who["started"])
    except (OSError, ValueError, KeyError, TypeError):
        return False
    try:
        if abs(psutil.Process(pid).create_time() - started) < 1:
            return False
    except psutil.NoSuchProcess:
        pass
    except psutil.Error:
        return False
    # The run was killed, but its pytest processes may go on: they name the folder in their orders.
    return not any(folder.name in word for p in psutil.process_iter(["cmdline"]) for word in p.info["cmdline"] or [])


def tidy() -> None:
    for folder in Path(tempfile.gettempdir()).glob(PREFIX + "*"):
        if abandoned(folder):
            remove(folder)


def remove(folder: Path) -> None:
    """The signature goes last: if something resists, the next run can try again."""
    def again(action, path, _error):  # Windows keeps read-only files, as those of git
        try:
            if not os.path.islink(path):
                os.chmod(path, stat.S_IWRITE)
            action(path)
        except OSError:
            print(f"left behind: {path}")

    for one in folder.iterdir():
        if one.is_dir() and not one.is_symlink() and not one.is_junction():
            shutil.rmtree(one, onexc=again)
        elif one.name != MARKER:
            try:
                one.unlink()
            except OSError as error:
                again(os.unlink, one, error)
    if [one.name for one in folder.iterdir()] == [MARKER]:
        shutil.rmtree(folder, onexc=again)


def collect(word: str) -> dict[str, list[str]]:
    said = subprocess.run([*PYTEST, "--collect-only"], cwd=BACKEND, capture_output=True, encoding="utf-8", errors="replace")
    tests = collections.defaultdict(list)
    for line in said.stdout.splitlines():
        if "::" in line and not line.startswith("ERROR"):
            file, test = line.strip().split("::", 1)
            file = file.replace("\\", "/")
            tests[file].append(f"{file}::{test.split('[')[0]}")  # the cases of a test stay together
    if said.returncode:
        sys.exit("The tests cannot be read:\n" + said.stdout[-3000:] + said.stderr[-1000:])
    return {file: names for file, names in tests.items() if word in file}


def share(tests: dict[str, list[str]], parts: int) -> list[list[str]]:
    """The biggest file is cut in pieces, the others stay whole: their fixtures are made once.

    A test counts once, whatever its cases: hundreds of them may last a second."""
    if parts == 1:
        return [list(tests)]
    size = {file: len(set(names)) for file, names in tests.items()}
    big = max(tests, key=lambda file: size[file])
    cut = max(1, parts * 2 // 5) if len(tests) > 1 else parts
    whole = list(dict.fromkeys(tests[big]))
    pieces = [whole[k::cut] for k in range(cut)]
    rest: list[list[str]] = [[] for _ in range(parts - cut)]
    weight = [0] * len(rest)
    for file in sorted(tests.keys() - {big}, key=lambda file: -size[file]):
        k = weight.index(min(weight))
        rest[k].append(file)
        weight[k] += size[file]
    return [part for part in pieces + rest if part]


def run(part: list[str], number: int, folder: Path) -> tuple[int, str]:
    wanted = folder / f"{number}.txt"
    wanted.write_text("\n".join(part), "utf-8", newline="\n")
    order = [*PYTEST, "-rfE", "--durations=40", "-o", "tmp_path_retention_policy=failed", "--basetemp", str(folder / f"t{number}")]
    done = subprocess.run(
        [*order, f"@{wanted}"], cwd=BACKEND, capture_output=True, stdin=subprocess.DEVNULL, encoding="utf-8", errors="replace"
    )
    return done.returncode, done.stdout + (done.stderr if done.returncode not in (0, 1) else "")


def count(said: str) -> collections.Counter:
    """The numbers of the last line of pytest: « 1 failed, 3 passed in 0.12s »."""
    ends = re.findall(r"^.*\d .* in [\d.]+s.*$", said, re.MULTILINE)
    return collections.Counter({what: int(many) for many, what in COUNT.findall(ends[-1])} if ends else {})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("word", nargs="?", default="", help="only the files whose name holds it")
    parser.add_argument("--parts", type=int, default=10)
    parser.add_argument("--together", type=int, default=5, help="more than 5 makes some tests run out of time")
    parser.add_argument("--slow", type=int, default=0, help="show that many slow tests")
    args = parser.parse_args()
    if min(args.parts, args.together) < 1:
        parser.error("--parts and --together start at 1")
    os.environ["UV_NO_SYNC"] = "1"
    tests = collect(args.word)
    if not tests:
        sys.exit(f"No test file holds {args.word!r}")
    tidy()
    folder = Path(tempfile.mkdtemp(prefix=PREFIX))
    sign(folder)
    try:
        with ThreadPoolExecutor(args.together) as pool:
            said = list(pool.map(run, *zip(*((p, k) for k, p in enumerate(share(tests, args.parts)))), [folder] * args.parts))
    finally:
        remove(folder)
    everything = "\n".join(text for _, text in said)
    failed = re.findall(r"^(?:FAILED|ERROR) .*", everything, re.MULTILINE)
    print("\n".join(line[:300] for line in failed))
    if args.slow:
        times = sorted(((float(t), name) for t, name in TIME.findall(everything)), reverse=True)
        print("\n".join(f"{t:6.1f} s  {name}" for t, name in times[: args.slow]))
    total = sum((count(text) for _, text in said), collections.Counter())
    for code, text in said:
        # A failure is listed above, unless an option of pytest hides the list: then show its words.
        if code not in (0, 1) or (code and not re.search(r"^(?:FAILED|ERROR) ", text, re.MULTILINE)):
            print(f"{text[-1500:]}\npytest ended with the code {code}")
    asked, seen = sum(map(len, tests.values())), sum(total.values())
    print(f"{dict(total)}, {asked} tests asked" + ("" if seen >= asked else f": {asked - seen} did NOT run"))
    return int(any(code for code, _ in said) or bool(total["failed"] or total["error"] or failed) or seen < asked)


if __name__ == "__main__":
    sys.exit(main())
