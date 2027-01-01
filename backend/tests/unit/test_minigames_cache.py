"""The cache of the maps (tools/minigames/moteur/cache.py): a doubt, and the map is drawn again."""

import hashlib
import importlib.util
import json
import os
import pickle
import subprocess
import sys
import threading
import time
import zlib
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

GENERATOR = Path(__file__).parents[3] / "tools/minigames"
MAP: dict[str, Any] = {
    "told": {"id": "one", "beds": [(1, 2, 3)]},
    "count": {"stone": 1},
    "top": 64,
    "mark": "",
    "cells": {(0, 64, 0): "stone"},
    "laid": (["say a"], [((0, 64, 0), b"nbt", ((0, 64, 0), "stone"))], ["say b"]),
}
CORNER, TOLD = (0, 64, 0), ((0, 64, 0), "stone")
SOURCES = {
    "moteur/atelier.py": "from outils import blocs\n",
    "outils/blocs.py": "FULL = 1\n",
    "outils/arbre.py": "TALL = 5\n",
    "jeux/one/carte.py": (
        "from outils.arbre import TALL\ndef draw(g):\n    from jeux.one import detail\n"
    ),
    "jeux/one/detail.py": "HIGH = 2\n",
    "jeux/one/places.json": "[1, 2]",
    "jeux/one/regles.py": "from jeux.one import carte\n",
    "jeux/two/carte.py": "def draw(g):\n    return {}\n",
}
JOBS: dict[str, tuple[str, dict[str, Any], bool]] = {
    "one": ("jeux.one.carte:draw", {"id": "one", "x": 300, "map": "Glacier"}, True),
    "two": ("jeux.two.carte:draw", {"id": "two", "x": 600}, False),
}


@pytest.fixture
def cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """The module, in front of a small generator: two games, a tool for one, the engine for both."""
    spec = importlib.util.spec_from_file_location("hanami_cache", GENERATOR / "moteur/cache.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name, text in SOURCES.items():
        _write(tmp_path / name, text)
    monkeypatch.setattr(module, "ROOT", tmp_path)
    return module


def _write(file: Path, text: str) -> None:
    """A source as it was saved a minute ago: what moves during a build is another test."""
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text, encoding="utf-8", newline="")
    os.utime(file, (time.time() - 60,) * 2)


def _build(cache: ModuleType, jobs: dict[str, Any] = JOBS) -> Any:
    """A build as atelier.py does it: asks for each map, then keeps those it had to draw."""
    kept = cache.Cache(cache.ROOT / ".cache")
    made = {name: kept.get(name, job) for name, job in jobs.items()}
    for name, job in jobs.items():
        if made[name] is None:
            assert kept.put(name, job, MAP, []), kept.why[name]
        else:
            assert made[name] == MAP
    return kept


def test_a_map_comes_back_whole(cache: ModuleType) -> None:
    assert _build(cache).kept == []
    again = _build(cache)
    assert again.kept == ["one", "two"] and not again.why


@pytest.mark.parametrize(
    ("file", "redrawn"),
    [
        ("jeux/one/carte.py", ["one"]),  # the map itself
        ("jeux/one/detail.py", ["one"]),  # what it loads while it draws
        ("jeux/one/places.json", ["one"]),  # a datum
        ("outils/arbre.py", ["one"]),  # a tool that only one map uses
        ("outils/blocs.py", ["one", "two"]),  # a tool of every map
        ("moteur/atelier.py", ["one", "two"]),  # the engine
        ("jeux/one/regles.py", []),  # the rules draw nothing
    ],
)
def test_only_the_maps_concerned_are_drawn_again(
    cache: ModuleType, file: str, redrawn: list[str]
) -> None:
    _build(cache)
    _write(cache.ROOT / file, SOURCES[file] + " ")
    second = _build(cache)
    assert sorted(second.why) == redrawn
    assert all(file in why for why in second.why.values())
    assert _build(cache).why == {}, "what was drawn again is kept in its turn"


