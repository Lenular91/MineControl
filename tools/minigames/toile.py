"""The canvas of the drawing games: a wall of blocks that one paints from afar, by looking at it.

A painter holds the right button: each tick, the point they look at is worked out from their eyes, and a line
is drawn from the last one. Colours are taken by looking at the pots on both sides of the canvas. Pictionary
(pictionary.py) has one canvas, the drawn telephone (telephone.py) has one for each player.

A canvas stands along x. Its back is towards ``side``: -1 when one looks at it from the south, 1 from the north.
Behind it, in the wall, are its last states, for the « undo » tool.

Scores of a painter: ``mj_to_t`` the number of their canvas, ``mj_to_c`` their colour, ``mj_to_e`` what the
button is doing, ``mj_to_h`` how many strokes can be undone, ``mj_to_p`` where the next state goes.
"""

WIDE, HIGH = 96, 56
STATES = 6  # kept behind the canvas
DEEP = STATES + 1  # blocks behind the canvas that belong to it, with the one that hides the states
POT, ROW = 7, 7  # a pot of paint: its width, and the height of its row; the top one of each row stays empty
AWAY = 3  # blocks between the canvas and the pots
FREE, STROKE, DONE = 0, 1, 2
FINE, MEDIUM, WIDE_BRUSH, BUCKET, RUBBER, UNDO, CLEAR = range(1, 8)
FAR = 60000  # what one looks at from farther than that is not the canvas (thousandths of a block)
# Name, word, colour of the brush
COLOURS = (
    ("white", "Blanc", 0xF4F4F4),
    ("light_gray", "Gris clair", 0x9A9A92),
    ("gray", "Gris", 0x4A4E52),
    ("black", "Noir", 0x16171B),
    ("brown", "Marron", 0x71461F),
    ("red", "Rouge", 0xB02A2A),
    ("orange", "Orange", 0xF07613),
    ("yellow", "Jaune", 0xF8C527),
    ("lime", "Vert clair", 0x70B919),
    ("green", "Vert", 0x546D1B),
    ("cyan", "Turquoise", 0x158991),
    ("light_blue", "Bleu clair", 0x3AAFD9),
    ("blue", "Bleu", 0x35399D),
    ("purple", "Violet", 0x7B2FBE),
    ("magenta", "Magenta", 0xBE46B5),
    ("pink", "Rose", 0xED8DAC),
)
NAMES = [name for name, *_ in COLOURS]
WHITE, BLACK = 1, 4
ROWS = len(COLOURS) // 2
assert ROWS * ROW == HIGH
GREY, YELLOW = "gray", "#ffd65c"
# Tool, slot, picture, name, what it does
TOOLS = (
    (FINE, 0, "pinceau_fin", "Pinceau fin", "Garde le clic droit pour dessiner"),
    (MEDIUM, 1, "pinceau", "Pinceau", "Garde le clic droit pour dessiner"),
    (WIDE_BRUSH, 2, "pinceau_large", "Gros pinceau", "Garde le clic droit pour dessiner"),
    (BUCKET, 3, "seau", "Seau", "Clic droit : remplir une zone"),
    (RUBBER, 4, "gomme", "Gomme", "Garde le clic droit pour effacer"),
    (UNDO, 5, "annuler", "Annuler", f"Clic droit : annuler ton dernier trait, jusqu'à {STATES} fois"),
    (CLEAR, 6, "effacer", "Tout effacer", "Clic droit : page blanche. On peut l'annuler"),
)
COLOURED = (FINE, MEDIUM, WIDE_BRUSH, BUCKET)
# what each brush paints around the point, as boxes on the canvas
TIPS = {
    FINE: ((0, 0, 0, 0),),
    MEDIUM: ((-1, -1, 1, 1),),
    WIDE_BRUSH: ((-3, -1, 3, 1), (-1, -3, 1, 3), (-2, -2, 2, 2)),
    RUBBER: ((-5, -2, 5, 2), (-2, -5, 2, 5), (-4, -3, 4, 3), (-3, -4, 3, 4)),
}


def pots():
    """(number of the colour, its box on the wall), from the lower left corner of the canvas."""
    for k in range(len(COLOURS)):
        row = ROWS - 1 - k % ROWS  # the first ones at the top
        x = -AWAY - POT if k < ROWS else WIDE + AWAY
        yield k + 1, (x, row * ROW, x + POT - 1, row * ROW + ROW - 2)


