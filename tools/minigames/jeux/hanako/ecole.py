"""Hanako: an abandoned Japanese school at night, drawn around (0, 0).

A long wooden building: classrooms on the south side of a corridor, on two floors, over a basement. A staircase
at each end joins the three levels. Two sealed passages lead north to the old wing, where the dolls are. The way
out is the torii at the far end of the courtyard.

The ghost has no vanilla mind: she walks from place to place (``ZONES``) through ways computed here, each straight
line free of walls. ``check`` stops the build when a player cannot reach a room, an object or a way.
"""

import itertools
import math

from outils.dessin.bruit import hsh, pick
from outils.dessin.formes import spread
from outils.dessin.maisons import OPEN, WAIT, cells
from outils.dessin.pagoda import RED, Draw
from outils.dessin.pavillon import gate, lodge

S, R, E, T = 80, 85, 90, 95  # floors: basement, ground, upper; then the roof
HX = 31  # outer walls
YARD = 34  # south end of the courtyard
EXIT = 29  # from there on, a player is out
THROUGH = (*OPEN, "dark_oak_door", "mangrove_door", "iron_trapdoor")
BEAM, PLANK, OLD = "stripped_dark_oak_log", "spruce_planks", "dark_oak_planks"
GLASS, PAPER = "light_gray_stained_glass", "white_stained_glass"
BULB = "waxed_weathered_copper_bulb"
SEAL = "stripped_mangrove_wood"  # what closes the old wing and the way out
# Rooms: level, x1, z1, x2, z2, floor, name on the door, name for the game
ROOMS = {
    "infirmerie": (R, -30, -2, -20, 7, "smooth_quartz", "保健室", "Infirmerie"),
    "classe_a": (R, -18, -2, -8, 7, "oak_planks", "1-A", "Classe 1-A"),
    "hall": (R, -6, -2, 6, 7, "polished_andesite", "玄関", "Hall"),
    "profs": (R, 8, -2, 18, 7, "oak_planks", "職員室", "Salle des profs"),
    "cuisine": (R, 20, -2, 30, 7, "polished_andesite", "給食室", "Cuisine"),
    "musique": (E, -30, -2, -20, 7, "oak_planks", "音楽室", "Salle de musique"),
    "classe_b": (E, -18, -2, -8, 7, "oak_planks", "2-B", "Classe 2-B"),
    "livres": (E, -6, -2, 6, 7, "dark_oak_planks", "図書室", "Bibliothèque"),
    "arts": (E, 8, -2, 18, 7, "oak_planks", "美術室", "Salle d'arts"),
    "sciences": (E, 20, -2, 30, 7, "smooth_quartz", "理科室", "Salle de sciences"),
    "wc_bas": (R, -5, -15, 5, -9, "polished_diorite", "便所", "Toilettes du bas"),
    "wc_haut": (E, -5, -15, 5, -9, "polished_diorite", "便所", "Toilettes du haut"),
    "chaufferie": (S, -20, -2, -8, 7, "deepslate_tiles", "機械室", "Chaufferie"),
    "cachot": (S, -6, -2, 6, 7, "deepslate_tiles", "", "Cachot"),
    "reserve": (S, 8, -2, 20, 7, "deepslate_tiles", "倉庫", "Réserve"),
    "dortoir": (R, -20, -32, -8, -23, "bamboo_mosaic", "寝室", "Vieux dortoir"),
    "poupees": (R, -6, -32, 6, -23, "bamboo_mosaic", "人形", "Salle des poupées"),
    "atelier": (R, 8, -32, 20, -23, "bamboo_mosaic", "工房", "Vieil atelier"),
}
WING = ("dortoir", "poupees", "atelier")
SEARCHED = [
    name for name in ROOMS if name not in (*WING, "hall", "cachot")
]  # where talismans are, before the wing
# Doors in the walls: level, « x » for a wall along z, its place, the place in that wall
DOORS = [
    *((f, "z", -3, x) for f in (R, E) for x in (-29, -21, -17, -9, 9, 17, 21, 29)),
    (E, "z", -3, -5),
    (E, "z", -3, 5),
    *((f, "z", -8, 0) for f in (R, E)),
    (R, "x", -19, 5),
    (R, "x", 19, 5),
    (E, "x", -19, 5),
    (E, "x", 19, 5),
    *((S, "z", -3, x) for x in (-19, -9, 9, 19)),
]
# Openings without a door: x1, z1, x2, z2
ARCHES = [
    (R, -5, -3, -3, -3),
    (R, 3, -3, 5, -3),
    (S, -1, -3, 1, -3),
    (R, -18, -22, -17, -22),
    (R, -11, -22, -10, -22),
    (R, -4, -22, -3, -22),
    (R, 3, -22, 4, -22),
    (R, 10, -22, 11, -22),
    (R, 17, -22, 18, -22),
    (R, -7, -29, -7, -28),
    (R, 7, -29, 7, -28),
    (R, -14, -17, -12, -17),
    (R, 12, -17, 14, -17),
]
SEALS = [(-14, R + 1, -8, -12, R + 3, -8), (12, R + 1, -8, 14, R + 3, -8)]
GATE = (-1, R + 1, 8, 1, R + 3, 8)  # the front door, which opens at the end
ALTAR = (0, R + 1, 3)
LOCK = (0, S + 1, 1)  # where one stands to open the cell
CELL, FREED = (0, S + 1, 5), (0, S + 1, -1)
HOME = (4.5, E + 1, -13.5)  # the third stall of the upper toilets
# Lockers: level, x, z of the place inside, and where its door looks
LOCKERS = [
    (R, -25, 7, "north"),
    (R, -13, 7, "north"),
    (R, -8, 2, "west"),
    (R, 13, 7, "north"),
    (R, 25, 7, "north"),
    (R, 8, 2, "east"),
    (E, -25, 7, "north"),
    (E, -13, 7, "north"),
    (E, 0, 7, "north"),
    (E, 13, 7, "north"),
    (E, 25, 7, "north"),
    (R, -20, -7, "south"),
    (R, 20, -7, "south"),
    (E, -14, -7, "south"),
    (E, 14, -7, "south"),
    (S, -14, 7, "north"),
    (S, 14, 7, "north"),
    (S, -8, -7, "south"),
    (S, 8, -7, "south"),
]
SIDE = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}
YAW = {"south": 0, "west": 90, "north": 180, "east": -90}


