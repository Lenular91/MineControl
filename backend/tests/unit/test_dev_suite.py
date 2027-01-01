"""tools/dev/suite.py: a failure is never a success, and only its own dead folders are tidied."""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import psutil
import pytest

SCRIPT = Path(__file__).parents[3] / "tools/dev/suite.py"
Run = Callable[..., int]


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("dev_suite", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


suite = _load()


@pytest.fixture
def temporary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The suite's own temporary folder, away from the real one where a campaign may be running."""
    folder = tmp_path / "temp"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
    return folder


@pytest.fixture
def run(tmp_path: Path, temporary: Path, monkeypatch: pytest.MonkeyPatch) -> Run:
    def go(files: dict[str, str], *args: str) -> int:
        for name, text in files.items():
            (tmp_path / name).write_text(text, "utf-8")
        monkeypatch.setattr(suite, "BACKEND", tmp_path)
        monkeypatch.setattr(sys, "argv", ["suite.py", "--parts", "2", *args])
        return int(suite.main())

    monkeypatch.delenv("PYTEST_ADDOPTS", raising=False)
    return go


GOOD = "def test_one(): pass\ndef test_two(): pass\n"


def test_a_suite_that_passes(run: Run, temporary: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run({"test_a.py": GOOD, "test_b.py": GOOD}) == 0
    assert "'passed': 4" in capsys.readouterr().out
    assert list(temporary.iterdir()) == []


def test_one_process_for_several_files(run: Run, capsys: pytest.CaptureFixture[str]) -> None:
    assert run({"test_a.py": GOOD, "test_b.py": GOOD, "test_c.py": GOOD}, "--parts", "1") == 0
    assert "'passed': 6" in capsys.readouterr().out


@pytest.mark.parametrize("files", [1, 2, 7])
@pytest.mark.parametrize("parts", [1, 2, 3, 10])
def test_every_test_is_in_one_part(files: int, parts: int) -> None:
    tests = {f"test_{k}.py": [f"test_{k}.py::test_{n}" for n in range(k + 1)] for k in range(files)}
    shared = [name for part in suite.share(tests, parts) for name in part]
    asked = [name for one in shared for name in tests.get(one, [one])]  # a whole file, or a test
    assert sorted(asked) == sorted(name for names in tests.values() for name in names)
    assert len(suite.share(tests, parts)) <= parts


def test_the_file_with_the_most_tests_is_cut_whatever_their_cases() -> None:
    """Hundreds of cases last a second; a hundred tests, some of them on a whole server, minutes."""
    cases = [f"test_cases.py::test_{n % 2}" for n in range(600)]
    tests = {"test_cases.py": cases, "test_long.py": [f"test_long.py::test_{n}" for n in range(40)]}
    parts = suite.share(tests, 10)
    assert ["test_cases.py"] in parts
    assert [len(part) for part in parts if part != ["test_cases.py"]] == [10] * 4


@pytest.mark.parametrize("options", ["", "-rN", "--no-summary", "--color=yes", "-rN --tb=no"])
@pytest.mark.parametrize(
    "broken",
    [
        "def test_bad(): assert 0\n",
        "import pytest\n@pytest.fixture\ndef f(): raise OSError\ndef test_bad(f): pass\n",
        "import pytest\n@pytest.fixture\ndef f():\n    yield\n    raise OSError\n"
        "def test_bad(f): pass\n",
    ],
    ids=["failure", "error before", "error after"],
)
def test_a_failure_is_never_a_success(
    run: Run, monkeypatch: pytest.MonkeyPatch, options: str, broken: str
) -> None:
    monkeypatch.setenv("PYTEST_ADDOPTS", options)
    assert run({"test_a.py": GOOD, "test_b.py": broken}) == 1


def test_a_process_that_dies_is_a_failure(run: Run, capsys: pytest.CaptureFixture[str]) -> None:
    assert run({"test_a.py": GOOD, "test_b.py": "import os\ndef test_bad(): os._exit(0)\n"}) == 1
    assert "did NOT run" in capsys.readouterr().out
    assert run({"test_b.py": "import os\ndef test_bad(): os._exit(3)\n"}) == 1


def test_expected_failures_count_as_run(run: Run) -> None:
    expected = "import pytest\n@pytest.mark.xfail\ndef test_x(): assert 0\n"
    assert run({"test_a.py": GOOD, "test_b.py": expected}) == 0


def _left(temporary: Path, name: str = "mc-suite-old", **changes: object) -> Path:
    """What a run that was killed leaves: its process has ended."""
    folder = temporary / name
    (folder / "t0").mkdir(parents=True)
    (folder / "t0/file.txt").write_text("x", "utf-8")
    suite.sign(folder)
    marker = folder / suite.MARKER
    marker.write_text(json.dumps(json.loads(marker.read_text("utf-8")) | changes), "utf-8")
    return folder


def _ended() -> int:
    done = subprocess.Popen([sys.executable, "-c", ""])
    done.wait()
    return done.pid


def test_the_folder_of_a_dead_run_is_removed(temporary: Path) -> None:
    dead = _left(temporary, pid=_ended())
    reused = _left(temporary, "mc-suite-reused", started=1.0)  # its number now belongs to another
    suite.tidy()
    assert not dead.exists() and not reused.exists()


def test_the_folder_of_a_living_run_stays_whatever_its_age(temporary: Path) -> None:
    alive = _left(temporary)  # signed by this very process
    os.utime(alive, (1000, 1000))
    suite.tidy()
    assert (alive / "t0/file.txt").is_file()


def test_a_folder_still_used_by_a_test_process_stays(temporary: Path) -> None:
    """The campaign was killed, one of its pytest still writes there."""
    orphan = _left(temporary, pid=_ended())
    order = [sys.executable, "-c", "input()", "--basetemp", str(orphan / "t0")]
    child = subprocess.Popen(order, stdin=subprocess.PIPE)  # noqa: S603
    try:
        suite.tidy()
        assert (orphan / "t0/file.txt").is_file()
    finally:
        child.communicate(b"\n")
    suite.tidy()
    assert not orphan.exists()


def test_a_process_that_cannot_be_read_counts_as_alive(
    temporary: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(pid: int) -> None:
        raise psutil.AccessDenied(pid)

    folder = _left(temporary)
    monkeypatch.setattr(suite.psutil, "Process", refuse)
    suite.tidy()
    assert folder.exists()


def test_a_folder_of_somebody_else_stays(temporary: Path) -> None:
    dead = _ended()
    unsigned = temporary / "mc-suite-mine"
    unsigned.mkdir()
    (unsigned / "precious.txt").write_text("x", "utf-8")
    os.utime(unsigned, (1000, 1000))
    unreadable = _left(temporary, "mc-suite-unreadable")
    (unreadable / suite.MARKER).write_text("{", "utf-8")
    kept = [
        unsigned,
        unreadable,
        _left(temporary, "mc-suite-other-tool", pid=dead, tool="something else"),
        _left(temporary, "mc-suite-other-computer", pid=dead, computer="elsewhere"),
        _left(temporary, "other-name", pid=dead),
        _left(temporary, "mc-suite-copied", pid=dead, folder="mc-suite-first"),
    ]
    suite.tidy()
    assert all(folder.is_dir() for folder in kept)


def test_what_resists_keeps_its_signature(temporary: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """So that the next run can finish the work."""
    folder = _left(temporary, pid=_ended())
    with monkeypatch.context() as patched:
        patched.setattr(suite.shutil, "rmtree", lambda *_args, **_kwargs: None)
        suite.tidy()
    assert (folder / suite.MARKER).is_file()
    suite.tidy()
    assert not folder.exists()
