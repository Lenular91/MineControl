"""Files of a server replaced all together or not at all, even across a power cut (ADR 0103).

Everything happens in ``.minecontrol-update``, beside the files, on the same disk:

- ``journal.json``: what is being done, written before it is done;
- ``new/``: the files to put in place, written, read back and flushed to the disk;
- ``old/``: what they replace, moved there and never copied.

The phase of the journal tells what to do after a cut, whenever it came:

- ``preparing``: the server was not touched. ``new`` is thrown away;
- ``replacing``: some names are in place, others not. Each goes back to what it was;
- ``placed``: every file is in place and was read back. They are read once more, since the
  disk may have lost what it had promised: right, the work is finished; if not, undone.

The caller keeps the journal until its own database knows (``close``). Its ``id`` lets it
see that it had already written that.
"""

import contextlib
import hashlib
import json
import os
import shutil
import uuid
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from minecontrol.services.downloads import rename_with_retry
from minecontrol.services.file_browser import locate

WORK = ".minecontrol-update"
_JOURNAL = "journal.json"
_DIGESTS = "files.json"  # in the journal's folder: thousands of them, written once
NOTE = "update.json"  # in the folder of what was replaced: how to come back
_WORKERS = 16  # an antivirus looks at each file once: ten times faster than one by one


class DamagedFilesError(OSError):
    """What was read back is not what was written."""


class Phase(StrEnum):
    PREPARING = "preparing"
    REPLACING = "replacing"
    PLACED = "placed"


@dataclass(frozen=True, slots=True)
class Entry:
    """A file or a folder of the server."""

    name: str
    existed: bool  # before
    kept: bool = True  # False: it is taken away, nothing comes in its place


@dataclass(frozen=True, slots=True)
class Journal:
    id: str
    started_at: str  # ISO 8601
    phase: Phase = Phase.PREPARING
    entries: tuple[Entry, ...] = ()
    info: dict[str, Any] = field(default_factory=dict)  # the caller's own

    def as_json(self) -> dict[str, Any]:
        return asdict(self)

    @staticmethod
    def of(raw: Any) -> "Journal":
        return Journal(
            id=str(uuid.UUID(raw["id"])),
            started_at=datetime.fromisoformat(raw["started_at"]).isoformat(),
            phase=Phase(raw["phase"]),
            entries=tuple(
                Entry(str(e["name"]), bool(e["existed"]), bool(e["kept"])) for e in raw["entries"]
            ),
            info=dict(raw["info"]),
        )


class Outcome(StrEnum):
    FINISHED = "finished"
    UNDONE = "undone"


def _nothing(_step: str) -> None:
    """Told before each change of the disk; the tests cut the power there."""


on_step: Callable[[str], None] = _nothing


# ------------------------------------------------------------------ the disk


def _sync_folder(path: Path) -> None:
    """A new name survives a cut once its folder is flushed. Windows does it by itself."""
    if os.name == "nt":
        return
    handle = os.open(path, os.O_RDONLY)
    try:
        os.fsync(handle)
    finally:
        os.close(handle)


