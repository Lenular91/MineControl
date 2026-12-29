"""Creatures made of bones: their models for the players' pack, and the functions that move them.

A creature is drawn as one looks at it: x towards its own left, y up, z the way it faces, sixteen to a block, its
feet on zero. Each bone is an ``item_display`` that rides an invisible one, the root, which the game moves like any
entity. The poses are worked out here, for each size; the client draws what is between two of them.

The game says nothing to the creature: it walks when its root moves, runs when it moves fast, and rests otherwise
(« modele/tic »). Only a pose that means something is asked for, with the score ``mj_mo_a`` on the root.
"""

import json
import math
from dataclasses import dataclass, field
from random import Random

FACES = {"front": "north", "back": "south", "right": "east", "left": "west", "up": "up", "down": "down"}
SHEET = 256  # dots of a side of the largest picture
JUMP = 150  # more than that in a tick: it was carried there


@dataclass
class Box:
    a: tuple
    b: tuple
    paint: object
    turn: tuple | None = None  # axis, angle (a multiple of 22.5), around which point
    fine: float = 1  # dots to a sixteenth of a block
    skip: tuple = ()


@dataclass
class Bone:
    parent: str | None
    pivot: tuple
    boxes: list
    glow: int = 0  # seen in the dark, as a block with this light


@dataclass
class Move:
    """Poses that follow each other. every: ticks between two, or hundredths of a block if it is a step."""

    poses: list
    every: int
    step: bool = False
    once: bool = False  # the last one stays


@dataclass
class Creature:
    name: str
    bones: dict
    moves: dict  # repos, marche, court, then those that are asked for
    sizes: tuple = (1,)
    shadow: float = 0.5
    runs: int = 22  # hundredths of a block in a tick: from there on it runs
    asked: dict = field(init=False)

    def __post_init__(self):
        self.asked = {k: n for n, k in enumerate(self.moves, 1)}


# ---------------------------------------------------------------------- the pictures
def mix(a, b, t):
    return tuple(round(p + (q - p) * t) for p, q in zip(a, b))


def stuff(col, grain=0.12, streak=0.0, low=0.0, stain=None, ragged=0, edge=0.12, seed=1):
    """A cloth, a skin, hair: grain, vertical streaks, darker below, a stain that climbs, a torn hem."""

    def paint(face, w, h):
        r = Random(f"{seed}{face}{w}{h}{col}")
        lines = [r.random() for _ in range(w)]
        if ragged and face == "down":
            return {}
        # a thin side goes as far up as the hem can be torn, or it would hang alone in the air
        torn = (
            [r.randrange(ragged + 1) if w > 2 else ragged for _ in range(w)]
            if ragged and face != "up"
            else [0] * w
        )
        out = {}
        for x in range(w):
            for y in range(h):
                if y >= h - torn[x]:
                    continue
                shade = grain * r.random() + streak * lines[x] + low * y / h
                shade += edge if x in (0, w - 1) and w > 2 else 0
                shade += {"back": 0.06, "down": 0.3, "up": -0.04}.get(face, 0)
                c = mix(col, stain, max(0, (y / h - 0.45) * 1.6) * (0.6 + 0.4 * r.random())) if stain else col
                out[x, y] = mix(c, (4, 3, 8), min(0.85, max(0, round(shade / 0.05) * 0.05)))
        return out

    return paint


def over(base, dots, face="front"):
    """Something drawn on one face: {(x, y): colour or None}, or a function of its size."""

    def paint(f, w, h):
        out = base(f, w, h)
        if f == face:
            for at, c in (dots(w, h) if callable(dots) else dots).items():
                if c is None:
                    out.pop(at, None)
                elif at[0] < w and at[1] < h:
                    out[at] = c
        return out

    return paint


def mirrored(base):
    """The same picture seen in a mirror, for the other hand."""
    other = {"left": "right", "right": "left"}

    def paint(face, w, h):
        dots = base(other.get(face, face), w, h)
        return {(w - 1 - x, y): c for (x, y), c in dots.items()}

    return paint


def drawn(text, colours):
    """Dots from lines of letters; a space changes nothing, « . » is a hole."""
    return {
        (x, y): colours.get(c)
        for y, line in enumerate(text.strip("\n").split("\n"))
        for x, c in enumerate(line)
        if c != " "
    }


