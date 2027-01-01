"""The models of the founder's victory effect (ADR 0084): two dragons of Japan, and the crown they bring.

A dragon is a head, a tail and a body of links, laid along a helix around the winner. A helix that turns while it
climbs slides along itself: moving and turning the root is enough for the whole dragon to follow its own path. Its
links also sway, a wave that runs from the head to the tail (« wave »).
"""

import math
from random import Random

from lobby.ailes import board
from outils.regles.sculpture import Bone, Box, Creature, Move, flip, mix, row, turned

IVORY, GOLD, DEEP, EMBER = (255, 246, 214), (255, 200, 72), (214, 130, 30), (150, 70, 22)
ROSE, PINK, PLUM, PALE = (255, 122, 170), (232, 72, 134), (142, 28, 96), (255, 222, 236)
NIGHT, WHITE = (34, 14, 40), (255, 255, 255)
# scales: light, middle, dark; then the belly, and the mane: light, dark
COATS = {
    "or": ((255, 224, 120), (246, 178, 52), (196, 108, 24), IVORY, ROSE, PLUM),
    "rose": ((255, 176, 208), (240, 98, 152), (168, 36, 104), PALE, GOLD, DEEP),
}


# ---------------------------------------------------------------------- what they are painted with
def scales(coat, seed=1):
    light, middle, dark, belly = coat[:4]

    def paint(face, w, h):
        r = Random(f"{seed}{face}{w}{h}{middle}")
        out = {}
        for x in range(w):
            for y in range(h):
                if face == "down":  # wide plates
                    col = mix(belly, dark, 0.32 if y % 3 == 2 else 0)
                else:  # rows of round scales, each one lying over the next
                    a = (x + 2 * (y // 2 % 2)) % 4
                    col = mix(middle, dark, 0.6) if y % 2 and a in (0, 3) else middle
                    col = mix(middle, light, 0.7) if not y % 2 and a in (1, 2) else col
                    if face == "up" and abs(2 * x - w + 1) < 2:
                        col = mix(col, dark, 0.5)
                    if face in ("left", "right") and y >= h - 2:
                        col = mix(belly, dark, 0.14)
                out[x, y] = mix(col, NIGHT, r.choice((0, 0, 0.07)))
        return out

    return paint


def plain(col, dark=NIGHT, low=0.25):
    def paint(face, w, h):
        r = Random(f"{face}{w}{h}{col}")
        shade = {"down": 0.25, "back": 0.1}.get(face, 0)
        return {
            (x, y): mix(col, dark, round((shade + low * y / h) * 12) / 12 + r.choice((0, 0, 0.05)))
            for x in range(w)
            for y in range(h)
        }

    return paint


def sheet(dots, at, x, thick=0.4):
    """A drawing {(along, up): colour} on a thin board seen from its left and its right; at: where its corner is."""
    a1, a2 = min(a for a, _ in dots), max(a for a, _ in dots) + 1
    b1, b2 = min(b for _, b in dots), max(b for _, b in dots) + 1

    def paint(face, w, h):
        return {((a2 - 1 - a) if face == "left" else (a - a1), b2 - 1 - b): c for (a, b), c in dots.items()}

    return Box(
        (x - thick / 2, at[0] + b1, at[1] + a1),
        (x + thick / 2, at[0] + b2, at[1] + a2),
        paint,
        skip=("front", "back", "up", "down"),
    )


def tongue(out, at, angle, long, wide, light, dark, bend=0.0):
    """A lock of the mane, on out {(x, y): colour}: it narrows and curls."""
    x, y, a = *at, math.radians(angle)
    steps = round(long * 2)
    for k in range(steps):
        t = k / steps
        half = wide * (1 - t) ** 0.7 / 2
        for s in range(-round(half * 2), round(half * 2) + 1):
            c = (round(x - math.sin(a) * s / 2), round(y + math.cos(a) * s / 2))
            rim = half > 0.6 and abs(s) >= half * 2 - 1
            out[c] = mix(light, dark, round(min(1, 0.6 * t + (0.5 if rim else 0)) * 8) / 8)
        x, y, a = x + math.cos(a) / 2, y + math.sin(a) / 2, a + math.radians(bend) / 2


# ---------------------------------------------------------------------- the dragon
def trunk(coat, long=12):
    skin, z = scales(coat), long / 2
    spine = {}
    for k in range(3):  # the crest
        tongue(spine, (4 * k - 3, 0), 118, 5.5, 3, *coat[4:], bend=9)
    return [
        Box((-4, -3, -z), (4, 3, z), skin),
        Box((-3, -4, -z), (3, 4, z), skin),
        sheet({c: v for c, v in spine.items() if c[1] >= -1}, (4, 0), 0),
    ]


def legs(coat):
    skin, claw = scales(coat, 2), plain(IVORY, EMBER, 0.1)
    one = [
        Box((3, -5, -3), (6.5, 1, 2), skin),
        Box((4.5, -9, -6), (7, -4, -3), skin, ("x", 22.5, (5.5, -5, -4))),
        Box((4, -10.5, -5), (7.6, -8.8, 0.5), plain(coat[1], coat[2])),
        *(Box((4 + 1.3 * k, -11, 0), (4.8 + 1.3 * k, -9.6, 2.6), claw) for k in range(3)),
    ]
    return trunk(coat) + one + [flip(b) for b in one]


def tail(coat):
    skin, tuft = scales(coat, 3), {}
    for angle, long in ((180, 15), (160, 13), (200, 13), (140, 9), (220, 9)):
        tongue(tuft, (2, 0), angle, long, 4, *coat[4:], bend=5 if angle < 180 else -5)
    return [Box((-3, -3, -2), (3, 3, 6), skin), Box((-2, -2, -5), (2, 2, -2), skin), sheet(tuft, (0, -3), 0)]


def head(coat):
    light, middle, dark, belly, mane, root = coat
    skin, bone = scales(coat, 4), plain(IVORY, EMBER, 0.45)

    def face_of(face, w, h):
        dots = skin(face, w, h)
        if face in ("left", "right"):  # the eye, wide open; columns count from the front
            for y, line in enumerate(("####", "wc#c", "#c#c"), 1):
                for x, c in enumerate(line, 2):
                    col = {"#": NIGHT, "w": WHITE, "c": (120, 255, 236)}[c]
                    dots[x if face == "left" else w - 1 - x, y] = col
        return dots

    def muzzle(face, w, h):
        dots = skin(face, w, h)
        if face == "front":
            for x in (1, w - 2):
                dots[x, 1] = NIGHT
        if face in ("left", "right"):  # the lip, and teeth under it
            for x in range(w):
                dots[x, h - 1] = WHITE if x % 2 else mix(dark, NIGHT, 0.4)
        return dots

    whisker, beard, cheek, crest = {}, {}, {}, {}
    tongue(whisker, (0, 0), 208, 21, 0.4, mane, root, bend=-3.5)  # it flows back, in the wind
    for k, long in enumerate((6, 9, 7)):
        tongue(beard, (2 * k, 0), -118 - 8 * k, long, 2.6, mane, root, bend=-4)
    for angle, long, y in ((226, 11, -3), (142, 11, 4), (208, 15, -2), (158, 15, 3), (182, 18, 0)):
        tongue(cheek, (0, y), angle, long, 3.6, mane, root, bend=3 if angle < 180 else -3)
    for k, angle in enumerate((172, 160, 146)):
        tongue(crest, (-5 + 3 * k, 1), angle, 15 - 2 * k, 3.4, mane, root, bend=3)
    side = [
        # a horn like a stag's, that goes back
        Box((2.6, 4, -4), (4.4, 6, 0), bone, ("x", 45, (3.5, 5, -1))),
        Box((2.8, 6.6, -11), (4.2, 8, -2.6), bone, ("x", 22.5, (3.5, 7, -3))),
        Box((3, 8.6, -7), (4, 12.4, -6), bone, ("x", -22.5, (3.5, 9, -6.5))),
        Box((3, 9.6, -14), (4, 10.6, -9.8), bone, ("x", 45, (3.5, 10, -10.4))),
        Box((3.4, 3, 1), (5.6, 4.8, 6), plain(dark)),  # the brow
        Box((4.6, 0, -5), (5.4, 4, -2), plain(mane, root), ("y", 22.5, (5, 2, -2))),  # an ear
        sheet(cheek, (0.5, -3), 5.2),
        sheet(whisker, (1.5, 13), 5.6),
    ]
    return [
        Box((-5, -3, -5), (5, 4, 6), face_of),
        Box((-4, -4, -6), (4, 5, 3), skin),
        Box((-3.5, -1.6, 6), (3.5, 2.6, 14), muzzle),
        Box((-2.6, 2.2, 10.4), (2.6, 3.8, 13.6), plain(middle, dark)),  # its nose
        Box((-3, -4.4, 2), (3, -2.6, 13), plain(middle, dark), ("x", 22.5, (0, -3, 2))),
        Box((-2, -2.8, 3), (2, -2.3, 12), plain((206, 40, 70)), ("x", 22.5, (0, -3, 2))),  # its tongue
        sheet(beard, (-6, 3), 0),
        sheet(crest, (4.5, -2), 0),
        *side,
        *(flip(b) for b in side),
    ]


def dragon(coat):
    parts = {"tete": head, "corps": trunk, "pattes": legs, "queue": tail}
    bones = {name: Bone(None, (0, 0, 0), draw(COATS[coat])) for name, draw in parts.items()}
    return Creature(f"dragon_{coat}", bones, {"repos": Move([{}], 20)})


# ---------------------------------------------------------------------- the crown
def crown():
    """Sixteen sides, eight points with their jewels, four arches, and a flower of cherry at the top."""
    R = 20

    def band(face, w, h):
        dots = {}
        for x in range(w):
            for y in range(h):
                rim = y in (0, h - 1)
                weave = (x + y) % 4 == 0 or (x - y) % 4 == 0
                col = IVORY if rim else mix(GOLD, DEEP, 0.75 if weave else 0.12)
                dots[x, y] = mix(col, EMBER, 0.12 if face == "back" else 0)
        return dots

    gold = lambda t=0.0: plain(mix(GOLD, DEEP, t), EMBER, 0.35)
    jewel = lambda col: plain(col, mix(col, NIGHT, 0.7), 0.7)
    red, blue, pearl = jewel((255, 60, 96)), jewel((110, 226, 255)), plain((255, 250, 246), ROSE, 0.4)

    def side(k):
        """What stands on a side, drawn in front, before it is turned."""
        out = [
            Box((-4.1, 0, R - 1.2), (4.1, 7, R + 0.6), band),
            Box((-4.4, -1, R - 1.6), (4.4, 0.6, R + 1.4), gold(0.3)),
            Box((-4.3, 6.4, R - 1.4), (4.3, 7.6, R + 1), gold()),
        ]
        if k % 2:
            return [
                *out,
                Box((-1.2, 7.4, R - 0.9), (1.2, 11, R + 0.3), gold(0.2)),
                Box((-1.3, 11, R - 1.5), (1.3, 13.4, R + 0.9), pearl),
                Box((-1, 2.6, R + 0.5), (1, 4.6, R + 1.5), pearl),
            ]
        return [
            *out,
            # a point like a lily: a stem, two leaves, a jewel in the middle
            Box((-1.6, 7.4, R - 0.9), (1.6, 18, R + 0.3), gold()),
            Box((-4, 10.6, R - 0.8), (4, 13.2, R + 0.2), gold(0.15)),
            Box((-4.6, 12.6, R - 0.8), (-2.6, 15.4, R + 0.2), gold(0.05)),
            Box((2.6, 12.6, R - 0.8), (4.6, 15.4, R + 0.2), gold(0.05)),
            Box((-1.4, 17, R - 1.6), (1.4, 19.8, R + 1), blue if k % 4 else red),
            Box((-1.2, 10.6, R + 0.2), (1.2, 13, R + 1), red if k % 4 else blue),
            Box((-2, 1.6, R + 0.5), (2, 5.4, R + 1.7), red if k % 4 else blue),
        ]

    def around(box, quarter, angle):
        """A box turned by quarters, then by the angle a model may have."""
        (x1, y1, z1), (x2, y2, z2) = box.a, box.b
        for _ in range(quarter):  # the front goes to the left
            x1, z1, x2, z2 = z1, -x2, z2, -x1
        return Box((x1, y1, z1), (x2, y2, z2), box.paint, angle and ("y", angle, (0, y1, 0)), box.fine)

    boxes = [around(b, k // 4, 22.5 * (k % 4) - 22.5) for k in range(16) for b in side(k + 1)]
    steps = 7
    for quarter in range(4):  # the arches, from a point to the middle
        for n in range(steps):
            a, b = (math.pi / 2 * (n + q) / steps for q in (0, 1))
            z1, z2 = R * math.cos(b) - 0.6, R * math.cos(a)
            y1, y2 = 12 + 10 * math.sin(a), 13.8 + 10 * math.sin(b)
            boxes.append(around(Box((-1.1, y1, z1), (1.1, y2, z2), gold(0.1 + 0.5 * (n % 2))), quarter, 0))
    petals = {}
    for k in range(5):
        a = math.radians(90 + 72 * k)
        for x in range(-9, 9):
            for y in range(-9, 9):
                u, v = x + 0.5 - 4.4 * math.cos(a), y + 0.5 - 4.4 * math.sin(a)
                along, off = u * math.cos(a) + v * math.sin(a), v * math.cos(a) - u * math.sin(a)
                notch = along > 2.4 and abs(off) < along - 2.4
                if (along / 4.2) ** 2 + (off / 3.1) ** 2 <= 1 and not notch:
                    far = math.hypot(x + 0.5, y + 0.5)
                    petals[x, y] = PINK if far < 2.8 else mix(ROSE, PALE, min(1, far / 9))
    for x, y in ((0, 0), (-1, 0), (0, -1), (-1, -1)):
        petals[x, y] = GOLD
    boxes += [
        Box((-2.4, 21.6, -2.4), (2.4, 23.4, 2.4), gold(0.3)),
        board(petals, (0, 32, 0), 0, 1.2),
    ]
    lift = 19  # its joint is in the middle of its height
    return Creature("couronne", {"tout": Bone(None, (0, lift, 0), boxes)}, {"repos": Move([{}], 20)})


SHAPES = [dragon("or"), dragon("rose"), crown()]

# ---------------------------------------------------------------------- in the game
LINKS = [  # from the head to the tail: which model, and its size
    ("tete", 1.0),
    *(
        ("pattes" if k in (4, 11) else "corps", 0.78 + 0.27 * math.sin(math.pi * min(1, k / 12)))
        for k in range(1, 13)
    ),
    *(("corps", 0.78 - 0.075 * k) for k in range(1, 6)),
    ("queue", 0.62),
]
FAR, SLOPE = 2.3, 0.42  # how far from the winner, and how much they climb: blocks for a radian
FRAMES = 8  # pictures of a wave


def wave(frame):
    """Where the links are: (place, turn, size) for each, from the root; the head comes to +z, on the side of +x."""

    def at(a):
        sway = min(1, 0.25 - a / 2) * math.sin(3.4 * a + math.tau * frame / FRAMES)
        lift = min(1, 0.25 - a / 2) * math.cos(3.4 * a + math.tau * frame / FRAMES)
        return (FAR + 0.22 * sway) * math.cos(a), SLOPE * a + 0.16 * lift, (FAR + 0.22 * sway) * math.sin(a)

    out, a = [], 0.0
    for k, (_, size) in enumerate(LINKS):
        if k:
            a -= 0.6 * (size + LINKS[k - 1][1]) / 2 / FAR
        (x1, y1, z1), (x2, y2, z2) = at(a - 0.1), at(a + 0.1)
        dx, dy, dz = x2 - x1, y2 - y1, z2 - z1
        pitch = math.degrees(math.atan2(dy, math.hypot(dx, dz))) * (0.4 if k == 0 else 1)
        out.append((at(a), turned(-pitch, math.degrees(math.atan2(dx, dz)), 0), size))
    return out


def _matrix(place, turn, size):
    return f"translation:{row(place)},left_rotation:{row(turn)},right_rotation:[0f,0f,0f,1f],scale:{row([size] * 3)}"


def _shown(name, tags, matrix):
    return (
        f'{{id:"minecraft:item_display",Tags:[{tags}],teleport_duration:3,brightness:{{sky:15,block:15}},'
        f'item:{{id:"minecraft:paper",count:1,components:{{"minecraft:item_model":"minijeux:monstre/{name}"}}}},'
        f"transformation:{{{matrix}}}}}"
    )


def dragon_nbt(coat, tag, root, yaw):
    """What « summon item_display » needs. tag: of all that goes with the effect; root: of this one alone."""
    riders = [
        _shown(f"dragon_{coat}_{part}", f'"{tag}","mj_pr_l{k}"', _matrix(*link))
        for k, ((part, _), link) in enumerate(zip(LINKS, wave(0), strict=True))
    ]
    return (
        f'{{Tags:["{tag}","{root}","mj_pr_dragon"],teleport_duration:3,view_range:2f,Rotation:[{yaw}f,0f],'
        f"Passengers:[{','.join(riders)}]}}"
    )


def sways(frame):
    """The lines that give a dragon (@s, its root) a picture of the wave."""
    return [
        f"execute on passengers if entity @s[tag=mj_pr_l{k}] run data merge entity @s "
        f"{{start_interpolation:0,interpolation_duration:2,transformation:{{"
        f"translation:{row(place)},left_rotation:{row(turn)}}}}}"
        for k, (place, turn, _) in enumerate(wave(frame))
    ]


CROWN = 0.86  # its size


def crown_nbt(tag, root):
    matrix = _matrix((0, 19 * CROWN / 16, 0), (0, 0, 0, 1), CROWN)
    return (
        f'{{Tags:["{tag}","{root}"],teleport_duration:3,view_range:2f,'
        f"Passengers:[{_shown('couronne_tout', f'{chr(34)}{tag}{chr(34)}', matrix)}]}}"
    )
