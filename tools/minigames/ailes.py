"""The wings of a phoenix that the founder wears, and its tail (ADR 0084): feathers of gold that turn to cherry pink.

A creature like those of monstres.py, without a body: its root stands at the feet of its owner. Each feather is
drawn on a thin board, seen from both sides; the short ones are on a thicker board, over the roots of the others.
"""

import math

from sculpture import Bone, Box, Creature, Move, both, mix, pair

SIZE = 1.2
RAMP = (  # from the root of a feather to its end
    (255, 246, 206),
    (255, 224, 128),
    (255, 194, 66),
    (250, 146, 44),
    (242, 98, 70),
    (232, 66, 112),
    (190, 40, 112),
)
EDGE, EYE = (150, 62, 30), ((255, 246, 206), (255, 194, 66), (120, 24, 92))
SHOULDER, WRIST = (1.5, 21, -3.2), (13.5, 29, -3.2)


def feather(out, at, angle, long, wide, ramp=(0, 6), eye=False):
    """Draws one on out {(x, y): colour}, y up, from « at »; ramp: its first and last colour."""
    dx, dy = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    reach = math.ceil(long + wide)
    for x in range(math.floor(at[0]) - reach, math.ceil(at[0]) + reach):
        for y in range(math.floor(at[1]) - reach, math.ceil(at[1]) + reach):
            u, v = x + 0.5 - at[0], y + 0.5 - at[1]
            along, off = u * dx + v * dy, abs(v * dx - u * dy)
            if not 0 <= along <= long:
                continue
            tip = 1.6 * wide
            half = wide * min(1, 0.45 + along / 6)
            if along > long - tip:
                half *= math.sqrt(max(0, 1 - ((along - long + tip) / tip) ** 2))
            if off > half:
                continue
            t = ramp[0] + (ramp[1] - ramp[0]) * along / long
            col = RAMP[min(len(RAMP) - 1, round(t))]
            if off < 0.5 and along < long - tip / 2:  # the rib
                col = RAMP[max(0, round(t) - 2)]
            elif off > half - 0.9:
                col = mix(col, EDGE, 0.34)
            if eye and (far := math.hypot(along - long + tip, off)) < 1.9:
                col = EYE[int(far)]
            out[x, y] = col


def board(dots, pivot, z, thick):
    """A box as large as its drawing, whose places count from the joint; the sides stay open."""
    x1, x2 = min(x for x, _ in dots), max(x for x, _ in dots) + 1
    y1, y2 = min(y for _, y in dots), max(y for _, y in dots) + 1

    def paint(face, w, h):
        return {
            ((x - x1) if face == "front" else (x2 - 1 - x), y2 - 1 - y): col for (x, y), col in dots.items()
        }

    px, py, pz = pivot
    return Box(
        (px + x1, py + y1, pz + z - thick / 2),
        (px + x2, py + y2, pz + z + thick / 2),
        paint,
        skip=("left", "right", "up", "down"),
    )


def wings():
    # near the body: the arm goes up to the wrist, long feathers hang from it
    arm = lambda s: (12 * s, 8 * math.sin(s * math.pi / 2))
    near, near_top = {}, {}
    for k in range(6):
        s = 0.05 + 0.17 * k
        feather(near, arm(s), -104 + 5 * k, 15 + 1.3 * k, 2.3)
    for k in range(7):
        feather(near_top, arm(k / 6), -98 + 4 * k, 8.5, 2, (0, 3))
    for k in range(8):
        feather(near_top, (arm(k / 7)[0], arm(k / 7)[1] + 1.4), -80 + 6 * k, 4, 1.9, (0, 1))
    # past the wrist: a fan, the longest upwards
    far, far_top = {}, {}
    for k in range(9):
        s = k / 8
        feather(
            far,
            (0.8 * s, 0),
            -88 + 122 * s,
            17.5 + 5.5 * math.sin(math.pi * (0.15 + 0.6 * s)),
            2.35,
            eye=True,
        )
    for k in range(8):
        feather(far_top, (0.5, 0.4), -86 + 118 * k / 7, 10.5, 2, (0, 3))
    for k in range(7):
        feather(far_top, (-0.5, 0.8), -84 + 116 * k / 6, 5, 1.8, (0, 1))
    tail = {}
    for angle, long in ((-112, 18), (-68, 18), (-90, 23)):
        feather(tail, (0, 0), angle, long, 2.4, eye=True)
    feather(tail, (0, 0.5), -90, 7, 2, (0, 2))

    hip = (0, 13, -2.6)
    bones = (
        {"queue": Bone(None, hip, [board(tail, hip, 0, 0.5)], 15)}
        | pair(
            "aile", None, SHOULDER, [board(near, SHOULDER, 0.5, 0.5), board(near_top, SHOULDER, 0.3, 1.8)], 15
        )
        | pair("bout", "aile_g", WRIST, [board(far, WRIST, -0.1, 0.5), board(far_top, WRIST, 0, 1.4)], 15)
    )

    def beats(n, every, fold, lift, beat, tail_out, sway):
        """n poses. fold: how far they close on the back; lift, and what the beat adds to it."""
        poses = []
        for k in range(n):
            s, late = (math.sin(math.tau * (k / n - d)) for d in (0, 0.16))
            poses.append(
                both("aile", 0, fold - 0.35 * beat * s, lift + beat * s)
                | both("bout", 0, 0.55 * fold - 0.5 * beat * late, -0.5 * fold + 0.9 * beat * late)
                | {"queue": (tail_out + sway * late, 0, sway * s)}
            )
        return Move(poses, every)

    return Creature(
        "ailes",
        bones,
        {
            "repos": beats(6, 8, 46, 0, 5, 14, 3),
            "marche": beats(6, 5, 32, 4, 11, 30, 5),
            "court": beats(6, 3, 12, 8, 24, 48, 7),
        },
        sizes=(SIZE,),
        shadow=0,
        runs=26,
    )
