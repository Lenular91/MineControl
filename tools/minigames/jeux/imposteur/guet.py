"""The impostor: what tells who is where, and how the impostor goes unseen.

The map in the hand, the great map of the plan room (how many in each room), the mirrors (four views of the ship),
the shelf of those who live, and the passages behind the golden screens.
"""

from jeux.imposteur import epreuves, mobilier
from jeux.imposteur.besognes import NUMBER, ROOM, STAGES
from jeux.imposteur.epreuves import FLAT, MAP_X, lay
from jeux.imposteur.navire import ALIVE, CABINS, CELL, EYES, MAP, NAMES, PASSAGES, ROOMS, UNDER, Y

BEHIND = [room for rooms in PASSAGES for room in rooms]  # number of a screen, from 1
SLIDE = 8  # ticks before one goes through
WAY_OUT = 20  # added to the number of a screen: from its cabin
MODEL = 1.7  # size of the ship on its table


def write(c, g):
    F, call, bar, say, one, ST, DIM, i, n = c.F, c.call, c.bar, c.say, c.one, c.ST, c.DIM, c.i, c.n
    SNBT, mine, game, cx = c.SNBT, c.mine, c.game, c.cx
    GREY, YELLOW, RED = c.GREY, c.YELLOW, c.RED
    rooms = list(ROOMS)
    shift = lambda who, v: f"scoreboard players {'add' if v >= 0 else 'remove'} {who} mj_n {abs(v)}"
    box = lambda room: (
        f"x={cx + ROOMS[room][0]},y={Y},z={ROOMS[room][1]},dx={ROOMS[room][2] - ROOMS[room][0]},dy=8,"
        f"dz={ROOMS[room][3] - ROOMS[room][1]}"
    )

    # ------------------------------------------------------------------ the map in the hand
    F(
        "ou_suis_je",  # c.o: the mark on the map
        "execute store result score #x mj_n run data get entity @s Pos[0]",
        shift("#x", 78 - cx),
        "execute if score #x mj_n matches ..0 run scoreboard players set #x mj_n 0",
        "execute if score #x mj_n matches 163.. run scoreboard players set #x mj_n 163",
        f"execute store result score #z mj_n run data get entity @s Pos[2] {FLAT / 2}",
        "scoreboard players add #z mj_n 20",
        "execute if score #z mj_n matches ..0 run scoreboard players set #z mj_n 0",
        "execute if score #z mj_n matches 39.. run scoreboard players set #z mj_n 39",
        f"execute store result storage {ST} c.x int 1 run scoreboard players get #x mj_n",
        f"execute store result storage {ST} c.z int 1 run scoreboard players get #z mj_n",
        f"{call('marque')} with storage {ST} c",
        f"{call('marque_colle')} with storage {ST} c",
    )
    F(
        "marque",
        f"$data modify storage {ST} c.a set from storage {ST} ici.avant[$(x)]",
        f"$data modify storage {ST} c.b set from storage {ST} ici.signe[$(z)]",
        f"$data modify storage {ST} c.d set from storage {ST} ici.apres[$(x)]",
    )
    F("marque_colle", f'$data modify storage {ST} c.o set value "$(a)$(b)$(d)"')
    here = lambda name, k: (
        f"@s[tag=mj_im_t{NUMBER[name]}"
        + (f",scores={{mj_im_st{NUMBER[name]}={k}}}]" if len(STAGES[name]) > 1 else "]")
    )
    to_mend = [
        ("coeur", ("main_1",)),
        ("serre", ("code_1", "code_2")),
        ("noir", ("lumieres",)),
        ("brouille", ("appel",)),
    ]
    F(
        "carte",
        f"data modify storage {ST} c set value {{{','.join(f's{k}:0' for k in range(1, len(rooms) + 1))}}}",
        call("ou_suis_je"),
        *[
            f"execute if score {n('brouille')} matches 0 if entity {here(name, k)} run data modify storage {ST} c.s{rooms.index(ROOM[place]) + 1} set value 1"
            for name, stages in STAGES.items()
            for k, (place, _) in enumerate(stages)
            if not (name == "fioles" and k == 1)
        ],
        *[
            f"execute if score {n(key)} matches 1 run data modify storage {ST} c.s{rooms.index(ROOM[place]) + 1} set value 1"
            for key, places in to_mend
            for place in places
        ],
        "tag @s add mj_im_fen",
        f"{call('ouvre_carte')} with storage {ST} c",
    )
    F(
        "ouvre_carte",
        "$zmenu open mj_im_carte @s false o:$(o) "
        + " ".join(f"s{k}:$(s{k})" for k in range(1, len(rooms) + 1)),
    )

    # ------------------------------------------------------------------ the great map
    dots = []
    for k, room in enumerate(rooms, 1):
        x1, z1, x2, z2, *_ = ROOMS[room]
        x = MAP[0] + ((x1 + x2) / 2 - 1.5) * 0.2877 / 16 * MODEL
        z = MAP[1] + (z1 + z2) / 2 * 0.2095 / 16 * MODEL
        dots.append(
            f"execute in {DIM} run summon text_display {c.at_block(x, z, 2.75)} {{Tags:[mj_im_ent,mj_im_decor,mj_im_pt,mj_im_pt_{k}],"
            f'billboard:"center",background:0,brightness:{{sky:15,block:15}},text:"",'
            f"transformation:{{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],scale:[.8f,.8f,.8f]}}}}"
        )
    c.furniture += dots
    F(
        "plan",  # once a second, when somebody looks at it
        *[
            line
            for k, room in enumerate(rooms, 1)
            for line in (
                f"execute store result score #v mj_n if entity @a[tag=mj_im_vivant,gamemode=adventure,{box(room)}]",
                f"execute store result score #w mj_n if entity @e[type=mannequin,tag=mj_im_present,{box(room)}]",
                "scoreboard players operation #v mj_n += #w mj_n",
                f"execute as @e[tag=mj_im_pt_{k},limit=1] run {call('point')}",
            )
        ],
    )
    F(
        "point",
        f"execute if score {n('brouille')} matches 1 run return run data modify entity @s text set value "
        + SNBT({"text": "?", "color": RED}),
        'execute if score #v mj_n matches 0 run return run data modify entity @s text set value ""',
        "data modify entity @s text set value "
        + SNBT(["", {"text": "⏺", "color": YELLOW}, c.number("#v", col="white")]),
    )

    # ------------------------------------------------------------------ the mirrors
    views = [
        f"execute in {DIM} run summon item_display {c.at_block(x, z, y - 1)} {{Tags:[mj_im_ent,mj_im_decor,mj_im_vue_{k}],"
        f"Rotation:[{c.yaw(to[0] - x, to[2] - z)}f,{c.pitch(to[0] - x, to[1] - y, to[2] - z)}f]}}"
        for k, (_, (x, y, z), to) in enumerate(EYES, 1)
    ]
    c.furniture += views
    F(
        "clic_camera",
        "execute unless entity @s[tag=mj_im_vivant] run return 0",
        f"execute if score {n('brouille')} matches 1 run return run "
        + bar(say("Les miroirs sont troubles", RED)),
        f"execute if score {n('crise')} matches 1.. run return run "
        + bar(say("Pas pendant une alerte !", RED)),
        call("dedouble"),
        "tag @s add mj_pv_attend",  # the rules of who watches leave them alone
        "gamemode spectator @s",
        "scoreboard players set @s mj_im_tache 0",
        "scoreboard players set @s mj_im_vue 0",
        call("vue_suivante"),
    )
    F(
        "dedouble",  # their body stays in front of the mirror, and can be struck
        c.look_up,
        f"{call('double')} with storage {ST} a",
        "tp @e[tag=mj_im_neuf,type=mannequin,limit=1] ~ ~ ~ ~ 0",
        "data modify entity @e[tag=mj_im_neuf,type=mannequin,limit=1] profile.id set from entity @s UUID",
        "scoreboard players operation @e[tag=mj_im_neuf] mj_im_id = @s mj_im_id",
        "tag @e[tag=mj_im_neuf] remove mj_im_neuf",
    )
    F("double", c.body("standing", "mj_im_double,mj_im_present"))
    F(
        "vue_suivante",
        "scoreboard players add @s mj_im_vue 1",
        f"execute if score @s mj_im_vue matches {len(EYES) + 1}.. run scoreboard players set @s mj_im_vue 1",
        *[
            f"execute if score @s mj_im_vue matches {k} run spectate @e[tag=mj_im_vue_{k},limit=1] @s"
            for k in range(1, len(EYES) + 1)
        ],
        mine("block.amethyst_block.resonate", 0.7, 1.4),
        call("yeux"),
    )
    F(
        "yeux",  # an eye that glows: somebody looks through it
        *[
            f"execute {how} entity @a[scores={{mj_im_vue={k}}}] run data modify entity @e[tag=mj_im_oeil_{k},limit=1] "
            f'item.components."minecraft:item_model" set value "{c.NS}:im/{model}"'
            for k in range(1, len(EYES) + 1)
            for how, model in (("if", "oeil_ouvert"), ("unless", "oeil"))
        ],
    )
    F(
        "regarde",  # every tick, as who looks through a mirror
        f"execute if predicate {c.NS}:im_accroupi run return run {call('rentre')}",
        f"execute unless predicate {c.NS}:im_saute run scoreboard players set @s mj_im_b 0",
        f"execute if predicate {c.NS}:im_saute if score @s mj_im_b matches 0 run {call('vue_suivante')}",
        f"execute if predicate {c.NS}:im_saute run scoreboard players set @s mj_im_b 1",
    )
    F(
        "rentre",
        "scoreboard players set @s mj_im_vue 0",
        "gamemode adventure @s",
        "scoreboard players operation #k mj_n = @s mj_im_id",
        "tag @s add mj_im_revient",
        f"execute as @e[type=mannequin,tag=mj_im_double] if score @s mj_im_id = #k mj_n at @s run {call('rejoint_corps')}",
        "tag @s remove mj_im_revient",
        "tag @s remove mj_pv_attend",
        'title @s actionbar ""',
        call("yeux"),
    )
    F("rejoint_corps", f"tp {one('revient')} ~ ~ ~ ~ ~", c.gone("@s"))
    F(
        "aide_miroir",
        *[
            f"execute if score @s mj_im_vue matches {k} run "
            + bar(
                say(f"{name[0].upper()}{name[1:]}   ", "white"),
                {"keybind": "key.jump", "color": c.ROSE},
                say(" vue suivante   "),
                {"keybind": "key.sneak", "color": c.ROSE},
                say(" revenir"),
            )
            for k, (name, *_) in enumerate(EYES, 1)
        ],
    )

    # ------------------------------------------------------------------ the shelf
    F(
        "figurine",  # as a new player
        "scoreboard players operation #x mj_n = @s mj_im_id",
        shift("#x", cx + ALIVE[0] - 1),
        f"execute store result storage {ST} a.x int 1 run scoreboard players get #x mj_n",
        c.look_up,
        f"{call('figurine_pose')} with storage {ST} a",
    )
    F(
        "figurine_pose",
        f"$execute in {DIM} unless entity @e[tag=mj_im_fig_$(k)] run summon item_display $(x).5 {Y + 2} {ALIVE[1]}.5 "
        + mobilier.nbt("ninja", ("mj_im_ent", "mj_im_jeu", "mj_im_fig_$(k)"), 0, 0, 0.8).replace(
            '"minecraft:item_model":"minijeux:im/ninja"', '"minecraft:item_model":"minijeux:im/ninja_$(k)"'
        ),
    )
    F("eteint_figurine", c.look_up, f"{call('grise')} with storage {ST} a")
    F(
        "grise",
        f'$data modify entity @e[tag=mj_im_fig_$(k),limit=1] item.components."minecraft:item_model" set value "{c.NS}:im/ninja_0"',
    )

    # ------------------------------------------------------------------ the passages
    ways = {}
    for k, room in enumerate(BEHIND, 1):
        x, y, z, yaw, *_ = g["screens"][room]
        ways[WAY_OUT + k] = (room, x, y, z, yaw)
        cabin, cell = next((q, rooms_.index(room)) for q, rooms_ in enumerate(PASSAGES) if room in rooms_)
        dx, dz, a, b = CELL[cell]
        ways[k] = (
            room,
            cx + CABINS[cabin][0] + dx + a + 0.5,
            UNDER + 1,
            CABINS[cabin][1] + dz + b + 0.5,
            c.yaw(a, b),
        )
        F(
            f"glisse_{room}",
            *[
                f"execute as @e[tag=mj_im_pan_{where}{room},tag=mj_im_pan_{leaf}] run {call(f'glisse_{leaf}')}"
                for where in ("", "c_")
                for leaf in "gd"
            ],
            *[
                f"execute in {DIM} positioned {px} {py} {pz} run playsound {c.NS}:kami.im_passage master @a[tag=mj_{i},distance=..9] ~ ~ ~ 0.8 1"
                for _, px, py, pz, _ in (ways[k], ways[WAY_OUT + k])
            ],
        )
    for leaf, way in (("g", "-0.8f"), ("d", "0.8f")):
        F(
            f"glisse_{leaf}",
            f"data modify entity @s transformation.translation[0] set value {way}",
            "data merge entity @s {start_interpolation:0,interpolation_duration:5}",
            "scoreboard players set @s mj_im_j 18",
            "tag @s add mj_im_ouvert",
        )
    F(
        "referme",  # every tick, as a leaf that is open
        "scoreboard players remove @s mj_im_j 1",
        "execute if score @s mj_im_j matches 1.. run return 0",
        "tag @s remove mj_im_ouvert",
        "data modify entity @s transformation.translation[0] set value 0f",
        "data merge entity @s {start_interpolation:0,interpolation_duration:5}",
    )
    F(
        "paravent",  # #o: the screen one clicked
        f"execute {game} unless entity @s[tag=mj_im_imposteur] run return run "
        + bar(say("Un beau paravent doré, rien de plus.")),
        "execute if score @s mj_im_saut matches 1.. run return 0",
        f"scoreboard players set @s mj_im_saut {SLIDE}",
        "scoreboard players operation @s mj_im_dest = #o mj_n",
        *[
            f"execute if score #o mj_n matches {k} run return run {call(f'glisse_{way[0]}')}"
            for k, way in sorted(ways.items())
        ],
    )
    F(
        "traverse",  # every tick, as who goes through
        "scoreboard players remove @s mj_im_saut 1",
        "execute if score @s mj_im_saut matches 1.. run return 0",
        *[
            f"execute if score @s mj_im_dest matches {k} in {DIM} run tp @s {x} {y} {z} {yaw} 0"
            for k, (_, x, y, z, yaw) in sorted(ways.items())
        ],
        f"execute if score @s mj_im_dest matches ..{WAY_OUT} run {call('autour')}",
    )
    signs = []
    for k, room in enumerate(BEHIND, 1):
        cabin, cell = next((q, rooms_.index(room)) for q, rooms_ in enumerate(PASSAGES) if room in rooms_)
        dx, dz, a, b = CELL[cell]
        x, z = CABINS[cabin][0] + dx + 0.42 * a, CABINS[cabin][1] + dz + 0.42 * b
        signs.append(
            f"execute in {DIM} run summon text_display {c.at_block(x, z, UNDER + 2.35 - Y)} {{Tags:[mj_im_ent,mj_im_decor,mj_im_pas_{k}],"
            f'Rotation:[{c.yaw(a, b)}f,0f],background:0,shadow:1b,brightness:{{sky:15,block:15}},text:{{text:"{NAMES[room]}",color:"{YELLOW}"}},'
            f"transformation:{{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],scale:[.7f,.7f,.7f]}}}}"
        )
    c.furniture += signs
    F(
        "autour",  # who would see them come out, for whom waits in a cabin
        *[
            line
            for k, room in enumerate(BEHIND, 1)
            for line in (
                f"execute in {DIM} positioned {' '.join(map(str, ways[WAY_OUT + k][1:4]))} store result score #v mj_n "
                f"if entity @a[tag=mj_im_vivant,tag=!mj_im_imposteur,distance=..9]",
                f"execute as @e[tag=mj_im_pas_{k},limit=1] run data modify entity @s text set value "
                + SNBT(
                    [
                        {"text": NAMES[room] + "\n", "color": YELLOW},
                        c.number("#v", col="white"),
                        {"text": " autour", "color": GREY, "bold": False},
                    ]
                ),
            )
        ],
    )
    texts = lambda v: "[" + ",".join(f'"{t}"' for t in v) + "]"
    row = epreuves.char
    full = {x: lay("ici_0", MAP_X + x - 78 - 4) for x in range(164)}
    c.load += [
        f"data modify storage {ST} ici.avant set value "
        + texts(full[x].split(row("ici_0"))[0] for x in full),
        f"data modify storage {ST} ici.apres set value "
        + texts(full[x].split(row("ici_0"))[1] for x in full),
        f"data modify storage {ST} ici.signe set value " + texts(row(f"ici_{k}") for k in range(40)),
    ]
    c.data("predicate/im_saute.json", c.keys(jump=True))
    c.data("predicate/im_accroupi.json", c.keys(sneak=True))
    return "saut", "dest", "vue"