# ---------------------------------------------------------------------- the places of the ghost
def zones():
    """name -> (x1, y1, z1, x2, y2, z2): boxes without a wall inside, in blocks."""
    out = {f"couloir_{n}": (-30, f + 1, -7, 30, f + 4, -4) for n, f in (("s", S), ("r", R), ("e", E))}
    for name, (f, x1, z1, x2, z2, *_) in ROOMS.items():
        out[name] = (x1, f + 1, z1, x2, f + 4, z2)
    for n, s in (("o", -1), ("e", 1)):
        up, down = sorted((27 * s, 28 * s)), sorted((24 * s, 25 * s))
        wide = sorted((24 * s, 28 * s))
        out |= {
            f"monte_{n}": (up[0], R + 1, -14, up[1], E + 4, -9),
            f"palier_{n}": (wide[0], E + 1, -16, wide[1], E + 4, -15),
            f"retour_{n}": (down[0], E + 1, -14, down[1], E + 4, -9),
            f"descend_{n}": (down[0], S + 1, -14, down[1], R + 4, -9),
            f"fond_{n}": (wide[0], S + 1, -16, wide[1], S + 4, -15),
            f"cave_{n}": (up[0], S + 1, -14, up[1], S + 4, -9),
        }
    out |= {
        "passage_o": (-14, R + 1, -16, -12, R + 4, -9),
        "passage_e": (12, R + 1, -16, 14, R + 4, -9),
        "galerie": (-20, R + 1, -21, 20, R + 4, -18),
        "cour": (-30, R + 1, 9, 30, R + 6, YARD),
    }
    return out


NAMES = {name: room[7] for name, room in ROOMS.items()} | {
    "couloir_s": "Couloir du sous-sol",
    "couloir_r": "Couloir du bas",
    "couloir_e": "Couloir du haut",
    "galerie": "Vieille aile",
    "passage_o": "Vieille aile",
    "passage_e": "Vieille aile",
    "cour": "Cour de l'école",
}
NAMES |= {
    f"{part}_{n}": f"Escalier {side}"
    for n, side in (("o", "ouest"), ("e", "est"))
    for part in ("monte", "palier", "retour", "descend", "fond", "cave")
}


def portals():
    """(place, place, point in the first, point in the second, number of its door or -1): she goes through between
    the two points, square to the wall, and nowhere else."""
    out = []
    rooms = lambda f: {n: r for n, r in ROOMS.items() if r[0] == f}
    corridor = {S: "couloir_s", R: "couloir_r", E: "couloir_e"}
    for k, (f, axis, at, a) in enumerate(DOORS):
        if axis == "z":
            z = 1 if at == -3 else -1
            room = next(n for n, r in rooms(f).items() if r[1] <= a <= r[3] and r[2] <= at + z <= r[4])
            ends = [(a + 0.5, f + 1, at + 0.5 + s * z) for s in (-1, 1)]
            out.append((corridor[f], room, *ends, k))
        else:
            pair = [
                next(n for n, r in rooms(f).items() if r[1] <= at + s <= r[3] and r[2] <= a <= r[4])
                for s in (-1, 1)
            ]
            out.append((*pair, (at - 0.5, f + 1, a + 0.5), (at + 1.5, f + 1, a + 0.5), k))
    where = zones()
    inside = lambda name, *c: all(where[name][i] <= v <= where[name][i + 3] for i, v in enumerate(c))
    for f, x1, z1, x2, z2 in ARCHES:
        x, z = (x1 + x2 + 1) / 2, (z1 + z2 + 1) / 2
        a, b = (0, 1) if z1 == z2 else (1, 0)
        pair = [
            next(n for n in where if n != "cour" and inside(n, x1 + s * a, f + 1, z1 + s * b))
            for s in (-1, 1)
        ]
        out.append((*pair, (x - a, f + 1, z - b), (x + a, f + 1, z + b), -1))
    for x1, y, z, x2, *_ in SEALS:
        x = (x1 + x2 + 1) / 2
        out.append(("couloir_r", "passage_o" if x < 0 else "passage_e", (x, y, z + 1.5), (x, y, z - 0.5), -1))
    out.append(("hall", "cour", (0.5, R + 1, 7.5), (0.5, R + 1, 9.5), -1))
    for n, s in (("o", -1), ("e", 1)):
        up, down = (28, 25) if s > 0 else (-27, -24)
        for a, b, x, y, z, y2, z2 in (
            ("couloir_r", f"monte_{n}", up, R + 1, -6.5, R + 1, -8.5),
            (f"monte_{n}", f"palier_{n}", up, E + 1, -14.3, E + 1, -15.5),
            (f"palier_{n}", f"retour_{n}", down, E + 1, -15.5, E + 1, -14.3),
            (f"retour_{n}", "couloir_e", down, E + 1, -8.5, E + 1, -6.5),
            ("couloir_r", f"descend_{n}", down, R + 1, -6.5, R + 1, -8.5),
            (f"descend_{n}", f"fond_{n}", down, S + 2, -14.3, S + 1, -15.5),
            (f"fond_{n}", f"cave_{n}", up, S + 1, -15.5, S + 1, -14.3),
            (f"cave_{n}", "couloir_s", up, S + 1, -8.5, S + 1, -6.5),
        ):
            out.append((a, b, (x, y, z), (x, y2, z2), -1))
    return out


