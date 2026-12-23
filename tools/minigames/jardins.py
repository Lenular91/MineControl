"""Build Battle: a Japanese garden cut into twenty plots, drawn around (0, 0).

Alleys as wide as an arm is long twice over: from the edge of their plot, nobody reaches the next one. ``check``
stops the build when a plot is not empty and flat, or when the alleys can be told from their copy (batir.py
repairs the alleys from it).
"""

import math

from arenas import hsh, noise, pick
from hub import bed
from jump import WAIT, cherry, gate, lodge
from village import holds, lamp, paving

Y = 84  # ground
PLOT = 11  # half width: 23 blocks
GAP = 9  # alley between two plots
PITCH = 2 * PLOT + 1 + GAP
COLUMNS, ROWS = (-64, -32, 0, 32, 64), (-62, -30, 2, 34)
BACK = 12  # the lodge stands further than on the other islands
DEEP = 3  # blocks one can dig under the grass
ROOF = Y + 27  # top of what is repaired
COPY = -140  # how far below the alleys their copy is
LEVELS = ((Y - DEEP, Y + 8), (Y + 9, ROOF))  # repaired one after the other
REACH = PLOT + GAP
X_END, Z_ENDS = COLUMNS[-1] + REACH, (ROWS[0] - REACH, ROWS[-1] + REACH)


def plots():
    """Middle of each plot, from the heart of the garden: a small group stays together."""
    return sorted(((x, z) for x in COLUMNS for z in ROWS), key=lambda c: (math.hypot(c[0], c[1] + 14), c))


def inside(x, z):
    return any(abs(x - a) <= PLOT for a in COLUMNS) and any(abs(z - b) <= PLOT for b in ROWS)


def away(x, z):
    """How far from the nearest plot; 1 is its border."""
    dx = min(max(0, abs(x - a) - PLOT) for a in COLUMNS)
    dz = min(max(0, abs(z - b) - PLOT) for b in ROWS)
    return max(dx, dz)


