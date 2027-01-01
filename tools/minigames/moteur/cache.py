"""The maps that are already drawn, kept from one build to the next. Off unless asked for: ``build.py --cache``.

A map is used again only if nothing that it is made of has changed: what its sheet tells the drawing (``plan.py``), the
text of every module that the drawing can reach, the data files beside them, the versions of Python and of zlib.
Anything else, a doubt included, and it is drawn again. What is kept is the whole result: see ``Map`` (atelier.py).

One file for each map, in a folder that git ignores. A file tells first what it was made of, then the checksum of the
rest; it is written aside, then put in its place at once. A build that stops in the middle, or two builds at the same
time, leave whole files or none. Nothing is kept if a source changed while the map was drawn.
"""

import ast
import hashlib
import io
import json
import os
import pickle
import platform
import sys
import time
import uuid
import zlib
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / ".cache"
FORMAT = 1  # raise it when what is kept changes its shape
ENGINE = ("moteur.atelier",)  # what turns any drawing into what is kept
DATA = {".json", ".txt", ".png", ".ogg"}  # read by the modules of the same folder
OLD = 3600  # seconds: no build takes so long, an unfinished file of that age is a leftover


def path_of(module: str) -> Path | None:
    """The file of one of our modules; None for those of Python."""
    file = ROOT / (module.replace(".", "/") + ".py")
    return file if file.is_file() else None


@cache
def imports(module: str) -> frozenset[str]:
    """Our modules that this one names, at its top or inside a function."""
    found = set()
    for node in ast.walk(ast.parse(path_of(module).read_bytes())):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert not node.level, f"{module}: an import that starts with a dot would escape the cache"
            found |= {node.module, *(f"{node.module}.{alias.name}" for alias in node.names)}
    return frozenset(name for name in found if path_of(name))


@cache
def reached(*modules: str) -> tuple[Path, ...]:
    """The files of these modules, of all those they reach, and the data beside them."""
    seen, left = set(modules), list(modules)
    while left:
        new = imports(left.pop()) - seen
        seen |= new
        left += new
    files = {path_of(name) for name in seen}
    files |= {data for file in files for data in file.parent.iterdir() if data.suffix in DATA}
    return tuple(sorted(files))


def sums(files) -> dict[str, str]:
    """path -> checksum. Line ends do not count in a source: git changes them from one computer to the other."""
    text = lambda file: (
        file.read_bytes().replace(b"\r\n", b"\n") if file.suffix == ".py" else file.read_bytes()
    )
    return {file.relative_to(ROOT).as_posix(): hashlib.sha256(text(file)).hexdigest() for file in files}


class Plain(pickle.Unpickler):
    """Only numbers, texts and boxes of them: a file of the cache can never run anything."""

    def find_class(self, module, name):
        raise pickle.UnpicklingError(f"{module}.{name} has no place in the cache")


# What is kept of a map, and its kind: see « one » (atelier.py)
PARTS = {"told": dict, "count": dict, "top": int, "mark": str, "cells": dict, "laid": (tuple, type(None))}


def opened(body: bytes):
    return Plain(io.BytesIO(zlib.decompress(body))).load()


def laid_well(laid) -> bool:
    """Commands, structures, commands, as « drawn » gives them (structures.py)."""
    match laid:
        case ([*before], [*pieces], [*after]) if pieces and all(isinstance(line, str) for line in before + after):
            return all(map(a_piece, pieces))
    return False


def a_piece(piece) -> bool:
    """Its corner, its file, then the block that tells it is there."""
    match piece:
        case ((int(), int(), int()), bytes(), ((int(), int(), int()), str())):
            return True
    return False


def whole(made) -> bool:
    """Is it a map, with all its parts?"""
    if not isinstance(made, dict) or made.keys() != PARTS.keys():
        return False
    if not all(isinstance(made[part], kind) for part, kind in PARTS.items()):
        return False
    copy = "of" in made["told"] and "level" not in made["told"]  # a room of a duel is laid by the first one
    return made["laid"] is None if copy else laid_well(made["laid"])