def ways():
    """(names, choices): from each place, towards each other one, the ways out worth taking, each with the point
    before, the point after, the place after, its door and what is left to walk from there."""
    names, gates = list(zones()), portals()
    n = len(gates)
    mid = [tuple((p + q) / 2 for p, q in zip(g[2], g[3])) for g in gates]
    walk = lambda p, q: sum(abs(u - v) for u, v in zip(p, q))  # as the data pack counts
    far = [[0.0 if i == j else math.inf for j in range(n)] for i in range(n)]
    for i, j in itertools.product(range(n), repeat=2):
        if i != j and {gates[i][0], gates[i][1]} & {gates[j][0], gates[j][1]}:
            far[i][j] = walk(mid[i], mid[j])
    for k, i, j in itertools.product(range(n), repeat=3):
        far[i][j] = min(far[i][j], far[i][k] + far[k][j])
    out = {}
    for place, goal in itertools.permutations(names, 2):
        rest = {
            i: min(far[i][j] for j, g in enumerate(gates) if goal in g[:2])
            for i, g in enumerate(gates)
            if place in g[:2]
        }
        kept = [
            i
            for i in rest
            if not any(j != i and rest[j] + walk(mid[i], mid[j]) <= rest[i] + 1e-6 for j in rest)
        ]
        assert kept and rest[kept[0]] < math.inf, ("no way", place, goal)
        out[place, goal] = [
            (*(g[2:4] if g[0] == place else g[3:1:-1]), g[1] if g[0] == place else g[0], g[4], rest[i])
            for i, g in ((i, gates[i]) for i in sorted(kept, key=rest.get))
        ]
    return names, out


# ---------------------------------------------------------------------- the building
def panel(x, y, z, a, k, kind):
    """One block of a wall: ``a`` along it, ``k`` from 1 to 4 above its floor."""
    r = hsh(x * 5 + y, z * 3 - y, 40)
    if kind == "cave":
        return pick(r, ("stone_bricks", 0.45), ("cracked_stone_bricks", 0.3), ("mossy_stone_bricks", 0.25))
    if k == 4:
        return OLD
    if a % 4 == 0:
        return BEAM
    if k == 1:
        return PLANK if r < 0.85 else OLD
    if kind == "window" and a % 4 != 1 and k in (2, 3):
        return GLASS if r < 0.72 else OLD if r < 0.86 else GLASS
    if kind == "old":
        return PAPER if a % 4 == 2 and k > 1 else pick(r, ("mud_bricks", 0.5), ("packed_mud", 0.5))
    return pick(r, ("calcite", 0.45), ("diorite", 0.2), ("light_gray_terracotta", 0.35))