def crossings():
    xs = [a + PITCH // 2 for a in COLUMNS[:-1]]
    zs = [b + PITCH // 2 for b in ROWS[:-1]]
    return [(x, z) for x in xs for z in zs]


def land(B):
    mid = sum(Z_ENDS) / 2
    for x in range(-88, 89):
        for z in range(Z_ENDS[0] - 5, Z_ENDS[1] + 5):
            out = max(abs(x) - X_END, Z_ENDS[0] - z, z - Z_ENDS[1])
            if out > 1 + 3 * noise(x + 200, z + 200, 5, 71):
                continue
            t = max(abs(x) / 88, abs(z - mid) / 73)
            low = Y - 6 - int(20 * (1 - min(1, t)) ** 0.5 * (0.5 + 0.6 * noise(x + 90, z + 90, 9, 72)))
            for y in range(low, Y + 1):
                B[x, y, z] = (
                    ("grass_block" if inside(x, z) or noise(x + 40, z + 40, 5, 73) < 0.5 else "moss_block")
                    if y == Y
                    else "dirt"
                    if y >= Y - DEEP
                    else pick(hsh(x + y * 3, z - y, 74), ("stone", 0.5), ("tuff", 0.3), ("andesite", 0.2))
                )


def alleys(B):
    half = GAP // 2
    for x in range(-X_END, X_END + 1):
        for z in range(Z_ENDS[0], Z_ENDS[1] + 1):
            d = away(x, z)
            if d == 1:
                B[x, Y, z] = "stripped_dark_oak_log[axis=x]" if (x + z) % 6 else "polished_andesite"
            elif half <= d <= half + 2:
                B[x, Y, z] = paving(x, z)
            elif d == half - 1 and hsh(x, z, 75) < 0.5:
                B[x, Y, z] = "gravel"


def corners(B):
    """A low post and its lantern at the corners of each plot."""
    for a, b in plots():
        for s in (-1, 1):
            for t in (-1, 1):
                x, z = a + s * (PLOT + 1), b + t * (PLOT + 1)
                B[x, Y, z] = "polished_andesite"
                B[x, Y + 1, z] = "stripped_mangrove_log"
                B[x, Y + 2, z] = "lantern"


def trees(B):
    """Cherry trees where alleys meet; no branch hangs over a plot."""
    T = {}
    for i, (x, z) in enumerate(crossings()):
        if i % 2:
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    B[x + a, Y, z + b] = "moss_block"
            lamp(B, x, z, Y)
            for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                B[x + a, Y + 1, z + b] = "pink_petals[flower_amount=4]"
            continue
        for a in range(-2, 3):
            for b in range(-2, 3):
                if abs(a) + abs(b) < 4:
                    B[x + a, Y, z + b] = "moss_block"
        T.clear()
        T.update({(x + a, Y, z + b): B[x + a, Y, z + b] for a in range(-4, 5) for b in range(-4, 5)})
        cherry(T, x, z, Y, "petit", i)
        B.update({c: b for c, b in T.items() if not inside(c[0], c[2])})
    edge = [(x, z) for x in (-X_END + 1, X_END - 1) for z in (-46, -14, 18)]
    edge += [(x, Z_ENDS[0] + 1) for x in (-48, -16, 16, 48)] + [(x, Z_ENDS[1] - 1) for x in (-48, 48)]
    for i, (x, z) in enumerate(edge):
        T.clear()
        T.update({(x + a, Y, z + b): "moss_block" for a in range(-1, 2) for b in range(-1, 2)})
        cherry(T, x, z, Y, "moyen", i)
        B.update({c: b for c, b in T.items() if not inside(c[0], c[2])})


def ground(B):
    for x in range(-X_END - 4, X_END + 5):
        for z in range(Z_ENDS[0] - 4, Z_ENDS[1] + 5):
            if away(x, z) < 2 or B.get((x, Y, z)) not in ("grass_block", "moss_block"):
                continue
            if (x, Y + 1, z) in B:
                continue
            r = hsh(x, z, 76)
            if r < 0.14:
                B[x, Y + 1, z] = f"pink_petals[flower_amount={1 + int(4 * hsh(z, x, 77))}]"
            elif r > 0.9:
                B[x, Y + 1, z] = "short_grass" if r < 0.95 else "fern"


def strips(a, b):
    """The four boxes of alley around a plot: x1, z1, x2, z2."""
    p, r = PLOT + 1, REACH
    return [
        (a - r, b - r, a + r, b - p),
        (a - r, b + p, a + r, b + r),
        (a - r, b - PLOT, a - p, b + PLOT),
        (a + p, b - PLOT, a + r, b + PLOT),
    ]


def jardins(g):
    B = {}
    land(B)
    alleys(B)
    gate(B, 0, Y, Z_ENDS[1] - 3, 3, 7, 0)
    for i, x in enumerate((-10, 10)):
        bed(B, x, Z_ENDS[1] - 4, Y, 2, i)
    trees(B)
    corners(B)
    ground(B)
    T = {}
    lodge(T)
    B.update({(x, y, z + BACK): b for (x, y, z), b in T.items()})
    check(B)
    cx = g["x"]
    g["wait"] = (cx + WAIT[0], WAIT[1], WAIT[2] + BACK)
    g["plots"] = [(cx + x, z) for x, z in plots()]
    g["starts"] = [(x, Y + 1, z) for x, z in g["plots"]]
    box = lambda s, h, dy: f"{s[0]} {h[0] + dy} {s[1]} {s[2]} {h[1] + dy} {s[3]}"
    corner = lambda s, h, dy: f"{s[0]} {h[0] + dy} {s[1]}"
    # The copy is drawn with the map: it always matches it
    g["copy"] = [
        f"clone {box(s, h, 0)} {corner(s, h, COPY)}"
        for a, b in g["plots"]
        for s in strips(a, b)
        for h in LEVELS
    ]
    g["strips"] = [
        [
            (box(s, h, 0), box(s, h, COPY), corner(s, h, 0), corner(s, h, COPY))
            for s in strips(a, b)
            for h in LEVELS
        ]
        for a, b in g["plots"]
    ]
    print(f"jardins: {len(g['plots'])} plots, {len(B)} blocks")
    return {(x + cx, y, z): b for (x, y, z), b in B.items()}


def check(B):
    assert len(plots()) == 20 and GAP >= 9
    for a, b in plots():
        for x in range(a - PLOT, a + PLOT + 1):
            for z in range(b - PLOT, b + PLOT + 1):
                assert B[x, Y, z] == "grass_block", ("not grass", x, z)
                assert all(B[x, y, z] == "dirt" for y in range(Y - DEEP, Y)), ("no earth", x, z)
                assert all((x, y, z) not in B for y in range(Y + 1, ROOF + 12)), ("not empty", x, z)
        for x1, z1, x2, z2 in strips(a, b):
            assert (x2 - x1 + 1) * (z2 - z1 + 1) * (ROOF - Y + DEEP + 1) <= 32768, "too much for one clone"
            assert not any(inside(x, z) for x in range(x1, x2 + 1) for z in range(z1, z2 + 1)), "on a plot"
    assert min(y for _, y, _ in B) > ROOF + COPY, "the copy is inside the island"
    holds(B)


if __name__ == "__main__":
    jardins(dict(x=0))
