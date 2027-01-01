"""The rankings in the lobby: one over the other on the great square, all the rounds in the pagoda too (ADR 0054, 0096).

The game does not know them: MineControl tells both with one command, ``classement/maj``, at each
start and after each round. They are kept in a storage, so that the signs find them again after an
update. A text grows from its bottom, so a board always writes its ten lines; the first one, of
spaces, gives both columns the same width.
"""

import json

from lobby.hub import BOARD, PANEL, PODIUM, STEPS, G
from outils.dessin.jardin import PAG
from outils.dessin.pagoda import F0, PITCH

SHOWN = 10
RULER = " " * 44  # 176 pixels: the longest name, its place and its points
LINE = 0.25  # height of a line of text, in blocks, at size 1
PINK, GOLD, GREY = "#ff9ecf", "#ffd166", "#a99bb8"
MEDALS = (GOLD, "#dfe6ee", "#e8a06a")  # of the places: two players with the same points share one

# A creative player hurts what is « invulnerable »: only this effect stops their hits
UNHARMED = 'active_effects:[{id:"minecraft:resistance",amplifier:4b,duration:-1,show_particles:0b}]'
_F = F0 + 2 * PITCH  # the floor of the trophies
_ON = lambda up: (BOARD[0] + 0.5, G + up + 2.36, BOARD[1] - 0.07, 1.05, 1.15)  # one panel of the board
# « at »: each place of its lines: the bottom of them, in front of the board, their size and the one of the title
BOARDS = (
    {
        "id": "soiree",
        "title": "classement de la soirée",
        "empty": "La première place de la soirée est à prendre !",
        "at": [_ON(0)],
        "steps": [(PODIUM[0] + 0.5 + a, G + y, PODIUM[1] - 2.0) for a, y in STEPS],  # 13 would mean 13.5
        "scale": 1,
        "tags": "mj_deco,mj_pnj",  # they look at who comes near, like the other characters
    },
    {
        "id": "general",
        "title": "classement général",
        "empty": "Aucune partie comptée pour l'instant.",
        "at": [_ON(PANEL), (PAG[0] - 3.5, _F + 2.48, PAG[1] + 6.93, 0.64, 0.85)],
        "steps": [(PAG[0] + x + 0.5, _F + y, PAG[1] + 6.5) for x, y in ((4, 4), (3, 3), (5, 3))],
        "scale": 0.6,  # statues, on their three blocks
        "tags": "mj_deco",
    },
)
# Their numbers, on the front of the steps of the square: aside, height, size, colour
NUMBERS = (("1", 0, 1.16, 2.6, GOLD), ("2", 1.5, 1.2, 2.4, "#4a4552"), ("3", -1.5, 1.05, 1.6, "#4a2412"))


def _snbt(value):
    return json.dumps(value, ensure_ascii=False)


def _flat(line):
    """A sign facing north, on its wall."""
    return line.replace("billboard:vertical", "billboard:fixed,Rotation:[180f,0f]")


def signs(text, small):
    """Commands that put the boards; ``affiche`` then writes on them."""
    out = []
    for b, (x, y, z, size, big) in ((b, place) for b in BOARDS for place in b["at"]):
        tag = f"mj_deco,mj_cl_{b['id']}"
        top = y + size * LINE * SHOWN
        title = [{"text": small(b["title"]), "color": PINK, "bold": True}]
        out.append(_flat(text(x, round(top + 0.32 * size, 3), z, big, title)))
        for column, side in (("noms", "left"), ("points", "right")):
            line = _flat(text(x, y, z, size, "", f"{tag}_{column}"))
            out.append(line.replace("shadow:1b", f'shadow:1b,alignment:"{side}"'))
        middle = round(y + size * LINE * (SHOWN / 2 - 1), 3)
        line = _flat(text(x, middle, z, size, "", f"{tag}_vide"))
        out.append(line.replace("shadow:1b", "shadow:1b,line_width:150"))
    for number, a, y, size, color in NUMBERS:
        front = [{"text": number, "color": color, "bold": True}]
        line = _flat(text(PODIUM[0] + 0.5 + a, G + y, PODIUM[1] - 3.02, size, front))
        out.append(line.replace("shadow:1b", "shadow:0b"))
    return out


