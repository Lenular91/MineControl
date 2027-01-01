"""Files replaced together or not at all, whenever the power goes (ADR 0103)."""

import json
import os
import shutil
import subprocess
import sys
import textwrap
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pytest

from minecontrol.services import file_swap
from minecontrol.services.downloads import rename_with_retry
from minecontrol.services.errors import ServiceError
from minecontrol.services.file_swap import (
    WORK,
    DamagedFilesError,
    Outcome,
    Swap,
    is_pending,
    read_note,
    recover,
    write_files,
)
from support.links import link

NOW = datetime(2026, 12, 31, 20, 0, tzinfo=UTC)
PREVIOUS = "minigames-previous"
OLD = {
    "server.properties": "motd=old",
    "plugins/a.yml": "a old",
    "plugins/old.jar": "jar",
    "world/pack/f/one": "1 old",
    "world/pack/f/gone": "only before",
    "world/level.dat": "the world",
    "ops.json": "[]",
}
NEW = {
    "server.properties": "motd=new",
    "plugins/a.yml": "a new",
    "plugins/b/c.yml": "c new",
    "world/pack/f/one": "1 new",
    "world/pack/f/two": "2 new",
}
NAMES = ["plugins/a.yml", "plugins/b/c.yml", "server.properties", "world/pack"]
AFTER = {
    **{k: v for k, v in OLD.items() if k not in ("plugins/old.jar", "world/pack/f/gone")},
    **NEW,
}


def _server(path: Path) -> Path:
    for name, text in OLD.items():
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        (path / name).write_text(text)
    return path


def _state(path: Path) -> dict[str, str]:
    """The files of the server, without those that the update keeps aside."""
    return {
        file.relative_to(path).as_posix(): file.read_text()
        for file in path.rglob("*")
        if file.is_file() and file.relative_to(path).parts[0] not in (WORK, PREVIOUS)
    }


def _update(directory: Path) -> Swap:
    swap = Swap.begin(directory, PREVIOUS, NOW, {"from": 1, "to": 2})
    swap.seal(write_files(swap.new, [(name, text.encode()) for name, text in NEW.items()]))
    swap.replace(NAMES, removed=["plugins/old.jar"])
    swap.keep_previous()
    return swap


def _cuts(
    monkeypatch: pytest.MonkeyPatch, directory: Path, where: Path, work: Callable[[], object]
) -> list[tuple[str, Path]]:
    """Does the work, and keeps what the disk held before each of its steps."""
    kept: list[tuple[str, Path]] = []

    def step(name: str) -> None:
        copy = where / str(len(kept))
        shutil.copytree(directory, copy)
        kept.append((name, copy))

    monkeypatch.setattr(file_swap, "on_step", step)
    try:
        work()
    finally:
        monkeypatch.setattr(file_swap, "on_step", lambda _step: None)
    return kept


def _recovered(directory: Path) -> Outcome | None:
    done = recover(directory, PREVIOUS)
    if done is None:
        return None
    done[0].close()
    return done[1]


def test_everything_is_replaced_and_the_older_files_are_kept(tmp_path: Path) -> None:
    swap = _update(_server(tmp_path))
    assert is_pending(tmp_path)
    swap.close()
    assert not is_pending(tmp_path)
    assert not (tmp_path / WORK).exists()
    assert _state(tmp_path) == AFTER
    assert (tmp_path / PREVIOUS / "world/pack/f/gone").read_text() == "only before"
    assert (tmp_path / PREVIOUS / "plugins/old.jar").read_text() == "jar"
    note = read_note(tmp_path / PREVIOUS)
    assert note is not None
    assert note.info == {"from": 1, "to": 2}
    assert [(e.name, e.existed, e.kept) for e in note.entries] == [
        ("plugins/a.yml", True, True),
        ("plugins/b/c.yml", False, True),
        ("server.properties", True, True),
        ("world/pack", True, True),
        ("plugins/old.jar", True, False),
    ]


