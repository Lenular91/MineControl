"""Elytra race: the way through the air, and the flight itself, computed as the game does it.

A course is a curve through a few points; the ground of the maps (vallee.py, dragon.py) is shaped around it.
``fly`` sends a glider down the course: the build stops when a ring cannot be reached or a wall is in the way.
"""

import json
import math
from pathlib import Path

from decor import BEAM, RED, gate, ring, waiting_room

FULL = set(json.loads(Path(__file__).with_name("solid.json").read_text()))  # what one cannot see through
G = 0.08  # gravity, by tick
PUSH = 0.55  # speed that a golden ring adds, where one looks (blocks by tick)
LIFT = (0.8, 1.6)  # what a rising wind adds: forwards, upwards
RISE = 2.0  # the same in a shaft: straight up
TOP = (1.4, 1.6)  # over a shaft, to who is stopped
LAUNCH = 1.2  # as the wings open, from the stage
BACK = 2.0  # the same from a ring one comes back to
BOUND = (2.6, 1.9)  # and from a rising wind one comes back to


def curve(points, step=1.0):
    """The smooth curve through (x, y, z) points, one place for each « step »; and where each point falls."""
    P = [points[0], *points, points[-1]]
    out, at = [], []
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1 : i + 3]
        at.append(len(out))
        n = max(2, int(math.dist(b, c) * 4))
        for k in range(n):
            t = k / n
            q = tuple(
                0.5
                * (
                    2 * b[j]
                    + (c[j] - a[j]) * t
                    + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t * t
                    + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t**3
                )
                for j in range(3)
            )
            if not out or math.dist(q, out[-1]) >= step:
                out.append(q)
    at.append(len(out))
    out.append(tuple(map(float, points[-1])))
    return out, at


def polar(turn, far, y):
    """A place around the middle: degrees from the north, clockwise."""
    a = math.radians(turn)
    return far * math.sin(a), y, -far * math.cos(a)


def look(yaw, pitch):
    y, p = math.radians(yaw), math.radians(pitch)
    return -math.sin(y) * math.cos(p), -math.sin(p), math.cos(y) * math.cos(p)


def glide(v, yaw, pitch):
    """One tick of the game's own flight."""
    x, y, z = v
    lx, _, lz = look(yaw, pitch)
    p = math.radians(pitch)
    flat, speed = math.hypot(lx, lz), math.hypot(x, z)
    lift = math.cos(p) ** 2
    y += G * (-1 + lift * 0.75)
    if y < 0 and flat > 0:
        d = y * -0.1 * lift
        x, y, z = x + lx * d / flat, y + d, z + lz * d / flat
    if p < 0 and flat > 0:
        d = speed * -math.sin(p) * 0.04
        x, y, z = x - lx * d / flat, y + d * 3.2, z - lz * d / flat
    if flat > 0:
        x += (lx / flat * speed - x) * 0.1
        z += (lz / flat * speed - z) * 0.1
    return x * 0.99, y * 0.98, z * 0.99


def angle(a, b):
    """Yaw from a to b."""
    return math.degrees(math.atan2(-(b[0] - a[0]), b[2] - a[2]))


# Who comes back to a ring has no speed: a stronger push than for who crosses it
AGAIN = {None: "relance", "or": "relance", "vent": "bond"}


def pushed(kind, yaw, pitch):
    """The speed that a ring gives."""
    l = look(yaw, pitch)
    return {
        "or": tuple(c * PUSH for c in l),
        "vent": (l[0] * LIFT[0], LIFT[1], l[2] * LIFT[0]),
        "cime": (l[0] * TOP[0], TOP[1], l[2] * TOP[0]),
        "bond": (l[0] * BOUND[0], BOUND[1], l[2] * BOUND[0]),
        "puits": (0, RISE, 0),
        None: tuple(c * LAUNCH for c in l),
        "relance": tuple(c * BACK for c in l),
    }[kind]