def draw(B, x, y, z, side, frame="dark_oak_planks", deep=DEEP, paints=True):
    """The canvas, its pots and the closed box behind it; (x, y, z) is its lower west corner.

    ``deep``: blocks behind it, more when drawings are kept there; 0 for a canvas nobody paints."""
    wall = AWAY + POT if paints else 0
    for a in range(-wall - 1, WIDE + wall + 1):
        for b in range(-1, HIGH + 1):
            edge = a in (-1, WIDE) or b in (-1, HIGH) or a in (-wall - 1, WIDE + wall)
            inside = 0 <= a < WIDE and 0 <= b < HIGH
            B[x + a, y + b, z] = "white_concrete" if inside else frame if edge else "black_wool"
            B[x + a, y + b, z + side * max(1, deep)] = frame
            for d in range(1, deep):
                if a in (-1, WIDE) or b in (-1, HIGH):
                    B[x + a, y + b, z + side * d] = frame
                else:
                    B.pop((x + a, y + b, z + side * d), None)
    for k, (x1, y1, x2, y2) in pots() if paints else ():
        for a in range(x1, x2 + 1):
            for b in range(y1, y2 + 1):
                B[x + a, y + b, z] = f"{NAMES[k - 1]}_wool"
    for a in range(1, WIDE, 4):  # it is as bright at its edges as in the middle
        for b in range(1, HIGH, 4):
            B[x + a, y + b, z - side] = "light[level=15]"


def tool(NS, k, colour=BLACK):
    _, _, picture, name, does = TOOLS[k - 1]
    return (
        f'stick[item_model="{NS}:{picture}",max_stack_size=1,custom_name={{text:"{name}",color:"{YELLOW}",italic:false}},'
        f'lore=[{{text:"{does}",color:"gray",italic:false}}],custom_data={{to:{k}}},'
        f"custom_model_data={{colors:[{COLOURS[colour - 1][2]}]}},"
        'consumable={consume_seconds:100000f,animation:"none",has_consume_particles:false}]'
    )


STAGE_UP, STAGE_OUT = HIGH + 4.6, 10.3  # from the canvas of a theatre to its words: in front of its roof


def sign(DIM, tags, x, y, z, turn, scale, width, back=0):
    """The order that puts words in the air."""
    names = ",".join(f'"{t}"' for t in tags)
    return (
        f"execute in {DIM} run summon text_display {x:g} {y:g} {z:g} {{Tags:[{names}],Rotation:[{turn}f,0f],"
        f"background:{back},brightness:{{sky:15,block:15}},line_width:{width},shadow:1b,view_range:3f,"
        "transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],"
        f'scale:[{scale}f,{scale}f,{scale}f]}},text:""}}'
    )


def stage_sign(DIM, tags, canvas, scale, width):
    x, y, z, _ = canvas
    return sign(DIM, tags, x + WIDE / 2, y + STAGE_UP, z + STAGE_OUT, 0, scale, width, -1442840576)


# ---------------------------------------------------------------------- what players type
NOTHING = "-"  # what the menu plugin gives when nothing was typed
MAX = 40  # letters of an answer that are read
SAME = {
    "a": "àâäáãå",
    "c": "ç",
    "e": "éèêë",
    "i": "îïìí",
    "n": "ñ",
    "o": "ôöòóõ",
    "u": "ùûüú",
    "y": "ÿ",
    "oe": "œ",
    "ae": "æ",
}
LETTERS = {c: c for c in "abcdefghijklmnopqrstuvwxyz0123456789"}
LETTERS |= {c: plain for plain, more in SAME.items() for c in more}
LETTERS |= {c.upper(): plain for c, plain in LETTERS.items() if c.upper() != c and len(c.upper()) == 1}


def plain(text):
    """An answer without its accents, capitals, spaces and signs: what « net » does in the game."""
    return "".join(LETTERS.get(c, "") for c in text)


def command(NS):
    """/devine, or /d: the last word of a command takes all that follows it."""
    return {
        "command": "devine",
        "aliases": ["d", "ecrire"],
        "arguments": [{"name": "mot", "type": "string", "isRequired": False, "default-value": NOTHING}],
        "actions": [
            {
                "type": "console_command",
                "commands": [
                    f"data remove storage {NS}:toile dit",
                    f'data modify storage {NS}:toile dit set value "%mot%"',
                    f"execute as %player% at @s run function {NS}:toile/dit",
                ],
            }
        ],
    }