def walls(d):
    def room(f, x1, z1, x2, z2, floor, kind=lambda side: "wall"):
        """A room and the walls around it; what is there already is dug."""
        for x in range(x1 - 1, x2 + 2):
            for z in range(z1 - 1, z2 + 2):
                side = "w" if x < x1 else "e" if x > x2 else "n" if z < z1 else "s" if z > z2 else ""
                for k in range(0, 5):
                    if side:
                        if not d.has(x, f + k, z):
                            along = x if side in "ns" else z
                            d.p(x, f + k, z, panel(x, f, z, along, k or 4, kind(side)))
                    elif k == 0:
                        r = hsh(x, z, 50 + f)
                        d.p(x, f, z, floor if r < 0.93 else OLD if floor.endswith("planks") else "andesite")
                    elif k == 4:
                        d.p(x, f + 4, z, OLD if x % 4 else f"{BEAM}[axis=z]")
                    else:
                        d.p(x, f + k, z, None)

    cave = lambda side: "cave"
    for f in (S, R, E):
        north = cave if f == S else lambda side: "window" if side == "n" else "wall"
        room(f, -30, -7, 30, -4, "stone_bricks" if f == S else PLANK, north)
    for name, (f, x1, z1, x2, z2, floor, *_) in ROOMS.items():
        old = name in WING
        room(
            f,
            x1,
            z1,
            x2,
            z2,
            floor,
            cave
            if f == S
            else (lambda side: "old")
            if old
            else (lambda side: "window" if side == "s" else "wall"),
        )
    room(R, -20, -21, 20, -18, OLD, lambda side: "old")
    for x in (-14, 12):
        room(R, x, -16, x + 2, -9, OLD, lambda side: "old")
    for f, x1, z1, x2, z2 in ARCHES:
        d.box(x1, f + 1, z1, x2, f + 3, z2, None)
    for f, axis, at, a in DOORS:
        x, z = (at, a) if axis == "x" else (a, at)
        d.p(x, f + 1, z, None)
        d.p(x, f + 2, z, None)
        if f != S:  # glass over the door
            d.p(x, f + 3, z, GLASS)
        for s in (-1, 1):
            p, q = (x, z + s) if axis == "x" else (x + s, z)
            for k in (1, 2, 3):
                d.p(p, f + k, q, BEAM if f != S else "polished_deepslate")
    for f in (R, E):  # from a classroom one sees who goes by
        for x in range(-30, 31):
            if x % 4 in (2, 3) and d.has(x, f + 2, -3) and d.B[x, f + 2, -3] not in (BEAM, GLASS):
                d.p(x, f + 2, -3, GLASS)


def stairs(d):
    """At each end: one lane goes up, the other down; a landing above and one below."""
    for s in (-1, 1):
        span = lambda a, b: range(min(a * s, b * s), max(a * s, b * s) + 1)
        for x in span(23, 29):
            for z in range(-17, -8):
                for y in range(S, T):
                    d.p(x, y, z, panel(x, y, z, z, 2, "cave") if y < R else PLANK if y % 5 else OLD)
        up, down = span(27, 28), span(24, 25)
        for x in up:
            for z in range(-14, -7):  # below: from the landing to the corridor
                for y in range(S + 1, S + 4):
                    d.p(x, y, z, None)
            for z in (-9, -8):
                for y in range(R + 1, R + 4):
                    d.p(x, y, z, None)
            for i in range(5):
                z = -10 - i
                for y in range(R + 1 + i, E + 4):
                    d.p(x, y, z, None)
                d.p(x, R + 1 + i, z, "dark_oak_stairs[facing=north]")
        for x in down:
            for z in (-9, -8):
                for f in (R, E):
                    for y in range(f + 1, f + 4):
                        d.p(x, y, z, None)
            for i in range(5):
                z = -10 - i
                for y in range(R - i, R + 4):
                    d.p(x, y, z, None)
                d.p(
                    x,
                    R - i,
                    z,
                    "stone_brick_stairs[facing=south]" if i > 1 else "dark_oak_stairs[facing=south]",
                )
                for y in range(E + 1, E + 4):
                    d.p(x, y, z, None)
        for x in span(24, 28):
            for z in (-16, -15):
                for f in (S, E):
                    for y in range(f + 1, f + 4):
                        d.p(x, y, z, None)
        for z in range(-14, -9):  # a parapet along the shaft
            d.p(26 * s, E + 2, z, "dark_oak_fence")
            d.p(26 * s, E + 3, z, None)
        for f in (S, E):  # what is left of a light on each landing
            d.p(26 * s, f + 4, -16, f"{BULB}[lit=true]")


def roof(d):
    for x in range(-HX - 1, HX + 2):
        for z in range(-9, 10):
            top = T + (9 - abs(z)) // 2
            for y in range(T, top + 1):
                if y == top or abs(x) >= HX or y == T:
                    d.p(x, y, z, "deepslate_tiles" if y == top else OLD)
            if (9 - abs(z)) % 2:
                d.p(x, top + 1, z, "deepslate_tile_slab")
    for x in range(-22, 23):
        for z in range(-34, -16):
            d.p(x, R + 5, z, "deepslate_tiles")
    for s in (-1, 1):
        for x in range(22, 31):
            for z in range(-18, -9):
                d.p(s * x, T, z, "deepslate_tiles")
    for x in range(-7, 8):
        for z in range(-17, -9):
            d.p(x, T, z, "deepslate_tiles")


def locker(d, f, x, z, face):
    """Two blocks high, between two uprights, with a door one sees through."""
    a, b = SIDE[face]
    for s in (-1, 1):
        for k in (1, 2, 3):
            d.p(x + s * abs(b), f + k, z + s * abs(a), "light_gray_concrete" if k < 3 else "smooth_stone")
    d.p(x, f + 3, z, "smooth_stone")
    for k in (1, 2):
        d.p(x - a, f + k, z - b, "gray_concrete")
        d.p(x, f + k, z, None)
        d.p(x + a, f + k, z + b, f"iron_trapdoor[facing={face},half=bottom,open=true]")


