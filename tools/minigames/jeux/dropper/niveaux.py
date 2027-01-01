"""The Dropper: its six levels, each made of six wells, and the blocks of the one that is asked."""

import math

from jeux.dropper.gouffres import ABYSSES, FESTIN, FORGE, MANOIR, VOIE
from jeux.dropper.puits import HOLE, PLACES, PUITS, TOP, WATER, passes, straight, well
from outils.dessin.pavillon import WAIT, lodge

LEVELS = (PUITS, ABYSSES, FESTIN, FORGE, VOIE, MANOIR)  # in the order of the window


def puits(g):
    """The blocks; fills ``g`` with what the rules need."""
    B, L = {}, LEVELS[g.get("level", 1) - 1]
    g["checks"] = []
    cx = g["x"]
    for k, (px, pz) in enumerate(PLACES):
        W, way = well(L, k, L.wells[k].seed)
        assert W and passes(W, L, k, way), ("no way down", k)
        assert not straight(W, L.room), ("too easy", k)
        B.update({(x + px, y, z + pz): b for (x, y, z), b in W.items()})
        # on the edge of the opening, facing it
        g["checks"].append((cx + px, TOP + 1, pz + HOLE + 2, 180, TOP - 1))
    T = {}
    lodge(T)
    B.update({c: L.lodge.get(b, b) for c, b in T.items()})
    x, z = PLACES[0]
    g["wait"] = (cx + WAIT[0], WAIT[1], WAIT[2])
    g["shutter"] = (cx + x - HOLE, TOP, z - HOLE, cx + x + HOLE, TOP, z + HOLE)
    around = [(7 * math.cos(i * math.tau / 20), 7 * math.sin(i * math.tau / 20)) for i in range(20)]
    g["starts"] = [
        (cx + x + round(a), TOP + 1, z + round(b), round(math.degrees(math.atan2(a, -b))) % 360)
        for a, b in around
    ]
    g["sign"] = (cx + x + 0.5, TOP + 4.2, z - 6.5)
    g["names"] = [W.name for W in L.wells]
    g["water"] = [WATER] * len(PLACES)
    for a, y, b, _ in g["starts"]:
        assert B.get((a - cx, y - 1, b)) and (a - cx, y, b) not in B, ("bad start", a - cx, b)
    print("puits:", g["map"], len(B), "blocks, seeds", *(W.seed for W in L.wells))
    return {(x + cx, y, z): b for (x, y, z), b in B.items()}


if __name__ == "__main__":
    puits(dict(x=0, map="Puits"))