def way_out(way, k):
    """Where a shaft lets out."""
    return angle(way[k], next(q for q in way[k:] if math.dist(q[::2], way[k][::2]) > 14))


def fly(way, gates, solid=lambda x, y, z: False, most=4000, kind=None, yaw=None, back=False):
    """Sends a glider along ``way``. ``gates``: (index on the way, « or », « vent », « puits » or None).

    « kind » and « yaw »: the ring it leaves from. Returns the ticks at which it went through each gate, and its
    track."""
    pos = way[0]
    yaw = angle(way[0], way[8]) if yaw is None else yaw
    v = pushed(AGAIN.get(kind, kind) if back else kind, yaw, 0)
    near, track, passed = 0, [], []
    for tick in range(most):
        near = min(range(near, min(near + 12, len(way))), key=lambda i: math.dist(way[i], pos))
        aim = way[min(near + 16, len(way) - 1)]
        turn = (angle(pos, aim) - yaw + 180) % 360 - 180
        last = gates[len(passed) - 1][1] if passed else kind
        shaft = aim[1] - pos[1] > 9 and last == "puits"
        yaw += max(-9, min(9, turn))
        best = None
        for pitch in range(-45, 61, 5):
            p, u = pos, v
            for _ in range(12):
                u = glide(u, yaw, pitch)
                p = tuple(a + b for a, b in zip(p, u))
            if shaft:
                miss = 2 * math.hypot(aim[0] - p[0], aim[2] - p[2]) - p[1]
            else:
                ahead = range(near, min(near + 60, len(way)))
                i = min(ahead, key=lambda i: math.hypot(way[i][0] - p[0], way[i][2] - p[2]))
                miss = ((way[i][1] - p[1]) / 4) ** 2 - 0.12 * (i - near) - 5 * math.dist(u, (0, 0, 0))
            if best is None or miss < best[0]:
                best = miss, pitch
        v = glide(v, yaw, best[1])
        pos = tuple(a + b for a, b in zip(pos, v))
        track.append((*pos, math.dist(v, (0, 0, 0))))
        assert not solid(*map(math.floor, pos)), ("a wall in the way", tick, pos, near)
        while len(passed) < len(gates) and (
            gates[len(passed)][0] <= near or math.dist(way[gates[len(passed)][0]], pos) < 6
        ):
            i, what = gates[len(passed)]
            passed.append((tick, round(math.dist(way[i], pos), 1), round(math.dist(v, (0, 0, 0)), 2)))
            if what in STILL:
                pos = (way[i][0], pos[1], way[i][2])
            if what == "cime":  # the rules turn one to the way out
                yaw = way_out(way, i)
            if what:  # added to the speed one has, but in a shaft: there one is stopped first
                push = pushed(what, yaw, best[1])
                v = push if what in STILL else tuple(a + b for a, b in zip(v, push))
        if len(passed) == len(gates):
            return passed, track
    raise AssertionError(("the glider never arrives", passed, pos))


# ---------------------------------------------------------------------- what the maps share
KINDS = {
    1: None,
    2: "or",
    3: "vent",
    4: "puits",
    5: "cime",
}  # « cime »: a wind over a shaft, its ring lies down
BLUE = ("light_blue_concrete", "sea_lantern")
LIGHTS = {"or": ("gold_block", "ochre_froglight"), "vent": BLUE, "cime": BLUE}
STILL = ("puits", "cime")  # there, one is stopped before the push: it always throws as high
HOLE = 7  # inner radius of a ring


def gates(way, at, points):
    """(index on the way, kind, yaw) of each ring."""
    out = []
    for i, p in enumerate(points):
        if p[3]:
            k = at[i]
            if KINDS[p[3]] in STILL:  # straight up: turned to where the shaft lets out
                turn = way_out(way, k)
            else:
                turn = angle(way[max(0, k - 5)], way[min(len(way) - 1, k + 5)])
            out.append((k, KINDS[p[3]], turn))
    return out