def furnish(d):
    keep = set()  # in front of the doors, of the lockers, and a way through each room
    for f, axis, at, a in DOORS:
        for s in (-2, -1, 0, 1, 2):
            for t in (-1, 0, 1):
                keep.add((f, at + s, a + t) if axis == "x" else (f, a + t, at + s))
    for f, x1, z1, x2, z2 in ARCHES:
        keep |= {(f, x, z) for x in range(x1 - 1, x2 + 2) for z in range(z1 - 2, z2 + 3)}
    for f, x, z, face in LOCKERS:
        a, b = SIDE[face]
        keep |= {(f, x + a * k + b * s, z + b * k + a * s) for k in (0, 1, 2) for s in (-1, 0, 1)}

    def put(f, x, z, *blocks):
        if (f, x, z) in keep or d.has(x, f + 1, z):
            return
        for k, b in enumerate(blocks, 1):
            if b and not d.has(x, f + k, z):
                d.p(x, f + k, z, b)

    def around(name, theme, seed, share=0.35):
        """What stands along the walls of a room."""
        f, x1, z1, x2, z2, *_ = ROOMS[name]
        for x in range(x1, x2 + 1):
            for z in range(z1, z2 + 1):
                r = hsh(x + seed * 13, z - seed * 7, 21)
                if (x in (x1, x2) or z in (z1, z2)) and r < share:
                    b = theme[int(r / share * len(theme))]
                    put(f, x, z, *(b if isinstance(b, tuple) else (b,)))

    def classroom(name, seed):
        """Rows of desks before the blackboard; some have been moved."""
        f, x1, z1, x2, z2, *_ = ROOMS[name]
        for z in range(z1 + 2, z2 - 2):
            for k in (2, 3):
                d.p(x1 - 1, f + k, z, "green_terracotta")
        put(f, x1 + 1, z1 + 4, "dark_oak_slab[type=top]")
        put(f, x1 + 1, z1 + 5, "dark_oak_slab[type=top]")
        for x in range(x1 + 4, x2, 3):
            for z in range(z1 + 1, z2, 2):
                r = hsh(x * 3 + seed, z, 22)
                if r < 0.72:
                    put(f, x, z, "spruce_slab[type=top]")
                    if r < 0.6:
                        put(f, x + 1, z, "spruce_stairs[facing=east]")
                elif r < 0.85:  # thrown on its side
                    put(f, x, z, "spruce_stairs[facing=south,half=top]")

    shelf = ("bookshelf", "bookshelf", "bookshelf")
    web = [(f, x, z) for f, x1, z1, x2, z2, *_ in ROOMS.values() for x in (x1, x2) for z in (z1, z2)]
    classroom("classe_a", 1)
    classroom("classe_b", 2)
    around("classe_a", (shelf, "spruce_planks"), 1, 0.2)
    around("classe_b", ("spruce_planks", shelf), 2, 0.2)
    for x in (-28, -24):  # sick bay: beds behind their curtains
        for z in (0, 3):
            put(R, x, z, "quartz_block")
            put(R, x + 1, z, "white_wool")
            put(R, x + 2, z, "white_wool")
            put(R, x, z + 1, PAPER, PAPER)
    around("infirmerie", (("quartz_block", GLASS), "cauldron", "quartz_block"), 3, 0.3)
    for x in (10, 13, 16):  # staff room: desks face to face
        for z in (1, 2, 3):
            put(R, x, z, "dark_oak_slab[type=top]")
        put(R, x + 1, 2, "dark_oak_stairs[facing=east]")
    around("profs", (shelf, "dark_oak_planks", shelf), 4, 0.4)
    for x in range(23, 28):
        put(R, x, 2, "polished_blackstone" if x % 2 else "smooth_stone")
    for x in (23, 25, 27):
        d.p(x, R + 3, 2, "iron_chain[axis=y]")
    around(
        "cuisine",
        ("cauldron", "smooth_stone", ("smooth_stone", None, "dark_oak_planks"), "composter"),
        5,
        0.5,
    )
    for x in (-5, 5):  # hall: shoe racks on both sides
        for z in (0, 1, 2, 3, 4):
            put(R, x, z, "stripped_spruce_wood", "spruce_slab")
    for x in (-3, -2, 2, 3):
        put(R, x, 6, "stripped_spruce_wood", "spruce_slab")
    ax, ay, az = ALTAR  # the altar, under its small torii
    for x in (-1, 0, 1):
        d.p(x, ay, az, "polished_blackstone")
    d.p(-1, ay + 1, az, "red_candle[candles=3,lit=true]")
    d.p(1, ay + 1, az, "red_candle[candles=2,lit=true]")
    for x in (-2, 2):
        for k in range(0, 3):
            d.p(x, ay + k, az, RED if k else "polished_blackstone")
    for x in range(-2, 3):
        d.p(x, R + 4, az, f"{RED}[axis=x]")
    for x, z in ((-27, 1), (-26, 1), (-25, 1), (-27, 2), (-26, 2)):  # the piano
        put(E, x, z, "black_concrete")
    for x in (-27, -26, -25):
        put(E, x, 0, "quartz_slab[type=top]")
    for x in range(-28, -21, 2):
        put(E, x, 5, "spruce_stairs[facing=south]")
    around("musique", ("spruce_planks", ("jungle_planks", "jungle_slab"), shelf), 6, 0.3)
    for x in (-4, -1, 2, 4):  # library
        for z in (0, 1, 3, 4):
            put(E, x, z, *shelf)
    around("livres", (shelf, "bookshelf", ("bookshelf", "bookshelf")), 7, 0.5)
    for x, z in ((10, 1), (12, 3), (15, 1), (14, 4), (17, 3)):  # easels
        put(E, x, z, "dark_oak_fence", "white_wool" if x % 2 else "red_wool")
    around("arts", (("quartz_block", "skeleton_skull"), "spruce_planks", ("quartz_block", None)), 8, 0.35)
    for z in (0, 3):  # science: benches, and what the pupils were shown
        for x in (22, 23, 24, 26, 27):
            put(E, x, z, "smooth_quartz_slab[type=top]")
    put(E, 29, 2, "bone_block", "bone_block", "skeleton_skull")
    around("sciences", (("glass", "glass"), "cauldron", shelf, ("quartz_block", "skeleton_skull")), 9, 0.4)
    for f in (R, E):  # toilets: four stalls, a red door each
        for x in (-3, 0, 3):
            for z in (-15, -14, -13):
                for k in (1, 2):
                    d.p(x, f + k, z, "polished_andesite")
        for x in (-5, -2, 1, 4):
            for k in (1, 2):
                d.p(x, f + k, -13, "polished_andesite")
            half = lambda h: (
                f"mangrove_door[facing=south,half={h},hinge=left,open={'true' if x == 4 else 'false'}]"
            )
            for k, h in ((1, "lower"), (2, "upper")):
                d.p(x + 1 if x < 4 else x, f + k, -13, half(h))
            if x == 4:
                for k in (1, 2):
                    d.p(5, f + k, -13, "polished_andesite")
            d.p(x + 1 if x < 4 else 5, f + 1, -15, "quartz_stairs[facing=south]")
        for x in (-5, -4, 4, 5):
            d.p(x, f + 1, -10, "smooth_quartz_slab[type=top]" if abs(x) == 5 else None)
            d.p(-6 if x < 0 else 6, f + 2, -10, "light_blue_stained_glass")
    for x in (-15, -14, -13):  # boiler room: an old furnace that still glows
        for z in (1, 2, 3):
            put(
                S,
                x,
                z,
                "polished_blackstone",
                "magma_block" if (x, z) == (-14, 1) else "blackstone",
                "blackstone",
            )
    for x in (-18, -11):
        for y in (S + 3,):
            for z in range(-2, 8):
                d.p(x, y, z, "waxed_oxidized_cut_copper") if not d.has(x, y, z) else None
    around("chaufferie", ("coal_block", ("cobbled_deepslate", "cobbled_deepslate"), "blackstone"), 10, 0.4)
    for x in range(-6, 7):  # the cell
        for k in (1, 2, 3):
            d.p(x, S + k, 2, "iron_bars")
    for x, z in ((-5, 6), (-4, 7), (4, 7)):
        put(S, x, z, "hay_block")
    for x, z in ((10, 1), (11, 1), (10, 2), (15, 3), (16, 3), (15, 4), (18, 0), (12, 5)):
        put(S, x, z, "spruce_planks", "spruce_planks" if (x + z) % 2 else None)
    around("reserve", (("spruce_log", "spruce_planks"), "hay_block", ("spruce_planks",) * 3), 11, 0.5)
    for x in (-19, -16, -13, -10):  # old wing: futons in a row, then the workshop
        for z in (-31, -26):
            put(R, x, z, "white_wool")
            put(R, x, z + 1, "red_carpet")
    around("dortoir", (("dark_oak_planks", "dark_oak_planks"), "red_wool", shelf), 12, 0.3)
    for x in (-5, -2, 2, 5):  # steps of the dolls, as at the festival of the girls
        put(R, x, -32, "red_wool", "red_carpet")
    for x in (-1, 0, 1):
        put(R, x, -32, "red_wool", "red_wool", "red_carpet")
        put(R, x, -31, "red_wool", "red_carpet")
    for x, z in ((11, -28), (12, -28), (16, -26), (17, -26), (14, -31)):
        put(R, x, z, "dark_oak_slab[type=top]")
    around("atelier", (("dark_oak_log", "dark_oak_log"), "white_wool", shelf, "red_wool"), 13, 0.4)
    for f, x, z in web:  # out of the way of the heads
        if d.has(x, f + 4, z) and not d.has(x, f + 3, z) and not d.has(x, f + 2, z) and hsh(x, z, f) < 0.6:
            d.p(x, f + 3, z, "cobweb")