def test_a_cut_at_any_moment_leaves_the_old_server_or_the_new_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = _server(tmp_path / "server")
    cuts = _cuts(monkeypatch, directory, tmp_path / "cuts", lambda: _update(directory).close())
    assert len(cuts) >= 12
    seen = set()
    for step, copy in cuts:
        # The recovery may be cut too, at any of its own steps
        outcome: list[Outcome | None] = []
        again = _cuts(
            monkeypatch,
            copy,
            copy.with_name(copy.name + "bis"),
            lambda copy=copy, outcome=outcome: outcome.append(_recovered(copy)),  # type: ignore[misc]
        )
        state = _state(copy)
        assert state == (AFTER if outcome == [Outcome.FINISHED] else OLD), step
        assert not (copy / WORK).exists(), step
        seen.add(outcome[0])
        for inner, second in again:
            _recovered(second)
            assert _state(second) == state, (step, inner)
            assert _recovered(second) is None
    assert seen == {None, Outcome.UNDONE, Outcome.FINISHED}


@pytest.mark.parametrize("name", ["world/pack/f/two", "server.properties"])
def test_files_that_the_disk_lost_are_noticed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """After a cut, a file may have its size and only zeros inside."""
    directory = _server(tmp_path / "server")
    swap = _update(directory)
    (directory / name).write_bytes(b"\0" * len(NEW[name]))
    assert swap.journal.phase is file_swap.Phase.PLACED
    assert _recovered(directory) is Outcome.UNDONE
    assert _state(directory) == OLD


def test_a_prepared_file_that_is_damaged_never_reaches_the_server(tmp_path: Path) -> None:
    directory = _server(tmp_path)
    swap = Swap.begin(directory, PREVIOUS, NOW, {})
    expected = write_files(swap.new, [("plugins/a.yml", b"a new")])
    (swap.new / "plugins/a.yml").write_bytes(b"a n\0\0")
    with pytest.raises(DamagedFilesError):
        swap.seal(expected)
    assert _state(directory) == OLD


def test_a_file_that_cannot_be_moved_undoes_everything(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = _server(tmp_path)
    rename = rename_with_retry

    def fail(source: Path, target: Path, *, replace: bool = False) -> None:
        if target == directory / "world/pack" and "new" in source.parts:
            raise PermissionError("in use")
        rename(source, target, replace=replace)

    monkeypatch.setattr(file_swap, "rename_with_retry", fail)
    with pytest.raises(PermissionError):
        _update(directory)
    assert _state(directory) == OLD


def test_a_link_is_never_followed(tmp_path: Path) -> None:
    directory, outside = _server(tmp_path / "server"), tmp_path / "outside"
    outside.mkdir()
    shutil.rmtree(directory / "plugins")
    link(outside, directory / "plugins")
    with pytest.raises(ServiceError):
        _update(directory)
    assert list(outside.iterdir()) == []


def test_an_unreadable_journal_is_not_guessed(tmp_path: Path) -> None:
    directory = _server(tmp_path)
    _update(directory)
    (directory / WORK / "journal.json").write_text("{")
    with pytest.raises(DamagedFilesError):
        recover(directory, PREVIOUS)
    assert is_pending(directory)


def test_a_program_that_is_killed_is_recovered(tmp_path: Path) -> None:
    """The same with a real process that stops at once, without a single « finally »."""
    program = textwrap.dedent(
        """
        import os, sys
        from pathlib import Path
        sys.path[:0] = [os.environ["TESTS"], str(Path(os.environ["TESTS"]).parent)]
        import test_file_swap as tests
        from minecontrol.services import file_swap
        left = [int(sys.argv[2])]
        def step(name):
            left[0] -= 1
            if left[0] < 0:
                os._exit(9)
        file_swap.on_step = step
        tests._update(Path(sys.argv[1])).close()
        """
    )
    environment = {**os.environ, "TESTS": str(Path(__file__).parent)}
    for steps in (0, 3, 6, 9, 12, 99):
        directory = _server(tmp_path / str(steps))
        done = subprocess.run(  # noqa: S603 - this very Python
            [sys.executable, "-c", program, str(directory), str(steps)],
            env=environment,
            check=False,
            capture_output=True,
        )
        assert done.returncode == (0 if steps == 99 else 9), done.stderr.decode()
        outcome = _recovered(directory)
        finished = steps == 99 or outcome is Outcome.FINISHED
        assert _state(directory) == (AFTER if finished else OLD)


def test_the_journal_says_what_is_being_done(tmp_path: Path) -> None:
    directory = _server(tmp_path)
    _update(directory)
    raw = json.loads((directory / WORK / "journal.json").read_text("utf-8"))
    assert (raw["phase"], raw["info"], raw["started_at"]) == (
        "placed",
        {"from": 1, "to": 2},
        NOW.isoformat(),
    )
