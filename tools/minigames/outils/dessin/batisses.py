"""Towers on piles, and water that falls from a wall."""

from decor import BEAM
from decor import Draw
from decor import roof
from decor import AROUND
from outils.dessin.bruit import hsh

# One pile for each player of a team, by how many they are; around the middle of the forge
PILES = (
    ((0, 0),),
    ((0, -2), (0, 2)),
    ((-2, -2), (-2, 2), (2, 0)),
    ((-2, -2), (-2, 2), (2, -2), (2, 2)),
    ((-2, -2), (-2, 2), (2, -2), (2, 2), (0, 0)),
)


def storey(d, r, y, h, wall, posts, window):
    """One floor of a tower: walls between posts, a window on each side."""
    for a in range(-r, r + 1):
        for k in range(1, h):
            corner = abs(a) == r or a == 0 and r > 4
            if corner:
                b = posts
            elif k in (1, h - 1):
                b = BEAM + "[axis=x]"
            else:
                b = window if abs(a) <= r - 2 and k in (2, 3) else wall
            d.four(a, y + k, r, b)
        d.four(a, y + h, r, BEAM + "[axis=x]")


def tower(x, z, y, sizes, wall, posts, window, top="gold_block", over=2):
    """A tower of curved roofs over an open ground floor: sizes = (half width, height) from the bottom."""
    d = Draw(x, z)
    r, h = sizes[0]
    for a in (-r, r):  # open: only its posts
        for k in range(1, h):
            d.four(a, y + k, r, "polished_blackstone" if k == 1 else posts)
    for a in range(-r, r + 1):
        d.four(a, y + h, r, BEAM + "[axis=x]")
        d.four(a, y + h - 1, r, BEAM + "[axis=x]") if abs(a) > r - 2 else None
    for i, (r, h) in enumerate(sizes):
        if i:
            storey(d, r, y, h, wall, posts, window)
        y += h
        last = i == len(sizes) - 1
        rise = (0, 0, 1, 2, 4, 6, 8, 10, 12) if last else (0, 0, 1, 2, 3)
        roof(d, r + over, 0 if last else sizes[i + 1][0], y, rise)
        y += 1
    t = max(b for (a, b, c) in d.B if (a, c) == (x, z))
    for k, b in enumerate((top, top, "lightning_rod[facing=up]")):
        d.p(0, t + 1 + k, 0, b)
    return d.B


WATER = 98  # the river and the moats


def falls(B, z0, WATER=WATER, low=74):
    """Where the river leaves the valley: a curtain of water, down to a bank of mist that holds it."""
    s = 1 if z0 > 0 else -1
    curtain = set()
    for x in range(-12, 13):
        zs = [z for z in range(0, 60) if (x, WATER, s * z) in B and B[x, WATER, s * z] == "water"]
        if not zs:
            continue
        z = max(zs) + 1
        if (x, WATER, s * z) in B:
            continue  # closed by a bank
        curtain.add((x, s * z))
        if hsh(x, z, 771) < 0.6:
            curtain.add((x, s * (z + 1)))
    ends = {x: max(s * z for a, z in curtain if a == x) for x, _ in curtain}
    for x, z in list(ends.items()):  # no slit between two columns that do not end on the same line
        far_ = max(ends.get(x + 1, z), ends.get(x - 1, z))
        curtain |= {(x, s * k) for k in range(z, far_ + 1)}
    for x, z in curtain:
        first = WATER if (x, z - s) not in curtain else WATER - 1 - int(2 * hsh(x, z, 772))
        for y in range(low, first + 1):
            if B.get((x, y, z), "water").split("[")[0] != "water":
                break
            B[x, y, z] = "water[level=8]"
        for a, c in ((0, 0), *AROUND):
            for y in (low - 1, low):
                if (x + a, z + c) not in curtain or y < low:
                    B[x + a, y, z + c] = "snow_block"
    if curtain:
        cx = round(sum(x for x, _ in curtain) / len(curtain))
        cz = round(sum(z for _, z in curtain) / len(curtain))
        return cx, cz
    return 0, z0