def hoops(B, way, at, points, colour, light):
    """Every ring of a map."""
    for k, kind, yaw in gates(way, at, points):
        hoop(B, way[k], yaw, kind, colour, light)


def tube(way, radius):
    """The cells around a line: radius(i) of each of its places."""
    out = set()
    for i, (x, y, z) in enumerate(way):
        r = radius(i)
        n = math.ceil(r)
        cx, cy, cz = math.floor(x), math.floor(y), math.floor(z)
        for a in range(-n, n + 1):
            for b in range(-n, n + 1):
                left = r * r - a * a - b * b
                if left >= 0:
                    c = int(math.sqrt(left))
                    out.update((cx + a, cy + k, cz + b) for k in range(-c, c + 1))
    return out


def hoop(B, at, yaw, kind, colour, light):
    """A ring to fly through, standing across the way. In a shaft there is none: its wall tells the way."""
    if kind == "puits":
        return
    colour, light = LIGHTS.get(kind, (colour, light))
    dx, _, dz = look(yaw, 0)
    cx, cy, cz = map(math.floor, at)
    n = HOLE + 3
    if kind == "cime":
        for x, z in ring(HOLE + 3, 0.7):
            spoke = round(math.degrees(math.atan2(z, x))) % 45
            B[cx + x, cy - 6, cz + z] = light if min(spoke, 45 - spoke) < 8 else colour
        return
    for x in range(-n, n + 1):
        for z in range(-n, n + 1):
            if abs(x * dx + z * dz) > 0.62:
                continue
            side = x * -dz + z * dx
            for y in range(-n, n + 1):
                if HOLE + 0.4 <= math.hypot(side, y) < HOLE + 1.7:
                    spoke = round(math.degrees(math.atan2(y, side))) % 45
                    B[cx + x, cy + y, cz + z] = light if min(spoke, 45 - spoke) < 8 else colour


def great_gate(B, x, y, z, w, h, yaw):
    """A torii as high as a tower: (w, h) from the middle to a post, and up to its beam; one flies through it towards « yaw »."""
    D = {}
    for s in (-1, 1):
        for k in range(h):
            for p in (-1, 0, 1):
                for q in (-1, 0, 1):
                    lean = round((h - k) / 9) * s
                    D[s * w + p + lean, k, q] = "polished_blackstone" if k < 4 else "red_concrete"
    for p in range(-w - 9, w + 10):
        bend = max(0, abs(p) - w) // 3
        for q in (-1, 0, 1):
            for k in (0, 1):
                D[p, h + bend + k, q] = "red_concrete"
        for q in (-2, -1, 0, 1, 2):
            D[p, h + bend + 2, q] = "deepslate_tiles"
        if abs(p) < w:
            for q in (0,):
                D[p, h - 7, q] = D[p, h - 8, q] = "red_concrete"
    for k in range(h - 6, h):
        for p in (-1, 0, 1):
            D[p, k, 0] = "gold_block"
    for p in (-w + 4, w - 4):
        D[p, h - 9, 0] = "iron_chain"
        for k in (10, 11, 12):
            D[p, h - k, 0] = "ochre_froglight"
    a = math.radians(yaw)
    for p in range(-w - 16, w + 17):  # turned to any side: each place asks the drawing what stands there
        for q in range(-w - 16, w + 17):
            u, v = round(p * math.cos(a) + q * math.sin(a)), round(-p * math.sin(a) + q * math.cos(a))
            if abs(v) < 3:
                for k in range(h + 9):
                    if (u, k, v) in D:
                        B[x + p, y + k, z + q] = D[u, k, v]


