"""Builds the map « Hanami, les cinq jardins », checks it and writes the file shipped with MineControl.

usage: python build.py [--draft folder]
"""

import json
import pickle
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from biomes import KINDS, biomes
from caves import Caves
from centre import Centre
from check import Walk, blocked, detours, inspect, shape
from cover import Cover
from daylight import let_in
from farms import Farms
from gardens import Gardens
from glades import Glades
from grid import HALF
from ground import Ground
from hamlets import Hamlets
from hollows import Hollows
from islets import Islets
from land import GATE, Land
from links import links, settle
from nether import KINDS as BELOW
from nether import Nether, shipped
from nether import biomes as below
from nether import inspect as inspect_nether
from pack import pack, write
from scene import Scene
from steady import cover, melt, plant, trim
from tidy import tidy
from veins import Veins
from ways import Ways
from wild import Cascades

ASSET = Path(__file__).parents[2] / "backend/src/minecontrol/assets/hanami.xz"
NETHER = ASSET.with_name("hanami_nether.xz")
ARRIVAL = (0, 70, -GATE)  # before the northern torii, facing the bridge and the great tree
SPREAD = 5  # Minecraft 1.8 puts everyone that far from it, on top of whatever is there
BORDER = 1000  # side of the world border
PARTS = (
    ("ways", Ways), ("cascades", Cascades), ("hollows", Hollows), ("gardens", Gardens), ("farms", Farms), ("centre", Centre), ("hamlets", Hamlets),
    ("glades", Glades), ("islets", Islets), ("cover", Cover), ("veins", Veins),
)  # fmt: skip


def draw():
    """The whole map: its blocks, the relief it was drawn on, what floats in the air and the blocked ways."""
    scene, land = Scene(), Land()
    ground = Ground(scene, land, Caves(land))
    for name, part in PARTS:  # each part finds the earlier ones in the ground
        setattr(ground, name, part(ground))
    removed, adrift = tidy(scene)
    print(removed, "blocks of litter removed,", settle(scene), "blocks of sand held up")
    print(plant(scene), "plants on the wrong ground,", melt(scene), "heaps of snow too near a lamp")
    adrift += let_in(scene)
    links(scene)
    print(trim(scene), "heaps of snow made thinner,", cover(scene), "blocks of grass under something solid")
    states = [new for new, _ in scene.p.pairs]
    return (
        scene,
        land,
        adrift + blocked(scene.a, states, scene.ramps) + detours(Walk(scene.a, states), scene.trails),
    )


def underworld(folder, quick):
    """The Nether: what is wrong in it, and its file."""
    nether = Nether()
    s = nether.s
    path = f"{folder}/nether.npy"
    np.save(path, shipped(s.a))
    header, rows = pack(path, s.p.pairs, s.tiles, below(), BELOW, quick=quick)
    return inspect_nether(s), header, rows


def covered(a, states):
    """What stands above the arrival: nobody should begin on a roof or in a tree."""
    x, y, z = ARRIVAL
    own = slice(z + HALF - SPREAD, z + HALF + SPREAD + 1), slice(x + HALF - SPREAD, x + HALF + SPREAD + 1)
    found = np.unique(a[y + 1 :, own[0], own[1]])
    return [f"above the arrival: {states[i][0]}" for i in found if any(shape(states[i][0]))]


def main(draft=None):
    start = time.time()
    scene, land, adrift = draw()
    print("drawn", round(time.time() - start), "s", len(scene.p), "blocks", flush=True)
    spots, pairs = sorted(scene.spots), scene.p.pairs
    with tempfile.TemporaryDirectory() as folder, ProcessPoolExecutor(4) as pool:
        beneath = pool.submit(underworld, folder, bool(draft))
        path = f"{draft or folder}/world.npy"
        np.save(path, scene.a)
        packed = pool.submit(pack, path, pairs, scene.tiles, biomes(land), KINDS, quick=bool(draft))
        both = list(pool.map(inspect, [path] * 2, [[p[side] for p in pairs] for side in (0, 1)], [spots] * 2))
        described, rows = packed.result()
        faults, nether, nether_rows = beneath.result()
    wrong = (
        adrift
        + faults
        + covered(scene.a, pairs)
        + [
            f"{version}: {what}"
            for version, (faults, *_) in zip(("recent", "1.8"), both, strict=True)
            for what in faults
        ]
    )
    chests = []
    for name, x, y, z in spots:
        ways = both[0][1][name]
        print(f"{name:32} {x:5} {y:4} {z:5}   steps from the camps {ways}")
        stand = next((place for place in both[0][2][name] if place in both[1][2][name]), None)
        if stand is None:
            wrong.append(f"no place to stand before {name}")
            continue
        chests.append([name, x, y, z, stand[0] + 0.5, stand[1], stand[2] + 0.5])
    print(
        "checked",
        round(time.time() - start),
        "s; places nobody leaves without breaking a leaf or jumping:",
        both[0][3],
        both[1][3],
    )
    if wrong:
        print(len(wrong), "faults", *wrong[:40], sep="\n  ")
        if not draft:
            return 1
    header = {
        "camps": scene.camps,
        "spots": chests,
        "beasts": scene.beasts,
        "arrival": ARRIVAL,
        "border": BORDER,
    }
    if draft:
        Path(draft, "pairs.pkl").write_bytes(pickle.dumps(pairs))
        Path(draft, "header.json").write_text(json.dumps(header, ensure_ascii=False), encoding="utf-8")
    print("the Nether:", write(Path(draft, NETHER.name) if draft else NETHER, nether, nether_rows), "bytes")
    size = write(Path(draft, "hanami.xz") if draft else ASSET, described | header, rows)
    print("written", round(time.time() - start), "s", size, "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[2] if sys.argv[1:2] == ["--draft"] else None))