def spoken(kit, games):
    """What was typed goes to the game of the player. games: (tag of who plays, function)."""
    NS, SNBT = kit.NS, kit.SNBT
    ST = f"{NS}:toile"
    F = lambda name, *lines: kit.W(kit.fn / f"toile/{name}.mcfunction", "\n".join(lines) + "\n")
    say = lambda text: "tellraw @s " + SNBT({"text": text, "color": GREY})
    F(
        "dit",  # as who typed it: the words are in the storage, unless a quote made the order fail
        f"execute unless entity @s[{','.join(f'tag=!{tag}' for tag, _ in games)}] unless data storage {ST} dit run return run "
        + say("Écris sans guillemets ni barre oblique inversée."),
        *[f"execute if entity @s[tag={tag}] run return run function {name}" for tag, name in games],
        say("Cette commande sert à répondre dans le Pictionary et le Téléphone dessiné."),
    )
    F(
        "net",  # dit -> net.s, its letters only
        f'data modify storage {ST} net set value {{s:"",l:"",c:""}}',
        f"data modify storage {ST} net.r set from storage {ST} dit",
        f"scoreboard players set #lettres mj_n {MAX}",
        f'execute unless data storage {ST} net{{r:""}} run function {NS}:toile/net_suite',
    )
    F(
        "net_suite",
        f'data modify storage {ST} net.l set value ""',
        f"data modify storage {ST} net.c set string storage {ST} net.r 0 1",
        f"function {NS}:toile/net_lit with storage {ST} net",
        f"function {NS}:toile/net_colle with storage {ST} net",
        f"data modify storage {ST} net.r set string storage {ST} net.r 1",
        "scoreboard players remove #lettres mj_n 1",
        f'execute if score #lettres mj_n matches 1.. unless data storage {ST} net{{r:""}} run function {NS}:toile/net_suite',
    )
    # one single letter of what was typed: a sign that would break the line only makes it fail
    F("net_lit", f'$data modify storage {ST} net.l set from storage {ST} lettres."$(c)"')
    F("net_colle", f'$data modify storage {ST} net.s set value "$(s)$(l)"')  # from our own table only
    table = ",".join(f'"{c}":"{to}"' for c, to in LETTERS.items())
    return [f"data modify storage {ST} lettres set value {{{table}}}"]


