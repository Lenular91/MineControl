"""What the minigames bundle really says: a sheet reads the gates and the pools there, never a copy of them."""

import json
import re
import zipfile
from functools import cache
from pathlib import Path

BUNDLE = Path(__file__).resolve().parents[2] / "backend/src/minecontrol/assets/minigames.zip"
FUNCTIONS = "files/world/datapacks/minecontrol-minijeux/data/minijeux/function/"
_CALL = re.compile(r"function minijeux:([\w/-]+)(?: (\{.*?\}))?(?=$| with )")
_KEY = re.compile(r"([{,])(\w+):")


@cache
def _files() -> dict[str, str]:
    with zipfile.ZipFile(BUNDLE) as archive:
        names = [n for n in archive.namelist() if n.startswith(FUNCTIONS) and n.endswith(".mcfunction")]
        return {n.removeprefix(FUNCTIONS).removesuffix(".mcfunction"): archive.read(n).decode() for n in names}


def lines(name: str, values: dict | None = None) -> list[str]:
    """The lines of a function, with what a macro receives put in its place."""
    found = []
    for line in _files()[name].splitlines():
        if line.startswith("$"):
            line = re.sub(r"\$\((\w+)\)", lambda m: str((values or {}).get(m[1], m[0])), line[1:])
        if line:
            found.append(line)
    return found


def calls(line: str) -> tuple[str, dict] | None:
    found = _CALL.search(line)
    if not found:
        return None
    try:
        return found[1], json.loads(_KEY.sub(r'\1"\2":', found[2])) if found[2] else {}
    except ValueError:  # what it receives is only known while playing
        return found[1], {}


def reached(name: str, values: dict | None = None, depth: int = 6, _seen: set | None = None):
    """Every line that this function may run, itself or through the others: (function, line)."""
    seen = _seen if _seen is not None else set()
    if name in seen or name not in _files() or depth < 0:
        return
    seen.add(name)
    for line in lines(name, values):
        yield name, line
        if (call := calls(line)) is not None:
            yield from reached(*call, depth - 1, seen)


def box(line: str) -> tuple[float, float, float] | None:
    """The middle of the place that a line looks at (``@s[x=..,y=..,z=..,dx=..]``)."""
    found = {k: float(v) for k, v in re.findall(r"\b(d?[xyz])=(-?[\d.]+)", line)}
    if not {"x", "y", "z", "dx", "dz"} <= found.keys():
        return None
    return (
        found["x"] + (found["dx"] + 1) / 2,
        found["y"],
        found["z"] + (found["dz"] + 1) / 2,
    )


def middle(line: str) -> tuple[float, float, float]:
    """The centre of what a line looks around (``positioned x y z if entity @s[distance=..8]``)."""
    found = re.search(r"positioned (-?[\d.]+) (-?[\d.]+) (-?[\d.]+)", line)
    if found is None:
        raise ValueError(line)
    return float(found[1]), float(found[2]), float(found[3])


@cache
def _shared(arena: str) -> dict[str, dict]:
    """The functions that the arenas of a game share, with what this one gives to each of them."""
    found: dict[str, dict] = {}
    todo = [
        call
        for name, body in _files().items()
        if not name.startswith("partage/")
        for line in body.splitlines()
        if f'"{arena}"' in line and (call := calls(line)) and call[0].startswith("partage/")
    ]
    while todo:
        name, values = todo.pop()
        if name in found or values.get("i") != arena or "$(" in str(values) or name not in _files():
            continue
        found[name] = values
        todo += [call for line in lines(name, values) if (call := calls(line))]
    return found


def given(name: str, arena: str) -> dict:
    """What an arena gives to a function that all the arenas of its game share."""
    return _shared(arena).get(name, {})


@cache
def attributes() -> list[str]:
    """Those that a game may change on a player."""
    found = {m for body in _files().values() for m in re.findall(r"attribute @\S+ (\w+) (?:base set|modifier add)", body)}
    return sorted(found)


def triggers() -> list[str]:
    """What a player may send without being an operator."""
    found = {m for body in _files().values() for m in re.findall(r"objectives add (\w+) trigger", body)}
    return sorted(found)


def has(name: str) -> bool:
    return name in _files()
