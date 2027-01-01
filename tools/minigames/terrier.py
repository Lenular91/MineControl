"""Kamikakushi: the burrow under the glade. Rooms among the roots, tunnels between them, and one red thread.

What hunts there goes from room to room (``g["noeuds"]``) and reads its way in a table made here
(``g["suite"]``: from a room to another, which one is next). Every tunnel is straight: from any place, the
nearest room is always straight ahead.
"""

import math
from collections import deque

from outils.dessin.bruit import hsh, noise, pick
from outils.dessin.maisons import OPEN, Y, cells

BY = 56  # its floor
MIDDLE, SIDE, GAP = (20, -10), 4, 16  # four rooms by four
ENTRY, EXIT, CELL = 12, 3, 13  # where one falls, where one climbs out, by whose side the caught are kept
SPOOLS = (1, 4, 6, 9, 11, 14)  # where a spool may hang
CUT = ((1, 2), (4, 5), (6, 7), (9, 10), (13, 14), (10, 11))  # tunnels that fell in
WALLS = (("rooted_dirt", 0.34), ("packed_mud", 0.24), ("muddy_mangrove_roots", 0.24), ("pale_oak_wood", 0.18))
FLOOR = (("rooted_dirt", 0.4), ("mud", 0.2), ("coarse_dirt", 0.25), ("muddy_mangrove_roots", 0.15))
THROUGH = (*OPEN, "hanging_roots", "pale_hanging_moss")


def rooms():
    out = []
    for k in range(SIDE * SIDE):
        a, b = k % SIDE, k // SIDE
        x = MIDDLE[0] + (a - 1.5) * GAP + 4 * (hsh(k, 1, 401) - 0.5)
        z = MIDDLE[1] + (b - 1.5) * GAP + 4 * (hsh(k, 2, 401) - 0.5)
        out.append((round(x), round(z), 3.2 + 1.6 * hsh(k, 3, 401)))
    return out


def tunnels():
    all_ = [(k, k + 1) for k in range(16) if k % 4 < 3] + [(k, k + 4) for k in range(12)]
    return [e for e in all_ if e not in CUT]


def ways():
    """[a][b]: the room after a on the shortest way to b."""
    near = {k: [] for k in range(16)}
    for a, b in tunnels():
        near[a].append(b)
        near[b].append(a)
    out = [[k] * 16 for k in range(16)]
    for goal in range(16):
        seen, todo = {goal}, deque([goal])
        while todo:
            a = todo.popleft()
            for b in near[a]:
                if b not in seen:
                    seen.add(b)
                    out[b][goal] = a
                    todo.append(b)
        assert len(seen) == 16, "a room that nobody can reach"
    assert all(len(v) > 1 for k, v in near.items() if k not in (EXIT, ENTRY)), "a dead end"
    return out


def walk(table, a, b):
    out = [a]
    while out[-1] != b:
        out.append(table[out[-1]][b])
    return out