class Cache:
    def __init__(self, folder: Path = FOLDER):
        self.folder = folder
        self.start = time.time()
        self.before = {}  # what each map is made of, as it was before the drawings start
        self.kept, self.why = [], {}  # the maps used again; for the others, the reason

    def made_of(self, name: str, job: tuple) -> dict:
        """What a map is made of. job: what draws it, its plan, whether it is for a fight (atelier.py)."""
        draw, plan, fights = job
        files = reached(draw.partition(":")[0], *ENGINE)
        return {
            "format": FORMAT,
            "map": name,
            "draw": draw,
            "fights": fights,
            "plan": {key: repr(plan[key]) for key in sorted(plan)},
            "files": sums(files),
            "python": [platform.python_implementation(), *sys.version_info[:3], sys.platform],
            "zlib": zlib.ZLIB_RUNTIME_VERSION,
        }

    def get(self, name: str, job: tuple):
        """What is kept for this map, or None when it has to be drawn."""
        imports.cache_clear(), reached.cache_clear()
        now = self.before[name] = self.made_of(name, job)
        file = self.folder / f"{name}.carte"
        if not file.exists():
            return self.refuse(name, "never drawn")
        # Anything may be in that file, and go wrong in any way: the only answer is to draw the map again
        try:
            first, body = file.read_bytes().split(b"\n", 1)
            head = json.loads(first)
            then = head["made_of"]
            if then != now:
                return self.refuse(name, changed(then, now))
            made = opened(body) if hashlib.sha256(body).hexdigest() == head["sha256"] else None
        except Exception:
            return self.refuse(name, "file damaged")
        if not whole(made):
            return self.refuse(name, "file damaged")
        self.kept.append(name)
        return made

    def refuse(self, name: str, why: str) -> None:
        self.why[name] = why

    def put(self, name: str, job: tuple, made: dict, read: list[str]) -> bool:
        """Keeps a map that was just drawn, unless one of its sources moved meanwhile. read: our files that it opened."""
        imports.cache_clear(), reached.cache_clear()
        told = self.before[name]
        # by its date too: a source changed, then put back, may have been read in between
        touched = any((ROOT / file).stat().st_mtime > self.start for file in told["files"])
        if touched or self.made_of(name, job) != told:
            self.why[name] += ", and its sources moved during the drawing: not kept"
            return False
        unknown = {Path(file).relative_to(ROOT).as_posix() for file in read} - told["files"].keys()
        if unknown:
            self.why[name] += (
                f", and it reads files that the cache does not follow: {', '.join(unknown)}: not kept"
            )
            return False
        body = zlib.compress(pickle.dumps(made, 5), 1)
        try:
            assert whole(opened(body)), f"{name}: the drawing does not give what the cache keeps (PARTS)"
        except pickle.UnpicklingError as error:
            self.why[name] += (
                f", and its drawing tells something that is not plain values ({error}): not kept"
            )
            return False
        head = json.dumps({"made_of": told, "sha256": hashlib.sha256(body).hexdigest()}).encode()
        part = self.folder / f"{name}.{uuid.uuid4().hex}.part"
        try:
            self.folder.mkdir(exist_ok=True)
            part.write_bytes(head + b"\n" + body)
            os.replace(part, self.folder / f"{name}.carte")
        except OSError:  # another build reads or writes the same one: it says the same thing
            if part.exists():
                part.unlink()
            return False
        return True

    def tidy(self, names) -> None:
        """Takes away the maps that no game has any more, and what an interrupted build left."""
        if not self.folder.is_dir():
            return
        for file in self.folder.iterdir():
            gone = file.suffix == ".carte" and file.stem not in names
            if gone or file.suffix == ".part" and time.time() - file.stat().st_mtime > OLD:
                file.unlink(missing_ok=True)

    def told(self) -> str:
        lines = [f"cache: {len(self.kept)} maps used again, {len(self.why)} drawn"]
        return "\n".join(lines + [f"  {name}: {why}" for name, why in sorted(self.why.items())])


def changed(then: dict, now: dict) -> str:
    """In a few words, why a map is drawn again."""
    out = [key for key in now if key not in ("files", "plan") and then.get(key) != now[key]]
    for key in ("plan", "files"):
        old, new = then.get(key, {}), now[key]
        out += sorted(name for name in old.keys() | new.keys() if old.get(name) != new.get(name))
    return "changed: " + ", ".join(out[:4]) + (f" and {len(out) - 4} more" if len(out) > 4 else "")


def clear(folder: Path = FOLDER) -> int:
    """Empties the cache: only the files that it writes."""
    gone = (
        [file for file in folder.glob("*") if file.suffix in (".carte", ".part")] if folder.is_dir() else []
    )
    for file in gone:
        file.unlink(missing_ok=True)
    return len(gone)