def test_a_new_datum_and_a_new_import_count_too(cache: ModuleType) -> None:
    _build(cache)
    _write(cache.ROOT / "jeux/two/places.txt", "x")
    assert list(_build(cache).why) == ["two"]
    _write(cache.ROOT / "jeux/two/carte.py", "import outils.arbre\n")
    _build(cache)
    _write(cache.ROOT / "outils/arbre.py", "TALL = 6\n")
    assert sorted(_build(cache).why) == ["one", "two"]


def test_the_plan_the_drawing_and_the_computer_count(
    cache: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    _build(cache)
    draw, plan, fights = JOBS["one"]
    for job in (
        (draw, {**plan, "x": 301}, fights),
        (draw, {**plan, "glass": "red"}, fights),
        (draw + "s", plan, fights),
        (draw, plan, False),
    ):
        assert cache.Cache(cache.ROOT / ".cache").get("one", job) is None
    monkeypatch.setattr(zlib, "ZLIB_RUNTIME_VERSION", "0.0")
    assert cache.Cache(cache.ROOT / ".cache").get("one", JOBS["one"]) is None


def test_line_ends_change_nothing(cache: ModuleType) -> None:
    """Git writes them one way or the other: see core.autocrlf."""
    _build(cache)
    for name in SOURCES:
        if name.endswith(".py"):
            _write(cache.ROOT / name, SOURCES[name].replace("\n", "\r\n"))
    assert _build(cache).why == {}


def _flipped(data: bytes) -> bytes:
    return data[:-20] + bytes([data[-20] ^ 1]) + data[-19:]


@pytest.mark.parametrize(
    "damage",
    [
        lambda data: b"",
        lambda data: data[: len(data) // 2],
        lambda data: data[:-1],
        lambda data: data + b"x",
        _flipped,
        lambda data: b"{}\n" + data.split(b"\n", 1)[1],
        lambda data: b"[1]\n" + data.split(b"\n", 1)[1],
        lambda data: b"\xff\xfe\n" + data,
        lambda data: data.split(b"\n", 1)[0] + b"\n",
    ],
    ids=["empty", "half", "cut", "longer", "flipped", "no head", "list", "not text", "no body"],
)
def test_a_damaged_file_is_refused(cache: ModuleType, damage: Any) -> None:
    _build(cache)
    file = cache.ROOT / ".cache/one.carte"
    file.write_bytes(damage(file.read_bytes()))
    second = _build(cache)
    assert second.why == {"one": "file damaged"} and second.kept == ["two"]
    assert _build(cache).why == {}, "a good one took its place"


def _head(**changes: Any) -> Any:
    """A change of the first line of a file: it stays valid JSON."""

    def damage(data: bytes) -> bytes:
        first, body = data.split(b"\n", 1)
        head = json.loads(first)
        for where, value in changes.items():
            *way, last = where.split("__")
            inner = head
            for step in way:
                inner = inner[step]
            inner[last] = value
        return json.dumps(head).encode() + b"\n" + body

    return damage


WRONG = [None, [], ["x"], "x", 1, True, {}, {"x": None}]


@pytest.mark.parametrize("value", WRONG, ids=repr)
@pytest.mark.parametrize(
    "where", ["made_of", "made_of__files", "made_of__plan", "made_of__map", "sha256"]
)
def test_a_head_that_is_json_but_says_nonsense_is_refused(
    cache: ModuleType, where: str, value: object
) -> None:
    _build(cache)
    file = cache.ROOT / ".cache/one.carte"
    file.write_bytes(_head(**{where: value})(file.read_bytes()))
    second = _build(cache)
    assert list(second.why) == ["one"] and second.kept == ["two"]
    assert _build(cache).why == {}


def _signed(body: bytes) -> Any:
    """Another content, with the checksum that goes with it."""
    return lambda data: _head(sha256=hashlib.sha256(body).hexdigest())(
        data.split(b"\n", 1)[0] + b"\n" + body
    )


@pytest.mark.parametrize(
    "damage",
    [
        lambda data: b"[" * 200_000 + b"\n",
        lambda data: b"null\n",
        _signed(b""),
        _signed(b"not compressed"),
        _signed(zlib.compress(b"")),
        _signed(zlib.compress(b"not a pickle")),
        _signed(zlib.compress(b"0.")),
        _signed(zlib.compress(pickle.dumps(None))),
        _signed(zlib.compress(pickle.dumps({"told": {}}))),
        _signed(zlib.compress(pickle.dumps({**MAP, "told": None}))),
    ],
    ids=["deep", "null", "empty", "raw", "zero", "text", "stack", "none", "parts", "told"],
)
def test_a_content_that_is_no_map_is_refused(cache: ModuleType, damage: Any) -> None:
    _build(cache)
    file = cache.ROOT / ".cache/one.carte"
    file.write_bytes(damage(file.read_bytes()))
    second = _build(cache)
    assert second.why == {"one": "file damaged"} and second.kept == ["two"]
    assert _build(cache).why == {}


@pytest.mark.parametrize(
    "laid",
    [
        None,  # only a room that the first one lays has nothing of its own
        (),
        ([], []),
        ([], [], []),
        ("", "", ""),
        ([1], MAP["laid"][1], []),
        ([], MAP["laid"][1], [None]),
        ([], [None], []),
        ([], [(CORNER, b"nbt")], []),
        ([], [(CORNER, "nbt", TOLD)], []),
        ([], [((0, 64), b"nbt", TOLD)], []),
        ([], [(CORNER, b"nbt", (CORNER, None))], []),
        ([], [*MAP["laid"][1], ()], []),
    ],
    ids=repr,
)
def test_a_map_that_could_not_be_laid_is_refused(cache: ModuleType, laid: object) -> None:
    _build(cache)
    file = cache.ROOT / ".cache/one.carte"
    wrong = _signed(zlib.compress(pickle.dumps({**MAP, "laid": laid})))
    file.write_bytes(wrong(file.read_bytes()))
    assert _build(cache).why == {"one": "file damaged"}
    assert _build(cache).why == {}


def test_a_room_that_the_first_one_lays_has_nothing_to_lay(cache: ModuleType) -> None:
    room = {**MAP, "told": {"id": "one_s2", "of": "one"}}
    assert cache.whole({**room, "laid": None}) and not cache.whole(room)
    assert cache.whole({**room, "told": {**room["told"], "level": 2}})  # another map lays its own


def test_the_file_of_another_map_is_refused(cache: ModuleType) -> None:
    _build(cache)
    (cache.ROOT / ".cache/two.carte").replace(cache.ROOT / ".cache/one.carte")
    assert "one" in _build(cache).why


class Evil:
    def __reduce__(self) -> Any:
        return os.getcwd, ()


def test_the_cache_never_runs_nor_keeps_an_object(cache: ModuleType) -> None:
    _build(cache)
    evil = pickle.dumps(Evil())
    file = cache.ROOT / ".cache/one.carte"
    head = json.loads(file.read_bytes().split(b"\n", 1)[0])
    body = zlib.compress(evil)
    head["sha256"] = hashlib.sha256(body).hexdigest()
    file.write_bytes(json.dumps(head).encode() + b"\n" + body)
    kept = cache.Cache(cache.ROOT / ".cache")
    assert kept.get("one", JOBS["one"]) is None
    assert not kept.put("one", JOBS["one"], {"told": Evil()}, [])


@pytest.mark.parametrize("back", [False, True])
def test_a_source_that_moves_during_the_drawing_is_not_trusted(
    cache: ModuleType, back: bool
) -> None:
    """Even put back as it was: the drawing may have read it in between."""
    kept = cache.Cache(cache.ROOT / ".cache")
    kept.start -= 30
    assert kept.get("one", JOBS["one"]) is None
    file = cache.ROOT / "outils/arbre.py"
    file.write_text(SOURCES["outils/arbre.py"] if back else "TALL = 9\n", encoding="utf-8")
    assert not kept.put("one", JOBS["one"], MAP, [])
    assert "not kept" in kept.why["one"] and not (cache.ROOT / ".cache").exists()


def test_a_drawing_that_reads_an_unknown_file_is_not_kept(cache: ModuleType) -> None:
    kept = cache.Cache(cache.ROOT / ".cache")
    kept.get("two", JOBS["two"])
    known, other = cache.ROOT / "outils/blocs.py", cache.ROOT / "outils/arbre.py"
    assert not kept.put("two", JOBS["two"], MAP, [str(known), str(other)])
    assert "outils/arbre.py" in kept.why["two"]
    assert kept.put("two", JOBS["two"], MAP, [str(known)])


def test_an_interrupted_build_leaves_nothing_that_is_read(
    cache: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Killed while it writes: the unfinished file has another name, the old one stays whole."""
    _build(cache)
    draw, plan, fights = JOBS["one"]
    moved = (draw, {**plan, "x": 1}, fights)
    kept = cache.Cache(cache.ROOT / ".cache")
    kept.get("one", moved)

    def killed(*_: object) -> None:
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", killed)
        with pytest.raises(KeyboardInterrupt):
            kept.put("one", moved, {**MAP, "top": 65}, [])
    folder = cache.ROOT / ".cache"
    [part] = folder.glob("*.part")
    assert _build(cache).why == {}
    kept.tidy(["one", "two"])
    assert part.exists(), "maybe of a build that is still running"
    os.utime(part, (1, 1))
    kept.tidy(["one", "two"])
    assert sorted(file.name for file in folder.iterdir()) == ["one.carte", "two.carte"]


def test_old_maps_go_and_nothing_else(cache: ModuleType) -> None:
    kept = _build(cache)
    mine = cache.ROOT / ".cache/notes.md"
    mine.write_text("not of the cache")
    kept.tidy(["one"])
    assert sorted(file.name for file in mine.parent.iterdir()) == ["notes.md", "one.carte"]
    assert cache.clear(mine.parent) == 1
    assert [file.name for file in mine.parent.iterdir()] == ["notes.md"]
    assert cache.clear(cache.ROOT / "nowhere") == 0


def test_builds_at_the_same_time_read_whole_maps_or_none(cache: ModuleType) -> None:
    big = {**MAP, "cells": {(n, 0, 0): "stone" for n in range(5000)}}
    folder = cache.ROOT / ".cache"
    wrong: list[object] = []

    def build() -> None:
        try:
            for _ in range(25):
                kept = cache.Cache(folder)
                made = kept.get("one", JOBS["one"])
                if made not in (None, big):
                    wrong.append(made)
                kept.put("one", JOBS["one"], big, [])
        except Exception as error:
            wrong.append(error)

    builds = [threading.Thread(target=build) for _ in range(4)]
    for one in builds:
        one.start()
    for one in builds:
        one.join()
    assert not wrong
    assert cache.Cache(folder).get("one", JOBS["one"]) == big
    assert not list(folder.glob("*.part"))


REAL = """
import sys
from pathlib import Path
from jeux.liste import ALL, GAMES_IN_ORDER
from moteur import cache
from moteur.plan import found
for draw in sorted({g["draw"] for g in ALL}):
    for name in [name for name in sys.modules if cache.path_of(name)]:
        del sys.modules[name]
    import moteur.atelier
    from moteur.plan import found
    assert callable(found(draw)), draw
    ours = [name for name in sys.modules if cache.path_of(name)]
    loaded = {Path(sys.modules[name].__file__).resolve() for name in ours}
    files = set(cache.reached(draw.partition(":")[0], *cache.ENGINE))
    assert loaded <= files, (draw, loaded - files)
    rules = {str(file) for file in files if file.name == "regles.py"}
    assert not rules, f"{draw}: a change of rules would draw its map again: {rules}"
folders = {file.parent.name for file in (cache.ROOT / "jeux").glob("*/fiche.py")}
assert folders == set(GAMES_IN_ORDER), folders ^ set(GAMES_IN_ORDER)
"""


def test_the_real_maps_depend_on_their_drawing_and_never_on_the_rules() -> None:
    """Every module that a drawing really loads is followed, and every folder is in the list."""
    done = subprocess.run(  # noqa: S603
        [sys.executable, "-X", "utf8", "-c", REAL],
        cwd=GENERATOR,
        env=os.environ | {"PYTHONPATH": str(GENERATOR), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert done.returncode == 0, done.stderr