def functions(ns):
    """The functions of the folder ``classement``, by name."""
    st = f"storage {ns}:classement"
    here = f"{ns}:classement"
    out = {
        "maj": [
            f"$data modify {st} soiree set value $(soiree)",
            f"$data modify {st} general set value $(general)",
            f"function {here}/affiche",
        ],
        # At a start the places are not there at once. No sign yet: « deco » puts them, then calls this again.
        "affiche": [
            f"execute unless loaded {int(x // 1)} {int(y)} {int(z // 1)} run return run schedule function {here}/affiche 1s"
            for b in BOARDS
            for x, y, z, *_ in (*b["at"], b["steps"][0])
        ]
        + [f"function {here}/{b['id']}" for b in BOARDS],
        "ligne": [
            f'$data modify {st} t.n append value {{text:"\\n$(rang)  ",color:"$(teinte)",bold:true}}',
            f'$data modify {st} t.n append value {{text:"$(nom)",color:"white"}}',
            f'$data modify {st} t.p append value {{text:"\\n$(points)",color:"#d9c9e2"}}',
        ],
        "blanc": [f'data modify {st} t.{column} append value {{text:"\\n"}}' for column in "np"],
        "part": ["function minijeux:efface"],
    }
    for b in BOARDS:
        name = b["id"]
        sign = lambda what: f"@e[type=text_display,tag=mj_cl_{name}_{what}]"
        write = lambda what: f"execute as {sign(what)} run data modify entity @s text set "
        lines = [
            f"execute unless entity {sign('noms')} run return fail",
            f"data modify {st} t set value " + _snbt({c: [{"text": RULER}] for c in "np"}),
            # Only where there is one: such a path would create what it does not find
            f'execute if data {st} {name}[0] run data modify {st} {name}[].teinte set value "{GREY}"',
        ]
        for place, color in enumerate(MEDALS, 1):
            rows = f"{st} {name}[{{rang:{place}}}]"
            lines.append(f'execute if data {rows} run data modify {rows}.teinte set value "{color}"')
        for i in range(SHOWN):
            row = f"data {st} {name}[{i}]"
            lines += [
                f"execute if {row} run function {here}/ligne with {st} {name}[{i}]",
                f"execute unless {row} run function {here}/blanc",
            ]
        lines += [
            f"{write('noms')}from {st} t.n",
            f"{write('points')}from {st} t.p",
            f'{write("vide")}value ""',
            f"execute unless data {st} {name}[0] {write('vide').removeprefix('execute ')}value "
            + _snbt({"text": b["empty"], "color": GREY}),
        ]
        for i, (x, y, z) in enumerate(b["steps"]):
            tag = f"mj_podium_{name}_{i}"
            who = f"@e[type=mannequin,tag={tag}]"
            lines += [
                f"execute if data {st} {name}[{i}] run function {here}/podium/{name}_{i} with {st} {name}[{i}]",
                f"execute unless data {st} {name}[{i}] as {who} run function {here}/part",
            ]
            scale = "" if b["scale"] == 1 else f',attributes:[{{id:"minecraft:scale",base:{b["scale"]}d}}]'
            title = '{text:"$(nom)",color:"$(teinte)",bold:true}'
            out[f"podium/{name}_{i}"] = [
                f"execute unless entity {who} run summon mannequin {x} {y} {z} "
                + f"{{Tags:[{b['tags']},{tag}],immovable:1b,Invulnerable:1b,Silent:1b,NoGravity:1b,"
                + f"{UNHARMED},CustomNameVisible:1b,Rotation:[180f,0f]{scale}}}",
                f"$data merge entity @e[type=mannequin,tag={tag},limit=1] "
                + f'{{profile:{{name:"$(nom)"}},CustomName:{title},description:{{text:"$(points)",color:"white"}}}}',
                f"scoreboard players set {who} mj_yaw 180",
            ]
        out[name] = lines
    return out