# ---------------------------------------------------------------------- what has two sides
def flip(box):
    """The same box on the other side."""
    (x1, y1, z1), (x2, y2, z2) = box.a, box.b
    turn = box.turn and (
        box.turn[0],
        box.turn[1] * (1 if box.turn[0] == "x" else -1),
        (-box.turn[2][0], *box.turn[2][1:]),
    )
    return Box((-x2, y1, z1), (-x1, y2, z2), mirrored(box.paint), turn, box.fine, box.skip)


def pair(name, parent, pivot, boxes, glow=0):
    """A joint on each side. parent: of the left one; its mirror hangs from the mirror of that one."""
    other = parent[:-2] + "_d" if parent and parent.endswith("_g") else parent
    return {
        f"{name}_g": Bone(parent, pivot, boxes, glow),
        f"{name}_d": Bone(other, (-pivot[0], *pivot[1:]), [flip(b) for b in boxes], glow),
    }


def both(name, rx=0, ry=0, rz=0, rx_d=None):
    """The same turn on each side; rx_d: another swing on the right."""
    return {f"{name}_g": (rx, ry, rz), f"{name}_d": (rx if rx_d is None else rx_d, -ry, -rz)}


def cycle(n, pose):
    """n poses of a step; pose(s, c): the sine and the cosine of where it is."""
    return [pose(math.sin(2 * math.pi * k / n), math.cos(2 * math.pi * k / n)) for k in range(n)]


# ---------------------------------------------------------------------- the models
def size_of(box, face):
    dx, dy, dz = (q - p for p, q in zip(box.a, box.b))
    w, h = {"front": (dx, dy), "back": (dx, dy), "right": (dz, dy), "left": (dz, dy)}.get(face, (dx, dz))
    return max(1, round(w * box.fine)), max(1, round(h * box.fine))


def pack(places):
    """The corner of each rectangle on the smallest square picture that holds them all."""
    order = sorted(range(len(places)), key=lambda k: (-places[k][1], -places[k][0]))
    for side in (16, 32, 64, 128, SHEET):
        out, x, y, tall = {}, 0, 0, 0
        for k in order:
            w, h = places[k]
            if x + w > side:
                x, y, tall = 0, y + tall, 0
            if w > side or y + h > side:
                break
            out[k] = (x, y)
            x, tall = x + w, max(tall, h)
        else:
            return side, out
    raise ValueError("too many faces for one picture")


def sculpt(creature):
    """The picture, and a model for each bone."""
    from PIL import Image

    faces, seen = [], {}
    for name, bone in creature.bones.items():
        for j, box in enumerate(bone.boxes):
            for face in FACES:
                dots = {} if face in box.skip else box.paint(face, *size_of(box, face))
                if dots:
                    faces.append((name, j, face, dots, size_of(box, face)))
    # the same picture twice is only stored once
    keys = [(size, tuple(sorted(dots.items()))) for *_, dots, size in faces]
    single = list(dict.fromkeys(keys))
    side, corners = pack([size for size, _ in single])
    im = Image.new("RGBA", (side, side))
    for k, (_, dots) in enumerate(single):
        for (x, y), c in dots:
            im.putpixel((corners[k][0] + x, corners[k][1] + y), (*c[:3], 255))
    where = {key: corners[k] for k, key in enumerate(single)}
    for (name, j, face, _, (w, h)), key in zip(faces, keys):
        u, v = where[key]
        s = 16 / side
        seen[name, j, face] = [round(q * s, 4) for q in (u, v, u + w, v + h)]
    picture = f"minijeux:item/monstre/{creature.name}"
    models = {}
    for name, bone in creature.bones.items():
        elements = []
        for j, box in enumerate(bone.boxes):
            (x1, y1, z1), (x2, y2, z2) = (tuple(p - q for p, q in zip(c, bone.pivot)) for c in (box.a, box.b))
            corner = (
                (8 - x2, y1 + 8, 8 - z2),
                (8 - x1, y2 + 8, 8 - z1),
            )  # a display shows its item turned round
            if not all(-16 <= q <= 32 for c in corner for q in c):
                raise ValueError(f"{creature.name}.{name}: a box is too far from its joint: {corner}")
            element = {
                "from": [round(q, 3) for q in corner[0]],
                "to": [round(q, 3) for q in corner[1]],
                "faces": {
                    there: {"uv": seen[name, j, face], "texture": "#t"}
                    for face, there in FACES.items()
                    if (name, j, face) in seen
                },
            }
            if box.turn:
                axis, angle, around = box.turn
                x, y, z = (p - q for p, q in zip(around, bone.pivot))
                element["rotation"] = {
                    "origin": [round(8 - x, 3), round(y + 8, 3), round(8 - z, 3)],
                    "axis": axis,
                    "angle": angle if axis == "y" else -angle,
                }
            elements.append(element)
        models[name] = {"textures": {"t": picture, "particle": picture}, "elements": elements}
    return im, models