def write_durably(path: Path, data: bytes) -> None:
    """The whole new content or the whole older one, whatever happens."""
    partial = path.with_name(path.name + ".part")
    with partial.open("wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    on_step(f"write {path.name}")
    rename_with_retry(partial, path, replace=True)
    _sync_folder(path.parent)


def _files(root: Path) -> Iterator[Path]:
    for folder, _, names in os.walk(root):
        for name in names:
            yield Path(folder, name)


def _digest(path: Path, *, sync: bool = False) -> str:
    with path.open("rb+" if sync else "rb") as file:
        digest = hashlib.sha256(file.read()).hexdigest()
        if sync:
            os.fsync(file.fileno())
    return digest


def digests(root: Path, names: Iterable[str], *, sync: bool = False) -> dict[str, str]:
    listed = list(names)
    with ThreadPoolExecutor(_WORKERS) as pool:
        found = pool.map(lambda name: _digest(root / name, sync=sync), listed)
        return dict(zip(listed, found, strict=True))


def write_files(root: Path, files: Iterable[tuple[str, bytes]]) -> dict[str, str]:
    """Written in parallel. Answers what they must be when they are read back."""
    folders: set[Path] = set()

    def write(item: tuple[str, bytes]) -> tuple[str, str]:
        name, data = item
        (root / name).write_bytes(data)
        return name, hashlib.sha256(data).hexdigest()

    def prepared() -> Iterator[tuple[str, bytes]]:
        for name, data in files:
            parent = (root / name).parent
            if parent not in folders:
                parent.mkdir(parents=True, exist_ok=True)
                folders.add(parent)
            yield name, data

    with ThreadPoolExecutor(_WORKERS // 2) as pool:
        return dict(pool.map(write, prepared()))


def _remove(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def _discard(path: Path) -> None:
    """Best effort: what is left is thrown away the next time."""
    with contextlib.suppress(OSError):
        _remove(path)


# ------------------------------------------------------------------ the swap


class Swap:
    """One replacement. ``previous``: the folder that keeps what the last one replaced."""

    def __init__(self, directory: Path, journal: Journal, previous: str) -> None:
        self.directory = directory
        self.journal = journal
        self.previous = previous
        self.work = locate(directory, WORK)
        self.new = self.work / "new"

    # -------------------------------------------------------------- steps

    @classmethod
    def begin(
        cls, directory: Path, previous: str, started_at: datetime, info: dict[str, Any]
    ) -> "Swap":
        """The caller made sure that nothing was left to recover."""
        work = locate(directory, WORK)
        if work.exists():
            _remove(work)
        (work / "new").mkdir(parents=True)
        swap = cls(
            directory, Journal(str(uuid.uuid4()), started_at.isoformat(), info=info), previous
        )
        swap._note(swap.journal)
        return swap

    def _note(self, journal: Journal) -> None:
        text = json.dumps(journal.as_json(), ensure_ascii=False)
        write_durably(self.work / _JOURNAL, text.encode("utf-8"))
        self.journal = journal

    def tell(self, **info: Any) -> None:
        """What the caller will need to know after a cut; noted with the next phase."""
        self.journal = replace(self.journal, info={**self.journal.info, **info})

    def seal(self, expected: dict[str, str]) -> int:
        """Every file of ``new`` reads as it was written, and is really on the disk.
        Answers how many there are."""
        names = [path.relative_to(self.new).as_posix() for path in _files(self.new)]
        found = digests(self.new, names, sync=True)
        if any(found.get(name) != digest for name, digest in expected.items()):
            raise DamagedFilesError("a prepared file is not as it was written")
        for folder in {(self.new / name).parent for name in names}:
            _sync_folder(folder)
        write_durably(self.work / _DIGESTS, json.dumps(found).encode("utf-8"))
        return len(found)

    def replace(self, names: Iterable[str], removed: Iterable[str] = ()) -> None:
        """The last of ``names`` comes last. Undone if anything fails."""
        targets = {name: locate(self.directory, name) for name in (*names, *removed)}  # no link
        gone = set(removed)
        entries = tuple(
            Entry(name, target.exists(), name not in gone) for name, target in targets.items()
        )
        self._note(replace(self.journal, phase=Phase.REPLACING, entries=entries))
        try:
            for entry in entries:
                target = targets[entry.name]
                if entry.existed:
                    self._move(target, self.work / "old" / entry.name)
                if entry.kept:
                    self._move(self.new / entry.name, target)
            if not self.in_place():
                raise DamagedFilesError("a file is not the one that was put there")
        except BaseException:
            self.undo()
            raise
        self._note(replace(self.journal, phase=Phase.PLACED))

    def _move(self, source: Path, target: Path) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        on_step(f"move to {target.name}")
        rename_with_retry(source, target)
        _sync_folder(target.parent)
        _sync_folder(source.parent)

    def in_place(self) -> bool:
        """Every file that was put in place reads as it should."""
        try:
            expected = json.loads((self.work / _DIGESTS).read_text("utf-8"))
            return bool(digests(self.directory, expected) == expected)
        except (OSError, ValueError):
            return False

    # -------------------------------------------------------------- ends

    def undo(self) -> None:
        """Each name back to what it was. May itself be cut, and done again."""
        old = self._old()
        for entry in reversed(self.journal.entries):
            target = locate(self.directory, entry.name)
            kept = old / entry.name
            if entry.existed and not kept.exists():
                continue  # never moved, or already back
            if target.exists():
                aside = self.work / "undone" / entry.name
                if aside.exists():
                    _remove(aside)
                self._move(target, aside)
            if entry.existed:
                self._move(kept, target)

    def keep_previous(self) -> None:
        """What was replaced stays in ``previous``, in place of what the last one left."""
        final = locate(self.directory, self.previous)
        old = self.work / "old"
        if self._old() == final:
            return  # done before a cut
        old.mkdir(exist_ok=True)
        text = json.dumps(self.journal.as_json(), ensure_ascii=False)
        write_durably(old / NOTE, text.encode("utf-8"))
        if final.exists():
            on_step("remove the older previous files")
            _remove(final)
        self._move(old, final)

    def _old(self) -> Path:
        """Where the replaced files are: the last step may have been cut."""
        final = locate(self.directory, self.previous)
        note = read_note(final)
        return final if note is not None and note.id == self.journal.id else self.work / "old"

    def close(self) -> None:
        """Nothing is left to do. The journal goes first: without it, the rest is only waste."""
        on_step("remove the journal")
        (self.work / _JOURNAL).unlink(missing_ok=True)
        _sync_folder(self.work)
        _discard(self.work)


def read_note(previous: Path) -> Journal | None:
    """How the files of that folder were replaced; None: it does not say."""
    try:
        return Journal.of(json.loads((previous / NOTE).read_text("utf-8")))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def is_pending(directory: Path) -> bool:
    return (directory / WORK / _JOURNAL).is_file()


def recover(directory: Path, previous: str) -> tuple[Swap, Outcome] | None:
    """Ends what was cut. None: nothing was. The caller then notes it, and closes."""
    work = directory / WORK
    if not is_pending(directory):
        _discard(work)
        return None
    try:
        raw = json.loads((locate(directory, WORK) / _JOURNAL).read_text("utf-8"))
        journal = Journal.of(raw)
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise DamagedFilesError("the journal of the update cannot be read") from exc
    swap = Swap(directory, journal, previous)
    if journal.phase is Phase.PLACED and swap.in_place():
        swap.keep_previous()
        return swap, Outcome.FINISHED
    swap.undo()
    return swap, Outcome.UNDONE