def terrier(g, B):
    """Adds the burrow to a drawing; the places of its game in « g », around (0, 0) in x."""
    R, table = rooms(), ways()
    air = set()
    for k, (x, z, r) in enumerate(R):
        top = 3 + (r > 4)
        for a in range(-6, 7):
            for b in range(-6, 7):
                d = math.hypot(a, b) + 0.7 * noise(x + a + 300, z + b + 300, 3, 402)
                if d <= r + 0.5:
                    for y in range(
                        1, 1 + max(2, round(top * math.sqrt(max(0, 1.25 - (d / (r + 0.6)) ** 2))) + 1)
                    ):
                        air.add((x + a, BY + y, z + b))
    for a, b in tunnels():
        (x1, z1, _), (x2, z2, _) = R[a], R[b]
        n = 2 * int(math.dist((x1, z1), (x2, z2)))
        for k in range(n + 1):
            x, z = x1 + (x2 - x1) * k / n, z1 + (z2 - z1) * k / n
            for p in range(-2, 3):
                for q in range(-2, 3):
                    c = (round(x) + p, round(z) + q)
                    d = math.dist(c, (x, z))
                    if d <= 1.75:
                        for y in range(1, 4 if d < 1.2 else 3):
                            air.add((c[0], BY + y, c[1]))
    # a niche behind roots for who is caught, and the way up, behind others
    x, z, r = R[CELL]
    front = z + math.ceil(r) + 1
    niche = (x, front + 4)
    for a in range(-2, 3):
        for b in range(-2, 3):
            if abs(a) + abs(b) < 4:
                air |= {(x + a, BY + y, niche[1] + b) for y in (1, 2, 3)}
    for b in range(z, niche[1]):
        air |= {(x + a, BY + y, b) for a in (-1, 0, 1) for y in (1, 2)}
    gate = {(x + a, BY + y, front + 1) for a in (-1, 0, 1) for y in (1, 2)}
    ex, ez, er = R[EXIT]
    wall = ex + math.ceil(er) + 1
    for a in range(ex, wall + 6):
        air |= {(a, BY + y, ez + b) for b in (-1, 0, 1) for y in (1, 2, 3)}
    up = {(wall + 1, BY + y, ez + b) for b in (-1, 0, 1) for y in (1, 2, 3)}
    for y in range(4, 10):
        air |= {(wall + 4 + a, BY + y, ez + b) for a in (0, 1) for b in (0, 1)}
    # ---------------------------------------------------------------- blocks
    D = {}
    for x, y, z in air:
        for a in range(-2, 3):
            for b in range(-2, 3):
                for c in range(-2, 3):
                    q = (x + a, y + b, z + c)
                    if q not in air and q not in D:
                        kinds = FLOOR if q[1] == BY else WALLS
                        D[q] = pick(hsh(q[0] + 31 * q[1], q[2], 403), *kinds)
    assert not set(D) & set(B) and not air & set(B), "the burrow touches the forest"
    floor = sorted(c for c in air if c[1] == BY + 1)
    kept = {(x + a, z + b) for x, z, _ in R for a in (-1, 0, 1) for b in (-1, 0, 1)}
    for x, y, z in sorted(air):
        above = (x, y + 1, z)
        if above in D and y > BY + 2 and hsh(x, z, 404) < 0.3:
            D[x, y, z] = "hanging_roots" if hsh(z, x, 405) < 0.6 else "pale_hanging_moss[tip=true]"
    # one thread through all the rooms that may have a spool
    left, here, thread = set(SPOOLS), ENTRY, [ENTRY]
    while left:
        there = min(left, key=lambda k: (len(walk(table, here, k)), k))
        thread += walk(table, here, there)[1:]
        left -= {*walk(table, here, there)}
        here = there
    thread += walk(table, here, EXIT)[1:]
    red = set()
    for a, b in zip(thread, thread[1:]):
        x, z = R[a][:2]
        tx, tz = R[b][:2]
        while (x, z) != (tx, tz):  # one block at a time, never across a corner
            red.add((x, z))
            straight = lambda c: abs((c[0] - R[a][0]) * (tz - R[a][1]) - (c[1] - R[a][1]) * (tx - R[a][0]))
            steps = [c for c in ((x + (tx > x) - (tx < x), z), (x, z + (tz > z) - (tz < z))) if c != (x, z)]
            x, z = min(steps, key=lambda c: (straight(c), c))
        red.add((x, z))
    red |= {(a, ez) for a in range(ex, wall + 1)}
    assert all((x, BY + y, z) in air for x, z in red for y in (1, 2)), "the thread goes through a wall"
    # what is left of those of before: bones, small shoes, a lantern that nobody lights any more
    corners = [
        c
        for c in floor
        if (c[0], c[2]) not in red | kept
        and sum((c[0] + a, c[1], c[2] + b) in D for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))) == 2
        and (abs(c[0] - niche[0]) > 3 or c[2] < front - 1)
    ]
    for c in corners:
        s = hsh(c[0], c[2], 406)
        if s < 0.34:
            D[c] = pick(s / 0.34, ("bone_block[axis=x]", 0.4), ("skeleton_skull[rotation=5]", 0.25), ("decorated_pot", 0.15), ("cobweb", 0.2))  # fmt: skip
    for c in gate | up:
        D[c] = "mangrove_roots"
    B.update(D)
    # ---------------------------------------------------------------- proofs
    walls = {**D, **{c: "barrier" for c in gate | up}}
    start = (R[ENTRY][0], BY + 1, R[ENTRY][1])
    up_ = Y - BY  # « cells » looks at places near the ground of the maps

    def reach(blocks):
        found = cells(
            {(x, y + up_, z): b for (x, y, z), b in blocks.items()},
            (start[0], start[1] + up_, start[2]),
            THROUGH,
        )
        return {(x, y - up_, z) for x, y, z in found}

    seen = reach(walls)
    for k, (x, z, _) in enumerate(R):
        assert (x, BY + 1, z) in seen, ("a room out of reach", k)
    assert all(c in air and c[1] <= BY + 2 for c in seen), "one can leave the burrow"
    assert (niche[0], BY + 1, niche[1]) not in seen and (wall + 4, BY + 1, ez) not in seen
    free = reach({c: b for c, b in D.items() if c not in gate | up})
    assert (niche[0], BY + 1, niche[1]) in free and (wall + 4, BY + 1, ez) in free
    for a, b in tunnels():  # who hunts goes straight from one room to the next
        (x1, z1, _), (x2, z2, _) = R[a], R[b]
        for k in range(41):
            c = (math.floor(x1 + 0.5 + (x2 - x1) * k / 40), math.floor(z1 + 0.5 + (z2 - z1) * k / 40))
            assert (c[0], BY + 1, c[1]) in air and (c[0], BY + 2, c[1]) in air, ("a wall on the way", a, b)
    cx = g["x"]
    at = lambda x, z: (cx + x + 0.5, BY + 1, z + 0.5)
    g["noeuds"], g["suite"] = [at(x, z) for x, z, _ in R], table
    g["bobines"] = [at(*R[k][:2]) for k in SPOOLS]
    edges = {(min(e), max(e)) for e in zip(thread, thread[1:])}  # the thread, stretched from room to room
    g["fil"] = [(at(*R[a][:2]), at(*R[b][:2])) for a, b in sorted(edges)] + [(at(ex, ez), at(wall + 4, ez))]
    g["chute"], g["sortie"] = ENTRY, at(wall + 4, ez)
    span = lambda s: (cx + min(c[0] for c in s), min(c[1] for c in s), min(c[2] for c in s), cx + max(c[0] for c in s), max(c[1] for c in s), max(c[2] for c in s))  # fmt: skip
    g["niche"], g["racines"] = dict(at=at(*niche), front=at(niche[0], front - 1), gate=span(gate)), span(up)
    xs, zs = [c[0] for c in D], [c[2] for c in D]
    print(f"terrier: {len(seen)} places to stand, {len(D)} blocks, thread {len(red)}")
    return cx + min(xs), min(zs), cx + max(xs), max(zs)


if __name__ == "__main__":
    terrier(dict(x=0), {})