def files(creatures, light_file):
    """path -> picture or JSON, for the pack."""
    out = {}
    for c in creatures:
        im, models = sculpt(c)
        out[f"assets/minijeux/textures/item/monstre/{c.name}.png"] = light_file(im)
        for bone, model in models.items():
            at = f"monstre/{c.name}_{bone}"
            out[f"assets/minijeux/models/{at}.json"] = model
            out[f"assets/minijeux/items/{at}.json"] = {
                "model": {"type": "minecraft:model", "model": f"minijeux:{at}"}
            }
    return out


# ---------------------------------------------------------------------- the poses
def times(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    )


def turned(rx, ry, rz):
    """Around x first (a limb swings), then z (it opens), then y."""
    q = (0, 0, 0, 1)
    for angle, axis in ((rx, 0), (rz, 2), (ry, 1)):
        half = math.radians(angle) / 2
        one = [0, 0, 0, math.cos(half)]
        one[axis] = math.sin(half)
        q = times(one, q)
    return q


def spin(q, v):
    x, y, z, _ = times(times(q, (*v, 0)), (-q[0], -q[1], -q[2], q[3]))
    return x, y, z


def stand(creature, pose):
    """bone -> (where its joint is, how it is turned). pose: bone -> (rx, ry, rz[, dx, dy, dz])."""
    out = {}
    for name, bone in creature.bones.items():  # a parent comes before its children
        rx, ry, rz, *shift = (*pose.get(name, (0, 0, 0)),)
        dx, dy, dz = shift or (0, 0, 0)
        own = turned(rx, ry, rz)
        if bone.parent is None:
            at, q = tuple(p + d for p, d in zip(bone.pivot, (dx, dy, dz))), own
        else:
            there, held = out[bone.parent]
            arm = [p - o + d for p, o, d in zip(bone.pivot, creature.bones[bone.parent].pivot, (dx, dy, dz))]
            at, q = tuple(p + d for p, d in zip(there, spin(held, arm))), times(held, own)
        out[name] = at, q
    return out


number = lambda v: f"{round(v, 3) + 0:g}f"
row = lambda values: "[" + ",".join(map(number, values)) + "]"


def label(creature, size):
    return f"{creature.name}_{round(size * 100)}"


def nbt(creature, size, tags=(), yaw="0", parts=(), more=""):
    """What « summon item_display » needs. tags: those of the root; parts: those of each bone."""
    pose = stand(creature, next(iter(creature.moves.values())).poses[0])
    quote = lambda names: ",".join(json.dumps(t) for t in names)
    riders = [
        f'{{id:"minecraft:item_display",Tags:[{quote((*parts, "mj_mo_os", f"mj_mo_{name}"))}],teleport_duration:2,'
        f"Rotation:[{yaw}f,0f],"
        + (f"brightness:{{sky:0,block:{bone.glow}}}," if bone.glow else "")
        + f'item:{{id:"minecraft:paper",count:1,components:{{"minecraft:item_model":"minijeux:monstre/{creature.name}_{name}"}}}},'
        f"transformation:{{left_rotation:{row(pose[name][1])},right_rotation:[0f,0f,0f,1f],"
        f"translation:{row(v * size / 16 for v in pose[name][0])},scale:{row([size] * 3)}}}}}"
        for name, bone in creature.bones.items()
    ]
    return (
        f"{{Tags:[{quote((*tags, 'mj_mo', f'mj_mo_{label(creature, size)}'))}],teleport_duration:2,"
        f"Rotation:[{yaw}f,0f],shadow_radius:{creature.shadow * size:.2f}f,{more}Passengers:[{','.join(riders)}]}}"
    )


