"""The generator of the minigames (tools/minigames), without building anything."""

import ast
import os
import subprocess
import sys
from pathlib import Path

GENERATOR = Path(__file__).parents[3] / "tools/minigames"

WATCHED = """
import os, sys
done = []
def watch(event, args):
    if event == "open":
        mode, flags = args[1], args[2]
        writes = isinstance(mode, str) and set(mode) & set("wax+")
        if writes or (flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT):
            done.append(f"{event} {args[0]}")
    elif event.split(".")[0] in ("subprocess", "shutil", "tempfile", "socket") or event in (
        "os.mkdir", "os.remove", "os.rename", "os.rmdir", "os.system", "os.startfile", "os.fork",
        "_winapi.CreateProcess",
    ):
        done.append(event)
sys.addaudithook(watch)
import build
assert callable(build.main) and isinstance(build.REVISION, int)
sys.exit("\\n".join(done) or 0)
"""


def test_importing_the_generator_does_nothing() -> None:
    """No file written, no process started, no temporary folder: only « main » builds."""
    done = subprocess.run(  # noqa: S603
        [sys.executable, "-X", "utf8", "-c", WATCHED],
        cwd=GENERATOR,
        env=os.environ | {"PYTHONPATH": str(GENERATOR), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert done.returncode == 0, done.stderr


def _ours() -> dict[str, set[str]]:
    """module -> the modules of the generator that it imports, at its top or inside a function."""
    files = {
        ".".join(file.relative_to(GENERATOR).with_suffix("").parts): file
        for file in GENERATOR.rglob("*.py")
    }
    found: dict[str, set[str]] = {}
    for name, file in files.items():
        found[name] = set()
        for node in ast.walk(ast.parse(file.read_bytes())):
            if isinstance(node, ast.Import):
                found[name] |= {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                found[name] |= {node.module, *(f"{node.module}.{a.name}" for a in node.names)}
        found[name] &= files.keys()
    return found


def test_a_game_never_needs_another_one() -> None:
    """What two games share is in « outils »: one can change a game without reading the others."""
    for name, needed in _ours().items():
        if name.startswith("jeux.") and name.count(".") == 2:
            others = {one for one in needed if one.startswith("jeux.")}
            own = name.rpartition(".")[0] + "."
            assert all(one.startswith(own) for one in others), (name, others)
        if name.startswith("outils.dessin."):
            assert all(one.startswith("outils.") for one in needed), (name, needed)


def test_no_module_ends_up_importing_itself() -> None:
    graph, done = _ours(), set[str]()

    def visit(name: str, way: tuple[str, ...]) -> None:
        assert name not in way, " > ".join((*way, name))
        if name not in done:
            for needed in sorted(graph[name]):
                visit(needed, (*way, name))
            done.add(name)

    for name in graph:
        visit(name, ())


def test_a_sheet_that_says_too_little_or_too_much_stops_the_build() -> None:
    code = (
        "from jeux import cles\nfrom jeux.spleef.fiche import JEU\n"
        "for name, game in (('spleef', JEU), ('spleef', {**JEU, 'colour': 1}), ('rush', JEU),\n"
        "    ('spleef', {key: JEU[key] for key in JEU if key != 'icon'})):\n"
        "    try: cles.check(name, game); print('fine')\n"
        "    except AssertionError as error: print(error)\n"
    )
    done = subprocess.run(  # noqa: S603
        [sys.executable, "-B", "-X", "utf8", "-c", code],
        cwd=GENERATOR,
        env=os.environ | {"PYTHONPATH": str(GENERATOR)},
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    assert done.stdout.splitlines() == [
        "fine",
        "the sheet of spleef uses unknown words: colour",
        "the sheet of rush gives another id: spleef",
        "the sheet of spleef says nothing of: icon",
    ]
