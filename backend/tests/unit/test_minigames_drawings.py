"""The processes that draw the maps (tools/minigames/moteur/atelier.py), for one small map."""

import json
import os
import py_compile
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

GENERATOR = Path(__file__).parents[3] / "tools/minigames"
ENGINE = (
    *("moteur/atelier.py", "moteur/cache.py", "moteur/plan.py", "moteur/structures.py"),
    *("outils/blocs.py", "outils/solid.json"),
)
MAP = "from outils.sol import GROUND\n\n\ndef draw(g):\n    return {(g['x'], 64, 0): GROUND}\n"
GROUND = 'GROUND = "andesite"\n'
BUILD = """
import json
from moteur import atelier, cache
if __name__ == "__main__":
    kept = cache.Cache() if KEPT else None
    g = dict(id="one", x=300, half=5, draw="jeux.one.carte:draw", rock=[("stone", 1.0)])
    lobby = lambda: ({(0, 64, 0): "stone"}, {})
    maps, *_ = atelier.make([g], [], lobby, kept)
    print(json.dumps({"blocks": maps["one"].names, "kept": kept.kept if kept else []}))
"""


@pytest.fixture
def small(tmp_path: Path) -> Path:
    """The real engine, and one map that takes its block from a tool."""
    for name in ENGINE:
        (tmp_path / name).parent.mkdir(exist_ok=True)
        shutil.copy(GENERATOR / name, tmp_path / name)
    (tmp_path / "jeux/one").mkdir(parents=True)
    (tmp_path / "jeux/one/carte.py").write_text(MAP, encoding="utf-8")
    (tmp_path / "outils/sol.py").write_text(GROUND, encoding="utf-8")
    return tmp_path


def _run(folder: Path, code: str) -> str:
    done = subprocess.run(  # noqa: S603
        [sys.executable, "-X", "utf8", "-c", code],
        cwd=folder,
        env={k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}
        | {"PYTHONPATH": str(folder)},
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return done.stdout


def _build(folder: Path, kept: bool = True) -> dict[str, Any]:
    told: dict[str, Any] = json.loads(_run(folder, BUILD.replace("KEPT", str(kept))))
    return told


@pytest.mark.parametrize("kept", [True, False])
def test_a_drawing_is_made_with_the_sources_as_they_are(small: Path, kept: bool) -> None:
    """Python trusts a compiled copy when the date, in seconds, and the size are the same: a block
    changed for another of the same length in the second that follows drew the old map, and the
    cache kept it under the checksum of the new source."""
    tool = small / "outils/sol.py"
    os.utime(tool, (1_700_000_000, 1_700_000_000))
    py_compile.compile(str(tool))
    assert _build(small, kept)["blocks"] == ["andesite"]
    tool.write_text(GROUND.replace("andesite", "blue_ice"), encoding="utf-8")
    os.utime(tool, (1_700_000_000, 1_700_000_000))
    assert _build(small, kept) == {"blocks": ["blue_ice"], "kept": []}
    assert _build(small, kept) == {"blocks": ["blue_ice"], "kept": ["one"] if kept else []}


WATCHED = """
import os, sys
if CHILD:
    sys.dont_write_bytecode, sys.pycache_prefix = True, os.path.abspath(os.devnull)
from moteur import atelier
from pathlib import Path
def many():
    for _ in range(500):
        open("jeux/one/carte.py").close()
many()
assert not atelier.the_watch.cache_info().currsize, "a watch that no drawing asked for"
plan = dict(id="one", x=300, half=5, rock=[("stone", 1.0)])
if CHILD:
    made, read = atelier.watched(("jeux.one.carte:draw", plan, False))
    names = sorted(Path(file).name for file in read)
    assert names == ["carte.py", "notes.txt", "sol.py"], names
    for _ in range(2):  # once the drawing is over, and after one that fails
        many()
        assert atelier.the_watch().files is None, "still watching after the drawing"
        try:
            atelier.watched(("jeux.one.carte:nothing", plan, False))
        except AttributeError:
            pass
"""


def test_importing_the_workshop_watches_nothing(small: Path) -> None:
    """A watch of Python can never be taken off: it must not start with an import."""
    _run(small, WATCHED.replace("CHILD", "False"))
    hooks = "import sys\nadded = []\nsys.addaudithook = added.append\n"
    _run(small, hooks + "from moteur import atelier\nassert not added\n")


def test_what_a_drawing_reads_is_noted_while_it_draws_only(small: Path) -> None:
    (small / "jeux/one/notes.txt").write_text("x", encoding="utf-8")
    drawing = MAP.replace("    return", "    open('jeux/one/notes.txt').close()\n    return")
    (small / "jeux/one/carte.py").write_text(drawing, encoding="utf-8")
    _run(small, WATCHED.replace("CHILD", "True"))


def test_a_process_that_may_run_old_copies_draws_nothing_for_the_cache(small: Path) -> None:
    code = (
        "from moteur import atelier\n"
        "try: atelier.watched(('jeux.one.carte:draw', {}, False))\n"
        "except AssertionError as error: print(error)\n"
    )
    assert "old compiled copies" in _run(small, code)


def test_the_script_itself_reads_its_sources_only() -> None:
    """The sheets and the rules are loaded by the main process, before any drawing."""
    lines = (GENERATOR / "build.py").read_text(encoding="utf-8").splitlines()
    fresh = lines.index(
        "    sys.dont_write_bytecode, sys.pycache_prefix = True, os.path.abspath(os.devnull)"
    )
    ours = ("from jeux", "from lobby", "from moteur", "from outils", "from rendu")
    assert lines[fresh - 1].startswith('if __name__ == "__main__":')
    assert fresh < min(k for k, line in enumerate(lines) if line.startswith(ours))
