"""The two items of the impostor (imposteur.py): a blade and a mask that only their owner sees.

In the hands of a player the model is empty for everybody else: held in the open, they would tell who it is."""

from trousse import AT, picture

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


def files():
    """path -> what the pack holds there."""
    out = {}
    for name, art in (("lame_ombre", BLADE), ("esprit", MASK)):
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
                    {"when": SEEN, "model": {"type": "minecraft:model", "model": f"minijeux:item/{name}"}}
                ],
                "fallback": {"type": "minecraft:empty"},
            }
        }
    return out