def functions(creatures, NS):
    """name -> lines, for the data pack."""
    call = lambda name: f"function {NS}:modele/{name}"
    everyone = [(c, size) for c in creatures for size in c.sizes]
    out = {
        "modele/tic": [  # as the root, every tick
            "execute store result score #x mj_n run data get entity @s Pos[0] 100",
            "execute store result score #z mj_n run data get entity @s Pos[2] 100",
            "scoreboard players operation #v mj_n = #x mj_n",
            "scoreboard players operation #v mj_n -= @s mj_mo_x",
            "execute if score #v mj_n matches ..-1 run scoreboard players operation #v mj_n *= #-1 mj_n",
            "scoreboard players operation #u mj_n = #z mj_n",
            "scoreboard players operation #u mj_n -= @s mj_mo_z",
            "execute if score #u mj_n matches ..-1 run scoreboard players operation #u mj_n *= #-1 mj_n",
            "scoreboard players operation #v mj_n > #u mj_n",
            "scoreboard players operation @s mj_mo_x = #x mj_n",
            "scoreboard players operation @s mj_mo_z = #z mj_n",
            f"execute if score #v mj_n matches {JUMP}.. run scoreboard players set #v mj_n 0",
            "execute on passengers run rotate @s ~ ~",
            # it stops for good after some ticks: a step is not a halt
            "execute if score #v mj_n matches 1.. run scoreboard players set @s mj_mo_r 6",
            "execute if score @s mj_mo_r matches 1.. run scoreboard players remove @s mj_mo_r 1",
            "scoreboard players set #a mj_n 1",
            "execute if score @s mj_mo_r matches 1.. run scoreboard players set #a mj_n 2",
            "scoreboard players add @s mj_mo_t 1",
            "scoreboard players operation @s mj_mo_d += #v mj_n",
            *[
                f"execute if entity @s[tag=mj_mo_{label(c, size)}] run return run {call(f'{label(c, size)}/tic')}"
                for c, size in everyone
            ],
        ]
    }
    for c, size in everyone:
        me = label(c, size)
        out[f"modele/{me}/tic"] = [
            f"execute if score #v mj_n matches {c.runs}.. run scoreboard players set #a mj_n 3",
            "execute if score @s mj_mo_a matches 1.. run scoreboard players operation #a mj_n = @s mj_mo_a",
            f"execute unless score @s mj_mo_k = #a mj_n run return run {call(f'{me}/change')}",
            *[
                f"execute if score #a mj_n matches {n} if score @s mj_mo_{'d' if m.step else 't'} matches "
                f"{round(m.every * (size if m.step else 1))}.. run {call(f'{me}/{k}')}"
                for k, (m, n) in ((k, (m, c.asked[k])) for k, m in c.moves.items())
                if len(m.poses) > 1
            ],
        ]
        out[f"modele/{me}/change"] = [
            "scoreboard players operation @s mj_mo_k = #a mj_n",
            "scoreboard players set @s mj_mo_f -1",
            *[
                f"execute if score #a mj_n matches {c.asked[k]} run return run {call(f'{me}/{k}')}"
                for k in c.moves
            ],
        ]
        for k, m in c.moves.items():
            last = len(m.poses) - 1
            out[f"modele/{me}/{k}"] = [
                "scoreboard players set @s mj_mo_t 0",
                "scoreboard players set @s mj_mo_d 0",
                *([f"execute if score @s mj_mo_f matches {last} run return 0"] if m.once else []),
                "scoreboard players add @s mj_mo_f 1",
                *(
                    []
                    if m.once
                    else [
                        f"execute if score @s mj_mo_f matches {last + 1}.. run scoreboard players set @s mj_mo_f 0"
                    ]
                ),
                *[
                    f"execute if score @s mj_mo_f matches {f} run return run {call(f'{me}/{k}_{f}')}"
                    for f in range(last + 1)
                ],
            ]
            before = stand(c, m.poses[-1])
            for f, pose in enumerate(m.poses):
                now = stand(c, pose)
                # the first pose may follow another move: everything is said again
                moved = [b for b in c.bones if f == 0 or now[b] != before[b]]
                lasts = 3 if m.step else min(m.every, 20)
                out[f"modele/{me}/{k}_{f}"] = [
                    f"execute on passengers if entity @s[tag=mj_mo_{b}] run data merge entity @s "
                    f"{{start_interpolation:0,interpolation_duration:{lasts},transformation:{{"
                    f"translation:{row(v * size / 16 for v in now[b][0])},left_rotation:{row(now[b][1])}}}}}"
                    for b in moved
                ]
                before = now
    return out


LOAD = [f"scoreboard objectives add mj_mo_{k} dummy" for k in "xzatdkfr"] + [
    "scoreboard players set #-1 mj_n -1"
]