def bulbs(d):
    """The lights, in the order they die: one more group with each talisman."""
    spots = [(f, x, -6) for f in (S, R, E) for x in range(-28, 29, 8)]
    spots += [(f, (x1 + x2) // 2, (z1 + z2) // 2) for f, x1, z1, x2, z2, *_ in ROOMS.values()]
    spots += [(R, x, -20) for x in (-16, 0, 16)]
    found = []
    for f, x, z in spots:
        d.p(x, f + 4, z, f"{BULB}[lit=true]")
        found.append((x, f + 4, z))
    kept = [(0, S + 4, 2), (0, R + 4, 2)]  # over the cell and the altar: never
    return sorted((c for c in found if c not in kept), key=lambda c: hsh(c[0], c[2], c[1]))


def yard(B):
    """The courtyard: a bare tree, a swing, the way to the torii."""
    for x in range(-HX, HX + 1):
        for z in range(9, YARD + 2):
            r = hsh(x, z, 60)
            edge = abs(x) == HX or z == YARD + 1
            for y in range(R - 2, R + 1):
                B[x, y, z] = "dirt"
            way = abs(x) <= 1 + (r > 0.6)
            B[x, R, z] = (
                pick(r, ("stone_bricks", 0.4), ("mossy_stone_bricks", 0.3), ("cracked_stone_bricks", 0.3))
                if way
                else pick(r, ("coarse_dirt", 0.4), ("podzol", 0.35), ("grass_block", 0.25))
            )
            if edge:
                for k in range(1, 4):
                    B[x, R + k, z] = pick(hsh(x + z, k, 61), ("mud_bricks", 0.6), ("stone_bricks", 0.4))
                B[x, R + 4, z] = "deepslate_tile_slab"
                for k in range(5, 12):
                    B[x, R + k, z] = "barrier"
            elif not way and r > 0.86 and B[x, R, z] != "coarse_dirt":
                B[x, R + 1, z] = "short_grass" if r < 0.95 else "fern"
    for x, z, tall in ((-14, 20, 9), (17, 25, 7)):  # dead trees
        for k in range(1, tall):
            B[x, R + k, z] = "dark_oak_log"
        for k, (a, b) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1))):
            y = R + tall - 1 - k % 3
            for n in range(1, 4 - k % 2):
                B[x + a * n, y + n // 2, z + b * n] = "dark_oak_wood"
    for x in (16, 22):  # the swing
        for k in range(1, 5):
            B[x, R + k, 14] = "dark_oak_log"
    for x in range(16, 23):
        B[x, R + 5, 14] = "dark_oak_log[axis=x]"
    for x in (18, 20):
        for k in (2, 3, 4):
            B[x, R + k, 14] = "iron_chain[axis=y]"
        B[x, R + 1, 14] = "spruce_slab[type=top]"
    gate(B, 0, R, EXIT + 1, 4, 9, 0)
    for z in (13, 19, 25):
        for x in (-4, 4):
            B[x, R + 1, z] = "polished_andesite"
            B[x, R + 2, z] = "soul_lantern"


def ecole(g):
    d = Draw()
    walls(d)
    stairs(d)
    roof(d)
    for one in LOCKERS:
        locker(d, *one)
    furnish(d)
    lights = bulbs(d)
    B = d.B
    yard(B)
    for x1, y1, z1, x2, y2, z2 in (*SEALS, GATE):
        for x in range(x1, x2 + 1):
            for y in range(y1, y2 + 1):
                for z in range(z1, z2 + 1):
                    B[x, y, z] = SEAL
    doors = []
    for k, (f, axis, at, a) in enumerate(DOORS):
        x, z = (at, a) if axis == "x" else (a, at)
        kind = f"facing={'east' if axis == 'x' else 'south'},hinge={'left' if k % 2 else 'right'}"
        open_ = hsh(x, z, f) < 0.45
        doors.append((x, f + 1, z, kind, open_))
        for y, half in ((f + 1, "lower"), (f + 2, "upper")):
            B[x, y, z] = f"dark_oak_door[{kind},half={half},open={'true' if open_ else 'false'}]"
    lodge(B)
    free = {c: b for c, b in B.items() if b != SEAL}
    start = (0, R + 1, 0)
    seen = cells(free, start, THROUGH)
    names, follow = ways()
    where, gates = zones(), portals()
    flat = lambda c: free.get(c, "light[").startswith(("light[", "red_carpet"))
    level = lambda c: "stairs" not in free[c[0], c[1] - 1, c[2]] and "slab" not in free[c[0], c[1] - 1, c[2]]
    hidden = {(x, f + 1, z) for f, x, z, _ in LOCKERS}
    of = lambda name: [
        c
        for c in seen
        if all(where[name][i] <= c[i] <= where[name][i + 3] for i in range(3))
        and c[1] == where[name][1]
        and c not in hidden
        and flat(c)
        and level(c)
    ]
    far = lambda name, c: min(
        math.dist(p, (c[0] + 0.5, c[1], c[2] + 0.5)) for a, b, p, *_ in gates if name in (a, b)
    )
    places = {}
    for name in (*SEARCHED, *WING):
        found = sorted(of(name))
        first = max(found, key=lambda c: (far(name, c), c))  # the first one, as far from the doors as can be
        places[name] = spread(found, 6, first)
    check(free, seen, where, gates, places)
    cx = g["x"]
    move = lambda c: (c[0] + cx, *c[1:])
    inside = [c for c in of("hall") if c[2] < 2 or abs(c[0]) > 2]
    g["starts"] = [(*move(c), 0) for c in spread(inside, 20, start)]
    g["wait"] = move(WAIT)
    g["look"] = (180, 20)
    g["zones"] = [(name, move(where[name][:3]), move(where[name][3:]), NAMES[name]) for name in names]
    g["ways"] = {
        (names.index(a), names.index(b)): [
            (move(p), move(q), names.index(after), door, round(rest)) for p, q, after, door, rest in found
        ]
        for (a, b), found in follow.items()
    }
    g["middles"] = {name: move(middle(name, of(name))) for name in names}
    g["doors"] = [(*move(c[:3]), *c[3:]) for c in doors]
    g["lockers"] = [(cx + x + 0.5, f + 1, z + 0.5, YAW[face]) for f, x, z, face in LOCKERS]
    g["bulbs"] = [move(c) for c in lights]
    g["talismans"] = {name: [move(c) for c in places[name][:3]] for name in places}
    g["batteries"] = [move(c) for name in SEARCHED for c in places[name][3:5]]
    g["signs"] = [(x + cx, *rest) for x, *rest in signs(free)]
    for key, value in dict(altar=ALTAR, lock=LOCK, cell=CELL, freed=FREED, home=HOME).items():
        g[key] = move(value)
    g["seals"] = [(x1 + cx, y1, z1, x2 + cx, y2, z2) for x1, y1, z1, x2, y2, z2 in SEALS]
    g["gate"] = (GATE[0] + cx, *GATE[1:3], GATE[3] + cx, *GATE[4:])
    g["exit"], g["seal"], g["bulb"] = EXIT, SEAL, BULB
    print(f"ecole: {len(seen)} places to stand, {len(names)} zones, {len(doors)} doors")
    return {move(c): b for c, b in B.items()}


def middle(name, found):
    """Where the ghost stops in a place: near its middle, on its floor."""
    x1, y1, z1, x2, _, z2 = zones()[name]
    at = ((x1 + x2) / 2, y1, (z1 + z2) / 2)
    x, y, z = min(found, key=lambda c: (math.dist(c, at), c)) if found else (round(at[0]), y1, round(at[2]))
    return x + 0.5, y, z + 0.5


def signs(B):
    """The plate of each room, on the corridor: (x, y, z, which way it looks, in Japanese, in French)."""
    out = []
    for f, x1, z1, x2, z2, _, kanji, french in ROOMS.values():
        if not kanji:
            continue
        north = z1 == -2  # the corridor is on that side
        wall = z1 - 1 if north else z2 + 1
        door = [a for h, axis, at, a in DOORS if (h, axis, at) == (f, "z", wall) and x1 <= a <= x2]
        x, y = (min(door), 3) if door else ((x1 + x2) // 2, 2)  # over the door, or between two openings
        out.append(
            (x + 0.5, f + y + 0.15, wall - 0.03 if north else wall + 1.03, 180 if north else 0, kanji, french)
        )
        front = wall - 1 if north else wall + 1
        assert (x, f + y, wall) in B and "door" not in B[x, f + y, wall], ("no wall behind a plate", french)
        assert B.get((x, f + y, front), "light[").startswith("light["), ("hidden plate", french)
    return out


def check(B, seen, where, gates, places):
    shut = lambda c: c in B and not B[c].startswith(THROUGH)
    for x, y, z in seen:
        assert abs(x) < HX and -34 < z <= YARD, ("outside", x, y, z)
        assert y <= E + 3, ("on the roof", x, y, z)
    for name, (f, x1, z1, x2, z2, *_) in ROOMS.items():
        n = sum((x, f + 1, z) in seen for x in range(x1, x2 + 1) for z in range(z1, z2 + 1))
        whole = (x2 - x1 + 1) * (z2 - z1 + 1)
        assert n > (0.25 if name in ("cachot", "wc_bas", "wc_haut") else 0.4) * whole, (
            "closed room",
            name,
            n,
        )
    for f, axis, at, a in DOORS:
        x, z = (at, a) if axis == "x" else (a, at)
        assert (x, f + 1, z) in seen, ("blocked door", f, axis, at, a)
    for f, x, z, face in LOCKERS:
        a, b = SIDE[face]
        assert (x + a, f + 1, z + b) in seen, ("locker out of reach", f, x, z)
        assert not shut((x, f + 1, z)) and not shut((x, f + 2, z)), ("full locker", f, x, z)
    for name, found in places.items():
        assert len(set(found)) == 6, name
        assert set(found) <= seen, name
        assert not {(f + 1, x, z) for f, x, z, _ in LOCKERS} & {(y, x, z) for x, y, z in found}, name
    for one in (LOCK, FREED, (0, R + 1, EXIT + 1), (0, R + 1, ALTAR[2] - 1)):
        assert one in seen, one
    assert not any((x, S + 1, 4) in seen for x in range(-6, 7)), "the cell is open"
    # the ghost: no wall inside a place, nor between the two sides of a way
    hard = lambda c: any(
        k in B.get(c, "") for k in ("calcite", "gray_terracotta", "stone_bricks", "mud", BEAM)
    )
    for name, (x1, y, z1, x2, _, z2) in where.items():
        if name.startswith(("monte", "descend")):
            continue
        for x, z, k in itertools.product(range(x1, x2 + 1), range(z1, z2 + 1), (0, 1)):
            assert not hard((x, y + k, z)) or name == "cour", ("a wall inside", name, x, z, B[x, y + k, z])
    for a, b, p, q, _ in gates:
        for i, k in itertools.product(range(9), (0, 1)):
            c = tuple(
                math.floor(u + (v - u) * i / 8 + (k if j == 1 else 0)) for j, (u, v) in enumerate(zip(p, q))
            )
            if not a.startswith(("monte", "descend")):
                assert not shut(c), ("blocked way", a, b, c, B[c])


if __name__ == "__main__":
    ecole(dict(x=0))