def around(way, until):
    """{half degree along the way: (radius, height)}, up to a degree."""
    out, last = {}, None
    for x, y, z in way:
        a = math.degrees(math.atan2(x, -z)) % 360
        while last is not None and a < last - 180:
            a += 360
        if a > until:
            break
        last = a
        out[round(a * 2)] = (math.hypot(x, z), y)
    keys = sorted(out)
    for p, q in zip(keys, keys[1:]):
        for k in range(p + 1, q):
            t = (k - p) / (q - p)
            out[k] = tuple(i + (j - i) * t for i, j in zip(out[p], out[q]))
    return out


# ---------------------------------------------------------------------- the start
STAGE = 271  # its floor
X1, X2, Z1, Z2 = 10, 26, -73, -57  # a wooden stage on tall pillars, over the void, as in Kiyomizu
ROOM = (-40, 281, -62)  # where one waits
LAPS = 2


def stage(B, low):
    """The stage from which everybody jumps. « low »: where its pillars may stop when they meet no ground."""
    for x in range(X1, X2 + 1):
        for z in range(Z1, Z2 + 1):
            edge = x in (X1, X2) or z in (Z1, Z2)
            for y in range(STAGE + 1, STAGE + 6):
                B.pop((x, y, z), None)
            B[x, STAGE, z] = (
                "stripped_dark_oak_wood" if edge else "spruce_planks" if z % 4 else "dark_oak_planks"
            )
            if x % 4 == 2 or z % 4 == 3:
                B[x, STAGE - 1, z] = f"{BEAM}[axis={'z' if x % 4 == 2 else 'x'}]"
    for x in range(X1, X2 + 1, 4):
        for z in range(Z1, Z2 + 1, 4):
            y = STAGE - 2
            while y > low and (x, y, z) not in B:
                B[x, y, z] = "stripped_mangrove_log"
                if (STAGE - y) % 6 == 0:  # cross beams
                    for k in range(1, 4):
                        if x < X2:
                            B.setdefault((x + k, y, z), "stripped_dark_oak_log[axis=x]")
                        if z < Z2:
                            B.setdefault((x, y, z + k), "stripped_dark_oak_log[axis=z]")
                y -= 1
    rail = {(x, z) for x in range(X1, X2 + 1) for z in (Z1, Z2)} | {(X1, z) for z in range(Z1, Z2 + 1)}
    for x, z in sorted(rail):
        tie = [
            f"{side}={'true' if (x + a, z + b) in rail else 'false'}"
            for side, a, b in (("east", 1, 0), ("north", 0, -1), ("south", 0, 1), ("west", -1, 0))
        ]
        tall = x % 4 == 2 and z in (Z1, Z2)
        B[x, STAGE + 1, z] = RED if tall else f"mangrove_fence[{','.join(tie)}]"
        if tall:
            B[x, STAGE + 2, z] = "lantern"
    gate(B, X1 - 1, STAGE + 1, (Z1 + Z2) // 2, 5, 8, 1)


def opened(g, B, way, at, points, clear, low):
    """What the rules need, once a map is drawn: its rings, the stage, the room. Moves it to its place."""
    turns = gates(way, at, points)
    seats = waiting_room(B, *ROOM, g["glass"])
    cx, middle = g["x"], (Z1 + Z2) // 2
    g["laps"], g["low"], g["terrace"] = LAPS, low, STAGE
    g["rings"] = [
        dict(
            x=round(way[k][0] + cx, 2),
            y=round(way[k][1], 2),
            z=round(way[k][2], 2),
            yaw=round(yaw, 1),
            kind=kind,
        )
        for k, kind, yaw in turns
    ]
    g["starts"] = [(cx + 13 + 2 * r, STAGE + 1, middle + a, -90) for r in range(5) for a in (-5, -2, 2, 5)]
    g["shutter"] = (cx + X2, STAGE + 1, Z1 + 1, cx + X2, STAGE + 3, Z2 - 1)
    g["wait"] = (cx + seats[3][0], seats[3][1], seats[3][2])
    g["look"] = (180, 20)
    g["sign"] = (cx + X1 + 1.5, STAGE + 4.6, middle + 0.5)
    g["checks"] = [(cx + X2 - 2, STAGE + 1, middle, -90, low)]
    flown(B, points, turns)
    full = {c for c, b in B.items() if b.split("[")[0] in FULL}
    sides = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
    unseen = {c for c in full if all((c[0] + a, c[1] + k, c[2] + b) in full for a, k, b in sides)}
    print("  hollow:", len(unseen), "blocks that nobody sees are left out")
    return {(x + cx, y, z): b for (x, y, z), b in B.items() if (x, y, z) not in unseen}


SOFT = ("water", "petals", "short_grass", "fern", "lantern", "vine", "light[", "bush")


def flown(B, points, turns):
    """Flies the whole race, then from each ring as who comes back to it: the build stops when it cannot be done."""
    near = [(a, b, c) for a in (-1, 0, 1) for b in (0, 1) for c in (-1, 0, 1) if abs(a) + abs(c) < 2]

    def solid(x, y, z):
        return any(
            (x + a, y + b, z + c) in B and not any(s in B[x + a, y + b, z + c] for s in SOFT)
            for a, b, c in near
        )

    lap = [polar(a, r, y) for a, r, y, _ in points[1:]]  # the first one only bends the way
    kinds = [KINDS.get(p[3]) for p in points[1:]]
    edge = (X2 + 1.5, STAGE + 1.5, (Z1 + Z2) / 2)
    line, at = curve([edge, *lap, *lap, *lap[:4]])
    marks = [(at[1 + i], kinds[i % len(lap)]) for i in range(LAPS * len(lap)) if points[1 + i % len(lap)][3]]
    passed, track = fly(line, marks, solid)
    bounds(line, turns, marks, passed, track)
    n = len(marks) // LAPS
    for i in range(n):  # from the second lap, whose ways in and out are whole
        k, kind = marks[i] if i else marks[n]
        ahead = [(m - k, what) for m, what in (marks[i + 1 :] if i else marks[n + 1 :])[:2]]
        start = (line[k][0], line[k][1] - 0.5, line[k][2])
        fly([start, *line[k + 1 :]], ahead, solid, kind=kind, yaw=turns[i][2], back=True)
    print("  two laps in", round(passed[-1][0] / 20, 1), "s, top speed", round(max(t[3] for t in track), 2))


def bounds(line, turns, marks, passed, track):
    """Goes through each ring as the rules measure it, and never through the ball that says « missed »."""
    before = 0
    for j, (tick, *_) in enumerate(passed):
        (k, kind), yaw = marks[j], turns[j % len(turns)][2]
        x, y, z = line[k]
        here = track[before : tick + 6]
        reach = min(math.dist((x, y, z), t[:3]) for t in here)
        assert reach < (DEEP if kind == "puits" else NEAR) - 1, ("too far from a ring", j, reach)
        off = missed(dict(x=x, y=y, z=z, yaw=yaw, kind=kind))
        if off:
            first = min(m for m, t in enumerate(here) if math.dist((x, y, z), t[:3]) < NEAR)
            assert all(math.dist(off[0], t[:3]) > off[1] for t in here[:first]), ("in the ball of ring", j)
        before = tick


# ---------------------------------------------------------------------- what tells that a ring was crossed, or not
NEAR = HOLE + 1.4  # from the middle of a ring, what is through it
BEHIND = 22  # radius of the ball of air behind a ring where nobody can be before crossing it
DEEP = 11  # the same as NEAR in a shaft, that has no ring


def beyond(ring, far):
    """The place « far » blocks after a ring."""
    dx, _, dz = look(ring["yaw"], 0)
    return ring["x"] + dx * far, ring["y"], ring["z"] + dz * far


def missed(ring):
    """The ball of air that tells who went past a ring: (middle, radius); None in a shaft."""
    return None if ring["kind"] == "puits" else (beyond(ring, NEAR + BEHIND + 1), BEHIND)
