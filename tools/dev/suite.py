"""The backend tests in ten processes, five at a time: 8 to 12 minutes instead of an hour. Run it in the background.

    backend/.venv/Scripts/python -X utf8 tools/dev/suite.py                every test
    backend/.venv/Scripts/python -X utf8 tools/dev/suite.py minigames      the files whose name holds this word
    backend/.venv/Scripts/python -X utf8 tools/dev/suite.py --slow 15      and the slowest tests

Says what failed, then the total. The code is 1 if a test failed. Temporary files are deleted at the end.
"""

import argparse
import collections
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "backend"
PYTEST = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
TIME = re.compile(r"^\s*([\d.]+)s (?:call|setup|teardown)\s+(\S+)", re.MULTILINE)


def remove(folder: Path) -> None:
    def again(action, path, _error):  # Windows keeps read-only files, as those of git
        try:
            os.chmod(path, stat.S_IWRITE)
            action(path)
        except OSError:
            print(f"left behind: {path}")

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
    """The biggest file is cut in pieces, the others stay whole: their fixtures are made once."""
    big = max(tests, key=lambda file: len(tests[file]))
    cut = max(1, parts * 2 // 5) if len(tests) > 1 else parts
    whole = list(dict.fromkeys(tests[big]))
    pieces = [whole[k::cut] for k in range(cut)]
    rest: list[list[str]] = [[] for _ in range(parts - cut)]
    weight = [0] * len(rest)
    for file in sorted(tests.keys() - {big}, key=lambda file: -len(tests[file])):
        k = weight.index(min(weight))
        rest[k].append(file)
        weight[k] += len(tests[file])
    return [part for part in pieces + rest if part]


def run(part: list[str], number: int, folder: Path) -> str:
    wanted = folder / f"{number}.txt"
    wanted.write_text("\n".join(part), "utf-8", newline="\n")
    order = [*PYTEST, "--durations=40", "-o", "tmp_path_retention_policy=failed", "--basetemp", str(folder / f"t{number}")]
    done = subprocess.run(
        [*order, f"@{wanted}"], cwd=BACKEND, capture_output=True, stdin=subprocess.DEVNULL, encoding="utf-8", errors="replace"
    )
    return done.stdout + (done.stderr if done.returncode not in (0, 1) else "") + f"\nexit {done.returncode}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("word", nargs="?", default="", help="only the files whose name holds it")
    parser.add_argument("--parts", type=int, default=10)
    parser.add_argument("--together", type=int, default=5, help="more than 5 makes some tests run out of time")
    parser.add_argument("--slow", type=int, default=0, help="show that many slow tests")
    args = parser.parse_args()
    os.environ["UV_NO_SYNC"] = "1"
    tests = collect(args.word)
    if not tests:
        sys.exit(f"No test file holds {args.word!r}")
    for left in Path(tempfile.gettempdir()).glob("mc-suite-*"):  # a run that was killed could not tidy up
        if time.time() - left.stat().st_mtime > 3 * 3600:
            remove(left)
    folder = Path(tempfile.mkdtemp(prefix="mc-suite-"))
    try:
        with ThreadPoolExecutor(args.together) as pool:
            said = list(pool.map(run, *zip(*((p, k) for k, p in enumerate(share(tests, args.parts)))), [folder] * args.parts))
    finally:
        remove(folder)
    everything = "\n".join(said)
    failed = re.findall(r"^(?:FAILED|ERROR) .*", everything, re.MULTILINE)
    print("\n".join(line[:300] for line in failed))
    if args.slow:
        times = sorted(((float(t), name) for t, name in TIME.findall(everything)), reverse=True)
        print("\n".join(f"{t:6.1f} s  {name}" for t, name in times[: args.slow]))
    total = collections.Counter()
    for one in said:
        for count, what in re.findall(r"(\d+) (passed|failed|skipped|errors?)\b", ends[-1] if (ends := re.findall(r"^.* in [\d.]+s.*$", one, re.MULTILINE)) else ""):
            total[what] += int(count)
    asked, seen = sum(map(len, tests.values())), sum(total.values())
    bad = [one for one in said if not re.search(r"exit [01]$", one)]
    for one in bad:
        print(one[-1500:])
    print(f"{dict(total)}, {asked} tests asked" + ("" if seen >= asked else f": {asked - seen} did NOT run"))
    return int(bool(failed or bad or seen < asked))


if __name__ == "__main__":
    sys.exit(main())
