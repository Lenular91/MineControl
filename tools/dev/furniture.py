"""The furniture of the impostor's ship: pieces inside each other, and what hangs on no wall.

The build already refuses what is buried in a block. This list is longer and needs an eye: some overlaps are wanted.

    backend/.venv/Scripts/python -X utf8 tools/dev/furniture.py
"""

import itertools
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "minigames"))

from jeux.imposteur import navire  # noqa: E402

HUNG = ("masque", "kakemono", "eventail", "coffret", "levier", "bouclier")


def box(piece) -> list[tuple[float, float]]:
    """The room a piece takes, along x, y and z."""
    name, x, z, up, yaw, size = piece[:6]
    cos, sin = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    points = []
    for part in navire.MODELS[name]():
        for corner in itertools.product(*zip(part.a, part.b)):
            a, y, d = (v * size / 16 for v in corner)
            points.append((x + a * cos - d * sin, up + y, z + a * sin + d * cos))
    return [(min(axis), max(axis)) for axis in zip(*points)]


def overlaps(pieces, least: float = 0.25):
    boxes = [box(piece) for piece in pieces]
    for (one, a), (two, b) in itertools.combinations(zip(pieces, boxes), 2):
        depth = [min(p[1], q[1]) - max(p[0], q[0]) for p, q in zip(a, b)]
        if min(depth) > least:
            yield one[:4], two[:4], [round(d, 2) for d in depth]


def unhung(pieces, blocks):
    for name, x, z, up, yaw, *_ in pieces:
        side = next((k for k, angle in navire.FACE.items() if angle == yaw), None)
        if side and name.split("_")[0] in HUNG and up > 0.9:
            behind = [(round(x) - k * side[0], navire.Y + int(up), round(z) - k * side[1]) for k in (0, 1)]
            if not any(blocks.get(place) for place in behind):
                yield name, x, z, up


if __name__ == "__main__":
    ship, pieces = navire.navire({"x": 0}), list(navire.layout())
    print(f"{len(pieces)} pieces")
    print("inside each other:", *overlaps(pieces), sep="\n  ")
    print("on no wall:", *unhung(pieces, ship), sep="\n  ")
