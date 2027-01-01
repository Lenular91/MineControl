"""The weapons of the Gun Game that Minecraft does not have, for the players' pack: an arquebus in 3D, a kunai, a fan."""

from rendu.hud import PAL

# From the lower left to the upper right, as the game holds its own tools
KUNAI = """
.............ll.
...........llwl.
.........llwwll.
........lwwwlg..
.......lwwwlg...
.......lwwlgg...
.......llggg....
......nnlg......
.....nRnn.......
....nRnn........
...nnRn.........
..nnnn..........
.kkkrr..........
kk.kkrrr........
kk.kk..rRrr.....
.kkk.....rrr....
"""
FAN = """
......ppppp.....
....ppwpPpwpp...
...pwppPPpPpwp..
..pppypPppPpppp.
.pwpyyypPppPppwp
.ppppyppPwpPpppp
pPPppppPppwpPppp
ppwPpPpPppppPpwp
.pppPpPPpppPpppo
..ppPpPnPpPppoo.
...ppPnnPpPpoo..
....pPnnnPpo....
.....nnnnnoo....
......nnnn......
.......nn.......
.......rr.......
"""


def picture(art):
    from PIL import Image

    im = Image.new("RGBA", (16, 16))
    rows = art.split()
    assert len(rows) == 16 and all(len(r) == 16 for r in rows)
    for y, line in enumerate(rows):
        for x, c in enumerate(line):
            if c != ".":
                im.putpixel((x, y), PAL[c] + (255,))
    return im


def bar(texture, x1, y1, z1, x2, y2, z2, turn=0):
    """A box of the gun, in sixteenths of a block: the muzzle is to the north."""
    faces = {k: {"texture": f"#{texture}"} for k in ("north", "south", "east", "west", "up", "down")}
    box = {"from": [x1, y1, z1], "to": [x2, y2, z2], "faces": faces}
    if turn:
        box["rotation"] = {"origin": [8, 7, 12], "axis": "x", "angle": turn}
    return box


ARQUEBUS = {
    "textures": {
        "wood": "minecraft:block/dark_oak_planks",
        "iron": "minecraft:block/polished_blackstone",
        "gold": "minecraft:block/gold_block",
        "cord": "minecraft:block/red_wool",
        "particle": "minecraft:block/dark_oak_planks",
    },
    "elements": [
        bar("iron", 7.1, 8, -12, 8.9, 9.8, 11),  # the barrel, its muzzle, its sights
        bar("iron", 6.6, 7.5, -14, 9.4, 10.3, -11.5),
        bar("gold", 7.7, 10.3, -13, 8.3, 11, -12.2),
        bar("gold", 7.4, 9.8, 7, 8.6, 10.6, 8),
        bar("wood", 6.9, 6.4, -9, 9.1, 8, 11),  # the stock, down to the shoulder
        bar("wood", 6.8, 5.2, 9, 9.2, 9, 15, 22.5),
        bar("wood", 6.6, 4.6, 14, 9.4, 9, 20, 22.5),
        *[bar("gold", 6.7, 6.2, z, 9.3, 10, z + 1) for z in (-7, -1, 5)],  # rings around both
        bar("gold", 9.1, 7.4, 7.5, 9.7, 9.4, 11.5),  # the lock, its hammer and the slow match
        bar("iron", 9.2, 9, 9.5, 9.8, 12, 10.4),
        bar("cord", 9.1, 11.2, 8.6, 9.9, 12, 10),
        bar("cord", 6.6, 6, 11.4, 9.4, 8.6, 12.4),
        bar("iron", 7.7, 4.4, 9.4, 8.3, 6.6, 10),  # the trigger
    ],
    "display": {
        "firstperson_righthand": {"rotation": [0, 4, 0], "translation": [0, 3.2, -3], "scale": [0.72] * 3},
        "firstperson_lefthand": {"rotation": [0, 4, 0], "translation": [0, 3.2, -3], "scale": [0.72] * 3},
        "thirdperson_righthand": {"rotation": [62, 0, 0], "translation": [0, 3, -1], "scale": [0.85] * 3},
        "thirdperson_lefthand": {"rotation": [62, 0, 0], "translation": [0, 3, -1], "scale": [0.85] * 3},
        "gui": {"rotation": [30, -60, 0], "translation": [0, -0.6, 0], "scale": [0.55] * 3},
        "ground": {"rotation": [0, 0, 0], "translation": [0, 3, 0], "scale": [0.4] * 3},
        "fixed": {"rotation": [0, 90, 0], "translation": [0, 0, 0], "scale": [0.55] * 3},
    },
}


def files(_light):
    """path -> what the pack holds there."""
    at = "assets/minijeux"
    out = {
        f"{at}/models/item/arquebuse.json": ARQUEBUS,
        f"{at}/items/arquebuse.json": {
            "model": {"type": "minecraft:model", "model": "minijeux:item/arquebuse"}
        },
    }
    for name, art in (("kunai", KUNAI), ("eventail", FAN)):
        out[f"{at}/textures/item/{name}.png"] = picture(art)
        out[f"{at}/models/item/{name}.json"] = {
            "parent": "minecraft:item/handheld",
            "textures": {"layer0": f"minijeux:item/{name}"},
        }
        out[f"{at}/items/{name}.json"] = {
            "model": {"type": "minecraft:model", "model": f"minijeux:item/{name}"}
        }
    return out
