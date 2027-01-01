"""The pavilion where one waits, its gate and the small cherry trees around it."""

from pagoda import Draw
from pagoda import RED
from outils.dessin.bruit import hsh
from outils.dessin.jardin import cherry as lobby_cherry
import math
from outils.dessin.bruit import pick
from outils.dessin.jardin import torii
from pagoda import turn

Y0 = 84  # floor of the start
WATER = Y0 - 3
WAIT = (0, Y0 + 22, 57)  # where players wait and watch
AIR = ("light[", "pink_petals", "short_grass", "fern", "moss_carpet")


def island(B, x, y, z, r):
    """A floating garden; returns the cells one can stand on."""
    out = []
    for a in range(-r - 1, r + 2):
        for b in range(-r - 1, r + 2):
            d = math.hypot(a, b)
            if d > r + 0.4:
                continue
            out.append((x + a, z + b))
            deep = round((r + 1 - d) * (1.0 + 0.8 * hsh(x + a, z + b, 2)))
            for k in range(deep + 1):
                B[x + a, y - k, z + b] = (
                    ("moss_block" if hsh(a + x, b + z, 3) < 0.5 else "grass_block")
                    if k == 0
                    else "dirt"
                    if k == 1
                    else pick(
                        hsh(x + a + k, z + b, 4), ("stone", 0.5), ("tuff", 0.3), ("mossy_cobblestone", 0.2)
                    )
                )
    return out


def cherry(B, x, z, y, kind, s=0):
    """The lobby's trees; drawn far away, because over the lobby some places must stay free of leaves."""
    far = 1000
    T = {
        (a + far, b + far, c): n for (a, b, c), n in B.items() if abs(a - x) < 4 and abs(c - z) < 4 and b == y
    }
    ground = set(T)
    lobby_cherry(T, x + far, z, y + far, kind, s)
    for (a, b, c), n in T.items():
        if (a, b, c) not in ground or n == "cherry_wood":
            k = (a - far, b - far, c)
            B[k] = n if n == "cherry_wood" else B.get(k, n)


def round_cells(x, z, r):
    n = range(-r, r + 1)
    return [(x + a, z + b) for a in n for b in n if math.hypot(a, b) <= r + 0.4]


def gate(B, x, y, z, w, h, n):
    d = Draw()
    torii(d, w, h, 0, y)
    for (a, b, c), k in d.B.items():
        if k.startswith("iron_chain"):
            continue  # too short a rope on small gates
        for _ in range(n):
            a, c = -c, a
        B[x + a, b, z + c] = turn(k, n)


def lodge(B):
    """Open pavilion facing the mountain, for those who wait or watch."""
    cx, y, cz = WAIT[0], WAIT[1] - 1, WAIT[2]
    island(B, cx, y - 1, cz, 9)
    d = Draw(cx, cz)
    for x in range(-8, 9):
        for z in range(-4, 5):
            rim = abs(x) == 8 or abs(z) == 4
            d.p(x, y, z, "dark_oak_planks" if rim else "bamboo_mosaic")
            if rim:
                corner = abs(x) in (0, 8) and abs(z) == 4 or abs(x) == 4 and abs(z) == 4
                for k in range(1, 6):
                    d.p(x, y + k, z, RED if corner and x else "pink_stained_glass" if k == 1 else "barrier")
            d.p(x, y + 6, z, "ochre_froglight" if x in (-4, 0, 4) and z == 0 else "dark_oak_planks")
    for x in range(-10, 11):
        for z in range(-6, 7):
            m = min(10 - abs(x), 6 - abs(z))
            d.p(
                x, y + 6 + m // 2, z, "deepslate_tiles" if m % 2 else "deepslate_tile_slab"
            ) if m < 2 else None
            d.p(
                x, y + 7 + (m - 2) // 2, z, "deepslate_tiles" if m % 2 else "deepslate_tile_slab"
            ) if m >= 2 else None
    for x in (-10, 10):
        for z in (-6, 6):
            d.p(x, y + 7, z, "deepslate_tile_slab")
            d.p(x, y + 5, z, "lantern[hanging=true]")
    B.update(d.B)