def write(kit, canvases):
    """canvases: number -> (x, y, z, side) of each canvas, in the world. Returns the lines of the tick and of the load."""
    NS, SNBT = kit.NS, kit.SNBT
    ST = f"{NS}:toile"
    F = lambda name, *lines: kit.W(kit.fn / f"toile/{name}.mcfunction", "\n".join(lines) + "\n")
    call = lambda name: f"function {NS}:toile/{name}"
    put = lambda key, score: (
        f"execute store result storage {ST} {key} int 1 run scoreboard players get {score}"
    )
    mine = [(k, f"if score @s mj_to_t matches {k}") for k in canvases]
    on = lambda key: f"if score #outil mj_n matches {key}"
    sound = lambda what, vol=0.5, pitch=1: f"playsound {what} master @s ~ ~ ~ {vol} {pitch}"

    kit.data("tags/block/toile.json", {"values": [f"minecraft:{c}_concrete" for c in NAMES]})
    kit.data(
        "advancement/toile.json",
        {
            "criteria": {
                "tient": {
                    "trigger": "minecraft:using_item",
                    "conditions": {
                        "item": {"items": "minecraft:stick", "predicates": {"minecraft:custom_data": {}}}
                    },
                }
            },
            "rewards": {"function": f"{NS}:toile/tient"},
        },
    )
    F("tient", f"advancement revoke @s only {NS}:toile", "scoreboard players set @s mj_to_use 1")

    # ------------------------------------------------------------------ who paints
    F(
        "prend",  # as a player: the canvas #toile is theirs
        "tag @s add mj_to",
        "scoreboard players operation @s mj_to_t = #toile mj_n",
        *[f"scoreboard players set @s mj_to_{k} 0" for k in ("use", "e", "h", "p")],
        f"scoreboard players set @s mj_to_c {BLACK}",
        *[f"item replace entity @s hotbar.{slot} with {tool(NS, k)}" for k, slot, *_ in TOOLS],
    )
    F(
        "pose",  # as a player: the tools go back
        "tag @s remove mj_to",
        "scoreboard players reset @s mj_to_t",
        *[f"item replace entity @s hotbar.{slot} with air" for _, slot, *_ in TOOLS],
    )
    for k, (x, y, z, side) in canvases.items():
        box = f"{x} {y} {z} {x + WIDE - 1} {y + HIGH - 1} {z}"
        behind = [z + side * (d + 1) for d in range(STATES)]
        F(f"vide_{k}", f"fill {box} white_concrete")
        F(
            f"garde_{k}",
            *[
                f"execute if score @s mj_to_p matches {d} run clone {box} {x} {y} {zz}"
                for d, zz in enumerate(behind)
            ],
        )
        F(
            f"rend_{k}",
            *[
                f"execute if score @s mj_to_p matches {d} run clone {x} {y} {zz} {x + WIDE - 1} {y + HIGH - 1} {zz} {x} {y} {z}"
                for d, zz in enumerate(behind)
            ],
        )
        F(
            f"lieu_{k}",  # its corner, and the plane one looks at
            f"scoreboard players set #tx mj_n {x}",
            f"scoreboard players set #ty mj_n {y}",
            f"scoreboard players set #tz mj_n {z}",
            f"scoreboard players set #plan mj_n {(z + (side < 0)) * 1000}",
        )

    # ------------------------------------------------------------------ every tick, as each painter
    F(
        "tic",
        f"execute unless score @s mj_to_use matches 1 run return run scoreboard players set @s mj_to_e {FREE}",
        "scoreboard players set @s mj_to_use 0",
        f"execute if score @s mj_to_e matches {DONE} run return 0",
        "scoreboard players set #outil mj_n 0",
        *[
            f"execute if items entity @s weapon.mainhand *[custom_data~{{to:{k}}}] run scoreboard players set #outil mj_n {k}"
            for k, *_ in TOOLS
        ],
        # another thing in the hand: the rules of the game say what it does
        f"execute {on(0)} run return run scoreboard players set @s mj_to_e {DONE}",
        f"execute {on(UNDO)} run return run {call('annule')}",
        f"execute {on(CLEAR)} run return run {call('efface')}",
        *[f"execute {test} run {call(f'lieu_{k}')}" for k, test in mine],
        f"scoreboard players set #u mj_n {-FAR}",
        f"execute anchored eyes positioned ^ ^ ^ summon marker run {call('oeil')}",
        f"execute if score #u mj_n matches {-FAR} run return 0",
        f"execute if score @s mj_to_e matches {STROKE} run return run {call('trait')}",
        f"execute if score #u mj_n matches 0..{WIDE * 1000 - 1} if score #v mj_n matches 0..{HIGH * 1000 - 1} run return run {call('debut')}",
        call("couleur"),
    )
    read = lambda name: [
        f"execute store result score #{name}{a} mj_n run data get entity @s Pos[{k}] 1000"
        for k, a in enumerate("xyz")
    ]
    F(
        "oeil",  # as a marker in the eyes of the painter: #u, #v, where they look on the canvas
        *read("o"),
        "tp @s ^ ^ ^10",
        *read("d"),
        "kill @s",
        *[f"scoreboard players operation #d{a} mj_n -= #o{a} mj_n" for a in "xyz"],
        "scoreboard players operation #loin mj_n = #plan mj_n",
        "scoreboard players operation #loin mj_n -= #oz mj_n",
        # looking away, or along the wall
        "execute if score #loin mj_n matches 1.. unless score #dz mj_n matches 1500.. run return 0",
        "execute if score #loin mj_n matches ..-1 unless score #dz mj_n matches ..-1500 run return 0",
        *[
            line
            for a, out in (("x", "u"), ("y", "v"))
            for line in (
                f"scoreboard players operation #{out} mj_n = #d{a} mj_n",
                f"scoreboard players operation #{out} mj_n *= #loin mj_n",
                f"scoreboard players operation #{out} mj_n /= #dz mj_n",
                f"scoreboard players operation #{out} mj_n += #o{a} mj_n",
                f"scoreboard players operation #t{a}m mj_n = #t{a} mj_n",
                f"scoreboard players operation #t{a}m mj_n *= #1000 mj_n",
                f"scoreboard players operation #{out} mj_n -= #t{a}m mj_n",
            )
        ],
    )
    pots_ = list(pots())
    F(
        "couleur",  # the pot they look at
        *[
            f"execute if score #u mj_n matches {x1 * 1000}..{x2 * 1000 + 999} if score #v mj_n matches {y1 * 1000}..{y2 * 1000 + 999} run return run {call(f'prend_{k}')}"
            for k, (x1, y1, x2, y2) in pots_
        ],
    )
    for k, (name, word, rgb) in enumerate(COLOURS, 1):
        F(
            f"prend_{k}",
            f"scoreboard players set @s mj_to_e {DONE}",
            f"scoreboard players set @s mj_to_c {k}",
            *[
                f"item replace entity @s hotbar.{slot} with {tool(NS, t, k)}"
                for t, slot, *_ in TOOLS
                if t in COLOURED
            ],
            "title @s actionbar "
            + SNBT([{"text": "● ", "color": f"#{rgb:06x}"}, {"text": word, "color": "white"}]),
            sound("item.dye.use", 0.8, 1.1),
        )

    # ------------------------------------------------------------------ the strokes
    F(
        "retient",  # before a change: what the canvas shows
        *[f"execute {test} run {call(f'garde_{k}')}" for k, test in mine],
        "scoreboard players add @s mj_to_p 1",
        f"execute if score @s mj_to_p matches {STATES}.. run scoreboard players set @s mj_to_p 0",
        f"execute if score @s mj_to_h matches ..{STATES - 1} run scoreboard players add @s mj_to_h 1",
    )
    F(
        "annule",
        f"scoreboard players set @s mj_to_e {DONE}",
        "execute unless score @s mj_to_h matches 1.. run return run " + sound("block.note_block.bass", 0.6),
        "scoreboard players remove @s mj_to_h 1",
        "scoreboard players remove @s mj_to_p 1",
        f"execute if score @s mj_to_p matches ..-1 run scoreboard players set @s mj_to_p {STATES - 1}",
        *[f"execute {test} run {call(f'rend_{k}')}" for k, test in mine],
        sound("item.book.page_turn", 1, 0.8),
    )
    F(
        "efface",
        f"scoreboard players set @s mj_to_e {DONE}",
        call("retient"),
        *[f"execute {test} run {call(f'vide_{k}')}" for k, test in mine],
        sound("item.book.page_turn", 1, 1.2),
    )
    ink = [
        f'execute if score @s mj_to_c matches {k} run data modify storage {ST} p.c set value "{name}_concrete"'
        for k, name in enumerate(NAMES, 1)
    ]
    F(
        "debut",  # a new stroke
        call("retient"),
        *ink,
        f'execute {on(RUBBER)} run data modify storage {ST} p.c set value "white_concrete"',
        "scoreboard players operation #pu mj_n = #u mj_n",
        "scoreboard players operation #pv mj_n = #v mj_n",
        f"execute {on(BUCKET)} run return run {call('seau')}",
        f"scoreboard players set @s mj_to_e {STROKE}",
        call("suit"),
        call("point"),
        sound("item.brush.brushing.generic", 0.5, 1.3),
    )
    F(
        "suit",  # what the next tick starts from
        "scoreboard players operation @s mj_to_u = #u mj_n",
        "scoreboard players operation @s mj_to_v = #v mj_n",
    )
    F(
        "point",  # one dab of the brush at #pu, #pv
        "scoreboard players operation #x mj_n = #pu mj_n",
        "scoreboard players operation #x mj_n /= #1000 mj_n",
        "scoreboard players operation #x mj_n += #tx mj_n",
        "scoreboard players operation #y mj_n = #pv mj_n",
        "scoreboard players operation #y mj_n /= #1000 mj_n",
        "scoreboard players operation #y mj_n += #ty mj_n",
        *[put(f"p.{a}", f"#{a} mj_n") for a in "xy"],
        put("p.z", "#tz mj_n"),
        f"function {NS}:toile/la with storage {ST} p",
    )
    F("la", f"$execute positioned $(x) $(y) $(z) run function {NS}:toile/touche {{c:$(c)}}")
    F(
        "touche",
        *[
            f"$execute {on(k)} run fill ~{x1} ~{y1} ~ ~{x2} ~{y2} ~ $(c) replace #{NS}:toile"
            for k, boxes in TIPS.items()
            for x1, y1, x2, y2 in boxes
        ],
    )
    most = 3  # blocks beyond the edge a stroke still follows: no farther, another canvas may be there
    F(
        "trait",  # from the last point to this one
        *ink,
        f'execute {on(RUBBER)} run data modify storage {ST} p.c set value "white_concrete"',
        *[
            f"execute if score #{a} mj_n matches {test} run scoreboard players set #{a} mj_n {value}"
            for a, size in (("u", WIDE), ("v", HIGH))
            for test, value in (
                (f"..{-most * 1000}", -most * 1000),
                (f"{(size + most) * 1000}..", (size + most) * 1000),
            )
        ],
        "scoreboard players set #pas mj_n 0",
        *[
            line
            for a in "uv"
            for line in (
                f"scoreboard players operation #l{a} mj_n = @s mj_to_{a}",
                f"scoreboard players operation #e{a} mj_n = #{a} mj_n",
                f"scoreboard players operation #e{a} mj_n -= #l{a} mj_n",
                f"scoreboard players operation #abs mj_n = #e{a} mj_n",
                "execute if score #abs mj_n matches ..-1 run scoreboard players operation #abs mj_n *= #-1 mj_n",
                "scoreboard players operation #pas mj_n > #abs mj_n",
            )
        ],
        "execute if score #pas mj_n matches ..150 run return 0",  # the hand rests
        # a dab for each block of a fine line, fewer for a brush as wide as three
        f"execute {on(FINE)} run scoreboard players operation #pas mj_n /= #600 mj_n",
        f"execute unless {on(FINE)[3:]} run scoreboard players operation #pas mj_n /= #1500 mj_n",
        "scoreboard players add #pas mj_n 1",
        "scoreboard players set #k mj_n 0",
        call("suit"),
        call("avance"),
    )
    F(
        "avance",
        "scoreboard players add #k mj_n 1",
        *[
            line
            for a in "uv"
            for line in (
                f"scoreboard players operation #p{a} mj_n = #e{a} mj_n",
                f"scoreboard players operation #p{a} mj_n *= #k mj_n",
                f"scoreboard players operation #p{a} mj_n /= #pas mj_n",
                f"scoreboard players operation #p{a} mj_n += #l{a} mj_n",
            )
        ],
        call("point"),
        f"execute if score #k mj_n < #pas mj_n run {call('avance')}",
    )

    # ------------------------------------------------------------------ the bucket
    F(
        "seau",
        f"scoreboard players set @s mj_to_e {DONE}",
        "scoreboard players operation #x mj_n = #pu mj_n",
        "scoreboard players operation #x mj_n /= #1000 mj_n",
        "scoreboard players operation #x mj_n += #tx mj_n",
        "scoreboard players operation #y mj_n = #pv mj_n",
        "scoreboard players operation #y mj_n /= #1000 mj_n",
        "scoreboard players operation #y mj_n += #ty mj_n",
        *[put(f"p.{a}", f"#{a} mj_n") for a in "xy"],
        put("p.z", "#tz mj_n"),
        f"function {NS}:toile/verse with storage {ST} p",
        sound("item.bucket.empty", 0.6, 1.2),
    )
    F(
        "verse",
        "$execute positioned $(x) $(y) $(z) if block ~ ~ ~ $(c) run return 0",
        f"data remove storage {ST} p.a",
        *[
            f'$execute positioned $(x) $(y) $(z) if block ~ ~ ~ {name}_concrete run data modify storage {ST} p.a set value "{name}_concrete"'
            for name in NAMES
        ],
        f"$execute if data storage {ST} p.a positioned $(x) $(y) $(z) run function {NS}:toile/coule with storage {ST} p",
    )
    F(
        "coule",
        "$setblock ~ ~ ~ $(c)",
        *[
            f"$execute positioned {to} if block ~ ~ ~ $(a) run function {NS}:toile/coule {{a:$(a),c:$(c)}}"
            for to in ("~1 ~ ~", "~-1 ~ ~", "~ ~1 ~", "~ ~-1 ~")
        ],
    )
    names = ("t", "c", "e", "h", "p", "u", "v", "use")
    return dict(
        tick=[f"execute as @a[tag=mj_to] at @s run {call('tic')}"],
        load=[f"scoreboard objectives add mj_to_{k} dummy" for k in names]
        + [f"scoreboard players set #{k} mj_n {k}" for k in (-1, 600, 1000, 1500)],
    )
