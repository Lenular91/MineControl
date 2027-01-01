"""The wings of a phoenix that the founder wears, and its tail (ADR 0084): feathers of gold that turn to cherry pink.

Each feather is drawn on a thin board, seen from both sides; the short ones are on a thicker board, over the roots of
the others. The game draws them with the player, as an item worn on the head: nothing else holds to somebody who
moves, since an entity that follows a player is always late. The head turns up and down and the back does not, so
the model turns the other way (« upright »). Three numbers of the item choose what is seen: how far the wings are open,
where the head looks, and the moment of the beat.
"""

import math

from outils.regles.sculpture import Bone, Box, Creature, Move, both, mix, pair, sculpt, spin, stand, times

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
# at rest, walking, running or in the air: see « beat »
STATES = ((46, 0, 5, 14, 3), (32, 4, 11, 30, 5), (12, 8, 24, 48, 7))
OPENS, BEATS = 7, 18  # levels from folded to wide open, moments of a beat
LOOK = 6  # degrees between two looks, from the sky to the feet
LOOKS = 180 // LOOK + 1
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
        {"queue": Bone(None, hip, [board(tail, hip, 0, 0.5)])}
        | pair("aile", None, SHOULDER, [board(near, SHOULDER, 0.5, 0.5), board(near_top, SHOULDER, 0.3, 1.8)])
        | pair("bout", "aile_g", WRIST, [board(far, WRIST, -0.1, 0.5), board(far_top, WRIST, 0, 1.4)])
    )

    return Creature(
        "ailes", bones, {"repos": Move([beat(0, k / BEATS) for k in range(BEATS)], 1)}, sizes=(SIZE,)
    )


def beat(level, moment):
    """A pose. level: from folded (0) to wide open (OPENS - 1); moment: of the beat, from 0 to 1."""
    at = level * (len(STATES) - 1) / (OPENS - 1)
    k = min(int(at), len(STATES) - 2)
    # how far they close on the back; lift, and what the beat adds to it; the same for the tail
    fold, lift, beats, tail_out, sway = (
        p + (q - p) * (at - k) for p, q in zip(STATES[k], STATES[k + 1], strict=True)
    )
    s, late = (math.sin(math.tau * (moment - d)) for d in (0, 0.16))
    return (
        both("aile", 0, fold - 0.35 * beats * s, lift + beats * s)
        | both("bout", 0, 0.55 * fold - 0.5 * beats * late, -0.5 * fold + 0.9 * beats * late)
        | {"queue": (tail_out + sway * late, 0, sway * s)}
    )


def placed(at, turn, size):
    return {
        "translation": [round(v, 4) + 0 for v in at],
        "left_rotation": [round(v, 4) + 0 for v in turn],
        "scale": [round(size, 4)] * 3,
        "right_rotation": [0, 0, 0, 1],
    }


def upright(pitch):
    """What undoes, on an item worn on the head, all that the game does to it: a point given from the feet of the
    player (to their left, up, forwards; in blocks) is drawn there, whatever the pitch of the head."""
    half = math.radians(-pitch) / 2
    look = (math.sin(half), 0, 0, math.cos(half))
    _, y, z = spin(look, (0, 1.501, 0))  # from the neck to the feet: the game counts downwards
    turn = times(times((0, 0, 1, 0), look), (1, 0, 0, 0))
    return placed((0.5, 0.5 - (y + 0.25) / 0.625, 0.5 + z / 0.625), turn, 1 / (0.625 * 0.9375))


def worn():
    """The item: its model, for each level, each look and each moment."""
    creature = wings()

    def part(name, at, turn):
        turn = times(turn, (0, 1, 0, 0))  # its model is drawn turned round
        middle = spin(turn, (SIZE / 2,) * 3)
        at = [v * SIZE / 16 - m for v, m in zip(at, middle, strict=True)]
        return {
            "type": "minecraft:model",
            "model": f"minijeux:monstre/ailes_{name}",
            "transformation": placed(at, turn, SIZE),
        }

    def among(index, models, **more):
        return {
            "type": "minecraft:range_dispatch",
            "property": "minecraft:custom_model_data",
            "index": index,
            "entries": [{"threshold": k, "model": model} for k, model in enumerate(models)],
            **more,
        }

    levels = []
    for level in range(OPENS):
        poses = [
            {
                "type": "minecraft:composite",
                "models": [
                    part(name, *joint) for name, joint in stand(creature, beat(level, k / BEATS)).items()
                ],
            }
            for k in range(BEATS)
        ]
        levels.append(
            among(1, [among(2, poses, transformation=upright(LOOK * k - 90)) for k in range(LOOKS)])
        )
    return {
        "model": {
            "type": "minecraft:select",
            "property": "minecraft:display_context",
            "cases": [{"when": "head", "model": among(0, levels)}],
            "fallback": {"type": "minecraft:model", "model": "minecraft:item/feather"},
        }
    }


def files(light_file):
    """path -> picture or JSON, for the pack."""
    picture, models = sculpt(wings())
    out = {
        "assets/minijeux/textures/item/monstre/ailes.png": light_file(picture),
        "assets/minijeux/items/ailes.json": worn(),
    }
    for name, model in models.items():
        for element in model["elements"]:
            element["light_emission"] = 15  # a fire is seen in the dark
        out[f"assets/minijeux/models/monstre/ailes_{name}.json"] = model
    return out
