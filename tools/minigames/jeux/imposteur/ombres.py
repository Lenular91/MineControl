"""What the players of the impostor hold and wear (imposteur.py).

The blade, the mask and the map: in the hands of a player their model is empty for everybody else. Held in the open,
they would tell who it is. The suit of the crew is one piece of cloth, dyed, that hides the skin.
"""

from PIL import Image

from outils.regles.trousse import AT, picture

BLADE = """
................
.............rr.
............rkr.
...........rkr..
..........rkR...
.........rkR....
........rkR.....
.......rkR......
......rkR.......
..y..rkR........
..yyrkR.........
...yyR..........
..nnyy..........
.nnn..y.........
.nn.............
................
"""
MASK = """
................
..y..........y..
..yy........yy..
..yyy......yyy..
...yrrrrrrrry...
..rrrrrrrrrrrr..
..rkkrrrrrrkkr..
..rrkkrrrrkkrr..
..rryykrrkyyrr..
..rrryyrryyrrr..
..RrrrrRRrrrrR..
..RrwrrrrrrwrR..
...RwwkkkkwwR...
...RRwkkkkwRR...
....RRrrrrRR....
................
"""
SEEN = ["gui", "firstperson_righthand", "firstperson_lefthand"]


BODY, ARM, LEG = (
    (16, 16, 8, 4),
    (40, 16, 4, 4),
    (0, 16, 4, 4),
)  # corner of each part in the picture, width, depth


def faces(part):
    """(x of the picture, y, which side, x on it, y on it) of each dot around a part, twelve rows high."""
    x0, y0, w, d = part
    for y in range(12):
        x = x0
        for side, wide in (("right", d), ("front", w), ("left", d), ("back", w)):
            for k in range(wide):
                yield x + k, y0 + d + y, side, k, y
            x += wide
    for x in range(x0 + d, x0 + d + 2 * w):  # above and below
        for y in range(y0, y0 + d):
            yield x, y, "end", 0, 0


def suit():
    """The cloth, that takes the colour; then what keeps its own: collar, belt, gloves, shoes."""
    cloth, more = Image.new("RGBA", (64, 32)), Image.new("RGBA", (64, 32))
    for part in (BODY, ARM, LEG):
        for x, y, side, k, row in faces(part):
            v = (
                236
                - 5 * row
                - (16 if (x * 7 + row // 3) % 5 == 0 else 0)
                - (14 if side in ("left", "right") else 0)
            )
            cloth.putpixel((x, y), (v, v, v, 255))
    for x, y, side, k, row in faces(BODY):
        fold = min(k, 7 - k) if side == "front" else 9
        if side == "front" and row < 6 and k in (1 + row // 2, 6 - row // 2):
            more.putpixel((x, y), (250, 240, 226, 255))
        elif side == "front" and row < 5 and 1 + row // 2 < k < 6 - row // 2:
            more.putpixel((x, y), (30, 24, 40, 255))
        elif row in (7, 8) and side != "end":
            light = fold == 3 or row == 7
            more.putpixel((x, y), (246, 200, 92, 255) if light else (190, 132, 48, 255))
        elif side == "front" and row in (9, 10) and k in (2, 5):  # the ends of the knot
            more.putpixel((x, y), (222, 168, 66, 255))
    for x, y, side, _, row in faces(ARM):
        if row > 9 and side != "end":
            more.putpixel((x, y), (40, 32, 50, 255))
        elif row == 9 and side != "end":
            more.putpixel((x, y), (246, 200, 92, 255))
    for x, y, side, _, row in faces(LEG):
        if row > 8 and side != "end":
            more.putpixel((x, y), (40, 32, 50, 255) if row > 9 else (246, 200, 92, 255))
    return cloth, more


def files(light):
    """path -> what the pack holds there."""
    out = {}
    cloth, more = suit()
    for layer in ("humanoid", "humanoid_leggings"):
        out[f"{AT}/textures/entity/equipment/{layer}/ninja.png"] = light(cloth)
        if layer == "humanoid":
            out[f"{AT}/textures/entity/equipment/{layer}/ninja_bord.png"] = light(more)
    dyed = {"texture": "minijeux:ninja", "dyeable": {"color_when_undyed": 0xFFFFFF}}
    out[f"{AT}/equipment/ninja.json"] = {
        "layers": {"humanoid": [dyed, {"texture": "minijeux:ninja_bord"}], "humanoid_leggings": [dyed]}
    }
    alarm = Image.new("RGBA", (128, 72))  # red edges, while something is about to break
    for x in range(128):
        for y in range(72):
            far = max(abs(x - 63.5) / 64, abs(y - 35.5) / 36)
            alarm.putpixel((x, y), (226, 30, 40, int(max(0, far - 0.62) / 0.38 * 120)))
    out[f"{AT}/textures/misc/im_alarme.png"] = light(alarm)
    for name, art in (("lame_ombre", BLADE), ("esprit", MASK), ("carte", None)):
        if art:
            out[f"{AT}/textures/item/{name}.png"] = picture(art)
            out[f"{AT}/models/item/{name}.json"] = {
                "parent": "minecraft:item/handheld",
                "textures": {"layer0": f"minijeux:item/{name}"},
            }
        out[f"{AT}/items/{name}.json"] = {
            "model": {
                "type": "minecraft:select",
                "property": "minecraft:display_context",
                "cases": [
                    {
                        "when": SEEN,
                        "model": {
                            "type": "minecraft:model",
                            "model": f"minijeux:item/{'' if art else 'im/'}{name}",
                        },
                    }
                ],
                "fallback": {"type": "minecraft:empty"},
            }
        }
    return out
