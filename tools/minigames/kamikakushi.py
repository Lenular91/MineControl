"""Kamikakushi: the rules, as functions of the data pack (the train and the forest are in foret.py).

A story in scenes. ``#kamikakushi_e`` is the scene, ``_c`` its age in ticks: « acte_k » opens the scene k, then
« scene_k » runs every tick until the next one is opened. What only one player lives (steps, whispers, a face)
is drawn for each of them by « songe ».

 1 the train rides       4 the headlights          7 the path that repeats itself   10 silence
 2 a key in the bags     5 out of the train        8 the blue fires                 11 the flight
 3 the driver's cab      6 the path                9 the glade and who counts       12 the first houses
"""

import lampe
from efface import gone
from foret import BUSH, FL, PERIOD, RIDE, TZ
from village import Y

SHOCK, FLASH = 34, 9  # ticks of a face on the screen: when one is caught, when it only passes
FREE = 70  # ticks to break the roots
DARK = 100  # ticks without a single lamp before the way opens
SHARE = ((1, 3), (2, 4), (4, 5), (6, 6))  # from n players: dolls to bring back
SEES, STOP = 26, 12  # how far who counts looks for a move, and the ticks one has to stop
LATE = 200  # ticks that the first of the group waits for the others
CLUES = 4
PALE, GREY, RED, GOLD, BLUE = "#b9c8e8", "gray", "#ff5a5a", "#ffd65c", "#6fd0ff"
STATES = ("vivant", "prise", "sorti", "classe", "regarde", "moi", "proie", "porteur", "ami", "tete", "dedans")
LAMP = 'goat_horn[custom_data~{mj:"lampe"}]'
MASK = 'paper[custom_data~{mj:"visage"}]'
DOLL = 'paper[custom_data~{mj:"kokeshi"}]'
NUMBERS = ("un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit")
MISSING = (  # whose doll it was, in the order they come back; the last one is always the last
    "Kiyo, 9 ans, 1926. Elle croyait jouer à cache-cache.",
    "Haru, 1951. Il était revenu chercher la petite fille.",
    "Les jumeaux Aoki, 1963. Une seule poupée pour deux.",
    "Mme Tachibana, 1978. Elle avait entendu la voix de son fils.",
    "Un contrôleur, 1994. Son train est reparti sans lui.",
    "Pas de nom. La laine est encore humide.",
)
WHISPERS = (  # under the name of a friend, to one player only
    "attends moi",
    "t'es où ??",
    "viens voir ici",
    "c'est toi derrière moi ?",
    "pourquoi tu t'es arrêté",
    "j'entends quelqu'un pleurer",
    "ne te retourne pas",
    "je suis pas à côté de toi",
)
# « Kagome, kagome »: who stands behind you? In half tones from the lowest note
TUNE = (15, 15, 17, 15, None, 15, 15, 12, 10, 12, 15, 15, 12, 10, None, 12, 10, 8, 10, 12, 12, None)


def when(i):
    """What makes the bar change: the dolls are to be brought back, then she runs after everybody."""
    return (
        f"if score #{i}_e mj_n matches 9",
        f"if score #{i}_e mj_n matches 11",
        f"if score #{i}_e mj_n matches 6..",
    )


def rules(g, kit):
    """Writes the functions; returns the lines to run every tick, every second and at load."""
    i, NS, SC, SNBT, bar, leave = g["id"], kit.NS, kit.SC, kit.SNBT, kit.bar, kit.leave
    ST, DIM, cx = f"{NS}:{g['id']}", f"{NS}:arenes", g["x"]
    here = f"@a[tag=mj_{i}]"
    playing = f"@a[tag=mj_vivant_{i}]"
    inside = f"tag=mj_{i},scores={{mj_lieu={kit.number}}}"
    alive = "@a[tag=mj_km_vivant]"
    free = "@a[tag=mj_km_vivant,tag=!mj_km_prise,tag=!mj_km_sorti,scores={mj_km_choc=0}]"
    prey = "@a[tag=mj_km_proie,limit=1]"
    she = "@e[type=mannequin,tag=mj_km_elle,limit=1]"
    n = lambda k: f"#{i}_{k} mj_n"
    call = lambda name: f"function {NS}:{i}/{name}"
    F = lambda name, *lines: kit.W(kit.fn / f"{i}/{name}.mcfunction", "\n".join(lines) + "\n")
    at = lambda sel, name: f"execute as {sel} at @s run {call(name)}"
    there = lambda name: f"execute in {DIM} run {call(name)}"
    put = lambda k, v: f"scoreboard players set {n(k)} {v}"
    age = lambda c, *lines: [f"execute if score {n('c')} matches {c} run {line}" for line in lines]
    also = lambda sel, *more: f"{sel[:-1]},{','.join(more)}]"
    who = {"selector": "@s", "color": "white"}
    pitch = lambda tone: round(2 ** ((tone - 12) / 12), 3)

    def zone(x1, z1, x2, z2):
        """What a selector needs to find who stands between two corners, whatever their height."""
        return f"x={cx + min(x1, x2)},y=60,z={min(z1, z2)},dx={abs(x2 - x1)},dy=120,dz={abs(z2 - z1)}"

    def title(sel, big, small, col=PALE, stay=50):
        return [
            f"title {sel} times 5 {stay} 15",
            f"title {sel} subtitle " + SNBT({"text": small, "color": "white"}),
            f"title {sel} title " + SNBT({"text": SC(big), "color": col, "bold": True}),
        ]

    sound = lambda sel, what, vol=1, pitch=1, where="~ ~ ~": (
        f"execute as {sel} at @s run playsound {what} master @s {where} {vol} {pitch}"
    )
    near = lambda what, vol=1, pitch=1, where="~ ~ ~": (
        f"playsound {what} hostile {here} {where} {vol} {pitch}"
    )
    tell = lambda sel, *parts: f"tellraw {sel} " + SNBT(["", {"text": "◆ ", "color": PALE}, *parts])
    says = lambda sel, name, text, col="white": tell(
        sel, {"text": f"{name} : ", "color": GREY}, {"text": text, "color": col, "italic": True}
    )
    box = lambda c: " ".join(map(str, c))
    fill = lambda c, block: f"fill {box(c)} {block}"
    model = lambda name: f'components:{{"minecraft:item_model":"{NS}:npc/{name}"}}'
    display = lambda tags, what, size, block=0, more="": (
        f'summon item_display ~ ~ ~ {{Tags:["mj_km_ent",{",".join(json(t) for t in tags)}],teleport_duration:2,{more}'
        + (f"brightness:{{sky:0,block:{block}}}," if block else "")
        + f'item:{{id:"minecraft:paper",count:1,{model(what)}}},'
        "transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],"
        f"scale:[{size}f,{size}f,{size}f]}}}}"
    )

    def body(tags, skin, hat=None, size=1, yaw=0, slim=True):
        """The data of a mannequin: it never moves by itself, and nobody can hurt it."""
        return (
            f'{{Tags:["mj_km_ent",{",".join(json(t) for t in tags)}],immovable:1b,Invulnerable:1b,Silent:1b,'
            f"NoGravity:1b,hide_description:1b,Rotation:[{yaw}f,0f],"
            f'profile:{{texture:"{NS}:entity/npc/{skin}",model:"{"slim" if slim else "wide"}"}}'
            + (f',equipment:{{head:{{id:"minecraft:paper",count:1,{model(hat)}}}}}' if hat else "")
            + (f',attributes:[{{id:"minecraft:scale",base:{size}}}]' if size != 1 else "")
            + "}"
        )

    traveller = lambda k: ("voyageuse", None) if k % 3 == 1 else ("voyageur", None)
    of = lambda **what: {"condition": "minecraft:entity_properties", "entity": "this", "predicate": what}
    kit.data("predicate/km_bouge.json", of(movement={"horizontal_speed": {"min": 0.7}}))
    kit.data("tags/block/km_creux.json", {"values": ["minecraft:air", "minecraft:light"]})
    moves = f"if predicate {NS}:km_bouge"

    # ------------------------------------------------------------------ the place, as it was
    hedges, blind, bulb = g["hedges"], g["blind"], g["bulb"]
    shut = lambda c: fill(c, f"{BUSH} replace air")
    opened = lambda c: fill(c, "air replace azalea_leaves")
    at_ = lambda c: f"{c[0]} {c[1]} {c[2]}"
    lamps = lambda spots, lit: [f"setblock {at_(c)} {bulb}[lit={'true' if lit else 'false'}]" for c in spots]

    def iron(c, facing, open_):
        x, y, z = c
        return [
            f"setblock {x} {y + k} {z} iron_door[facing={facing},half={half},hinge=left,open={'true' if open_ else 'false'}]"
            for k, half in ((0, "lower"), (1, "upper"))
        ]

    rails = [(cx + x, Y + 3, TZ) for x in (-6, 1, 6)]  # where the headlights show her
    fires = [(x, y + 1, z) for x, y, z in g["fires"]]
    F(
        "ferme",  # everything that a game changes in the train and in the forest
        opened(hedges["back"]),
        shut(hedges["way"]),
        *map(shut, blind),
        opened(hedges["behind"]),
        shut(hedges["rope"]),
        *lamps(g["bulbs"], False),
        *lamps(g["ride_bulbs"], True),
        *lamps(g["heads"], False),
        *iron(g["cab"], "east", False),
        *[line for c in g["exits"] for line in iron(c, "south", False)],
        *[f"setblock {at_(c)} air" for c in rails],
        *[f"fill {at_(c)} {at_(c)} air replace light" for c in fires],
    )
    zero = [
        put(k, 0)
        for k in (
            *(
                "t",
                "e",
                "c",
                "id",
                "joue",
                "indices",
                "valise",
                "boucle",
                "noir",
                "passe",
                "clos",
                "pose",
                "but",
            ),
            *("h", "ht", "nb", "jusque", "rythme", "verrou", "manque", "sauves", "regle", "pris"),
        )
    ]
    clean = [
        f"execute as @e[type=marker,tag=mj_km_lum] at @s run {call('noir')}",
        gone("@e[tag=mj_km_ent]"),
        *zero,
        there("ferme"),
    ]
    F("pret", *clean, f"schedule clear {NS}:{i}/sortie")
    F("depart", *clean, *[f"tag {playing} remove mj_km_{k}" for k in STATES], at(playing, "vide"))
    own = ("lampe", "choc", "songe", "suivi", "echo", "flash", "repit", "voix")
    F(
        "vide",
        f"clear @s {LAMP}",
        f"clear @s {MASK}",
        f"clear @s {DOLL}",
        *[f"scoreboard players set @s mj_km_{k} 0" for k in own],
        "scoreboard players set @s mj_tir 0",
        f"attribute @s movement_speed modifier remove {NS}:km_choc",
        f"attribute @s jump_strength modifier remove {NS}:km_choc",
        f"attribute @s movement_speed modifier remove {NS}:km_poids",
    )

    # ------------------------------------------------------------------ the players
    F(
        "tirage",
        f"execute store result score {n('joue')} if entity {playing}",
        *[
            f"execute if score {n('joue')} matches {least}.. run {put('but', dolls)}"
            for least, dolls in SHARE
        ],
        f"execute as {playing} at @s run {call('entre')}",
        call("acte_1"),
    )
    F(
        "entre",
        f"scoreboard players add {n('id')} 1",
        call("vide"),
        f"scoreboard players operation @s mj_km_id = {n('id')}",
        "tag @s add mj_km_vivant",
        "team join mj_kami @s",
        "effect give @s resistance infinite 4 true",
        "scoreboard players set @s mj_km_songe 30",
        "scoreboard players set @s mj_km_repit 90",
        "scoreboard players set @s mj_km_voix 25",
        *lampe.give("km"),
    )
    F(
        "arrive",
        f"execute if score {n('t')} matches ..4 run return run tag @s add mj_vivant_{i}",
        f"execute if score {n('e')} matches 1..11 if entity {alive} run return run {call('rejoint')}",
        "tag @s add mj_km_regarde",
        call("regarde"),
    )
    F(
        "rejoint",  # the story is long: one comes in beside a friend, at any time
        "tag @a remove mj_km_ami",
        f"tag {also(free, 'sort=random', 'limit=1')} add mj_km_ami",
        f"execute unless entity @a[tag=mj_km_ami] run tag {also(alive, 'limit=1')} add mj_km_ami",
        f"tag @s add mj_vivant_{i}",
        "tp @s @a[tag=mj_km_ami,limit=1]",
        "execute if entity @a[tag=mj_km_ami,tag=mj_km_prise] run tag @s add mj_km_prise",
        "tag @a remove mj_km_ami",
        f"scoreboard players add {n('joue')} 1",
        f"execute at @s run {call('entre')}",
        f"execute if score {n('e')} matches 2.. run {call('allume')}",
        tell(here, who, {"text": " était dans un autre wagon.", "color": GREY}),
    )
    F(
        "regarde",
        "gamemode spectator @s",
        "scoreboard players set @s mj_tenu 0",
        *title("@s", "tu regardes", "vole où tu veux, et ne dis rien aux joueurs"),
        f"function {NS}:spectre/aide",
    )
    lamp = lampe.item(NS, GOLD)
    F("allume", f"item replace entity @s hotbar.0 with {lamp}", "scoreboard players set @s mj_km_lampe 1")
    lampe.rules(F, call, NS, "km")
    F(
        "clic",
        "scoreboard players set @s mj_tir 0",
        "scoreboard players add @s mj_km_lampe 1",
        "execute if score @s mj_km_lampe matches 2.. run scoreboard players set @s mj_km_lampe 0",
        "playsound block.lever.click master @s ~ ~ ~ 0.4 1.8",
    )
    F(
        "lampe",
        "scoreboard players operation #id mj_n = @s mj_km_id",
        lampe.mine("km"),
        "scoreboard players operation #feu mj_n = @s mj_km_lampe",
        "execute unless score @s mj_km_choc matches 0 run scoreboard players set #feu mj_n 0",
        "execute store result score #alea mj_n run random value 1..7",
        f"execute if score #alea mj_n matches 1..2 if entity {also(she, 'distance=..12')} run scoreboard players set #feu mj_n 0",
        "scoreboard players set #pas mj_n 0",
        f"execute if score #feu mj_n matches 0 run {call('eteint')}",
        f"execute if score #feu mj_n matches 1.. anchored eyes positioned ^ ^ ^ run {call('rayon')}",
        "tag @e[type=marker,tag=mj_km_ici] remove mj_km_ici",
    )

    # ------------------------------------------------------------------ faces, and who is seen for a moment
    mask = lambda k: (
        f'item replace entity @s armor.head with paper[item_model="{NS}:nuit",custom_name={{text:"...",italic:false}},'
        f'equippable={{slot:"head",camera_overlay:"{NS}:misc/kami_{k}",equip_sound:"minecraft:intentionally_empty"}},'
        'enchantments={"minecraft:binding_curse":1},enchantment_glint_override=false,custom_data={mj:"visage"}]'
    )
    F(
        "eclair",  # her smile, for less than half a second, to one player
        "execute unless score @s mj_km_choc matches 0 run return 0",
        f"scoreboard players set @s mj_km_flash {FLASH}",
        "scoreboard players set @s mj_km_repit 150",
        mask(4),
        "playsound entity.fox.screech master @s ~ ~ ~ 1 0.6",
        "playsound entity.enderman.scream master @s ~ ~ ~ 0.9 1.4",
    )
    F(
        "flash",
        "scoreboard players remove @s mj_km_flash 1",
        f"execute if score @s mj_km_flash matches 0 if score @s mj_km_choc matches 0 run clear @s {MASK}",
    )
    F(
        "apparait",  # the little girl, somewhere, for some ticks
        gone("@e[type=mannequin,tag=mj_km_fille]"),
        "$execute positioned $(x) $(y) $(z) run summon mannequin ~ ~ ~ "
        + body(["mj_km_fille"], "fille", "poupee", 0.72).replace("Rotation:[0f,0f]", "Rotation:[$(r)f,0f]"),
        "$scoreboard players set @e[type=mannequin,tag=mj_km_fille] mj_km_attend $(t)",
    )
    girl = lambda x, y, z, r, t: f"{call('apparait')} {{x:{cx + x},y:{y},z:{z},r:{r},t:{t}}}"
    F(
        "fille",  # as her, every tick
        "scoreboard players remove @s mj_km_attend 1",
        f"execute if score @s mj_km_attend matches 1.. if score {n('e')} matches ..4 run return 0",
        f"execute if score @s mj_km_attend matches 1.. if score {n('e')} matches 10 run return 0",
        "execute if score @s mj_km_attend matches 1.. unless entity @a[tag=mj_km_vivant,distance=..5] run return 0",
        "particle smoke ~ ~.7 ~ 0.2 0.5 0.2 0.01 20",
        near("entity.vex.ambient", 0.8, 0.5),
        f"function {NS}:efface",
    )
    F(
        "retourne",  # who stands there turns to the nearest player
        f"execute facing entity {also(alive, 'sort=nearest', 'limit=1')} feet run rotate @s ~ 0",
    )

    # ------------------------------------------------------------------ 1. the train rides
    F(
        "acte_1",
        put("e", 1),
        put("c", 0),
        *[
            f"execute in {DIM} positioned {x} {y + RIDE} {z} run summon item_display ~ ~ ~ "
            f'{{Tags:["mj_km_ent","mj_km_siege"],Rotation:[{yaw}f,0f],Passengers:[{{id:"minecraft:mannequin",'
            + body(["mj_km_gens"], traveller(k)[0], yaw=yaw, slim=k % 3 == 1)[1:]
            + "]}"
            for k, (x, y, z, yaw) in enumerate(g["people"])
        ],
        *[  # what the windows show: posts and trunks, that start again far behind
            f"execute in {DIM} run summon block_display {cx + 4 + 10 * k} {FL + RIDE - 4} {TZ + (-7.5 if k % 2 else 7)} "
            f'{{Tags:["mj_km_ent","mj_km_poteau"],teleport_duration:1,brightness:{{sky:0,block:{4 + k % 3}}},'
            f'block_state:{{Name:"minecraft:{"spruce_log" if k % 4 else "stripped_dark_oak_log"}"}},'
            "transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],"
            f"scale:[{0.5 + 0.3 * (k % 3)}f,14f,{0.5 + 0.3 * (k % 3)}f]}}}}"
            for k in range(10)
        ],
        *title(here, "Kamikakushi", "chapitre 1 : l'arrêt", PALE, 80),
        tell(
            here,
            {"text": "13 novembre, dernier train. Vous vous étiez endormis.", "color": GREY, "italic": True},
        ),
    )
    F(
        "defile",
        "tp @s ~1.7 ~ ~",
        f"execute if entity @s[x={cx + 104},y=0,z=0,dx=40,dy=300,dz=200] run tp @s ~-100 ~ ~",
    )
    F(
        "passante",
        "tp @s ~1.7 ~ ~",
        f"execute if entity @s[x={cx + 95},y=0,z=0,dx=40,dy=300,dz=200] run function {NS}:efface",
    )
    speaker = lambda text, low=1: [
        sound(here, "block.note_block.bell", 0.5, 1.2 * low),
        sound(here, "block.note_block.bell", 0.5, 0.95 * low),
        says(here, "Haut-parleur", text),
    ]
    F("nuit_train", *lamps(g["ride_bulbs"], False), sound(here, "block.copper_bulb.turn_off", 1, 0.6))
    F("jour_train", *lamps(g["ride_bulbs"], True), sound(here, "block.copper_bulb.turn_on", 1, 0.7))
    F(
        "debout",  # in the dark they left their seats: the aisle is full of them
        gone("@e[tag=mj_km_gens]"),
        "kill @e[tag=mj_km_siege]",
        *[
            f"execute positioned {cx + 33 + 2.4 * k:.1f} {FL + 1 + RIDE} {TZ + (0.1 if k % 2 else 0.9)} run summon mannequin ~ ~ ~ "
            + body(["mj_km_gens"], traveller(k)[0], slim=k % 3 == 1)
            for k in range(len(g["people"]))
        ],
        at("@e[type=mannequin,tag=mj_km_gens]", "retourne"),
    )
    F(
        "scene_1",
        at("@e[type=block_display,tag=mj_km_poteau]", "defile"),
        at("@e[type=mannequin,tag=mj_km_fille]", "passante"),
        f"scoreboard players operation #q mj_n = {n('c')}",
        "scoreboard players operation #q mj_n %= #20 mj_n",
        # the wheels, two by two
        *[
            f"execute if score #q mj_n matches {k} run " + sound(here, "block.chain.step", 0.7, tone)
            for k, tone in ((0, 0.5), (3, 0.6))
        ],
        "execute if score #q mj_n matches 10 run " + sound(here, "entity.minecart.riding", 0.12, 0.5),
        *age(110, *speaker("Prochain arrêt dans onze minutes.")),
        *age(230, *speaker("Merci de ne pas regarder par les fenêtres.")),
        *age(262, girl(8, FL + RIDE, TZ - 9, 0, 60)),
        *age(370, *speaker("Merci de ne pas descendre.", 0.9)),
        *age(402, girl(8, FL + RIDE + 1, TZ - 5.2, 0, 60)),
        *age(410, sound(here, "block.glass.hit", 1, 0.5)),
        *age(490, *speaker("Merci.", 0.7)),
        *age(540, call("nuit_train")),
        *age(546, at("@e[type=mannequin,tag=mj_km_gens]", "retourne")),
        *age(554, call("jour_train"), sound(here, "entity.enderman.stare", 0.4, 0.5)),
        *age(620, call("nuit_train")),
        *age(624, call("debout")),
        *age(632, call("jour_train"), sound(here, "entity.elder_guardian.curse", 0.6, 0.6)),
        *age(668, call("nuit_train")),
        *age(670, gone("@e[tag=mj_km_gens]")),
        *age(680, call("jour_train"), *speaker("Terminus.", 0.5)),
        *age(720, call("nuit_train"), sound(here, "block.grindstone.use", 1, 0.5)),
        *age(724, sound(here, "entity.minecart.riding", 1, 1.6)),
        *age(738, sound(here, "block.grindstone.use", 1, 0.6)),
        *age(745, f"effect give {alive} blindness 3 0 true", sound(here, "block.anvil.land", 0.6, 0.5)),
        *age(765, at(alive, "descend"), call("acte_2")),
    )
    F(
        "descend",  # the same train, standing still among the trees
        f"tp @s ~ ~-{RIDE} ~",
        call("allume"),
    )

    # ------------------------------------------------------------------ 2. the train has stopped
    cab, desk = g["cab"], g["desk"]
    F(
        "acte_2",
        put("e", 2),
        put("c", 0),
        "kill @e[tag=mj_km_poteau]",
        gone("@e[tag=mj_km_gens]"),
        "kill @e[tag=mj_km_siege]",
        gone("@e[tag=mj_km_fille]"),
        *[
            line
            for x, y, z in g["bags"]
            for line in (
                f"execute in {DIM} positioned {x} {y + 0.35:.2f} {z} run {display(['mj_km_bagage'], 'valise', 0.9)}",
                f'summon interaction {x} {y - 0.1:.2f} {z} {{Tags:["mj_km_ent","mj_km_valise"],width:1.05f,height:1f,response:1b}}',
            )
        ],
        f"summon interaction {cab[0] + 0.5} {cab[1]} {cab[2] + 0.5} "
        '{Tags:["mj_km_ent","mj_km_cabine"],width:1.1f,height:2f,response:1b}',
        # those who hang from the branches, and the statues of the path
        *[
            f"execute in {DIM} positioned {x} {y} {z} run summon mannequin ~ ~ ~ "
            + body(["mj_km_pendue", f"mj_km_{group}"], "poupee", "poupee", 0.5, (37 * k) % 360)
            for group, found in g["dolls"].items()
            for k, (x, y, z) in enumerate(found)
        ],
        *[
            f"execute in {DIM} positioned {x} {y} {z + (j - 2.5) * 1.3:.2f} run summon mannequin ~ ~ ~ "
            + body(["mj_km_statue", f"mj_km_s{j}"], "statue", None, 0.55, -90)
            for x, y, z in g["ledge"]
            for j in range(6)
        ],
        *[
            line
            for k, (x, y, z) in enumerate(g["letters"], 1)
            for line in (
                f"execute in {DIM} positioned {x + 0.5} {y + 0.7} {z + 0.5} run {display(['mj_spin', f'mj_km_l{k}'], 'lettre', 0.6, 6)}",
                f"summon interaction {x + 0.5} {y} {z + 0.5} "
                f'{{Tags:["mj_km_ent","mj_km_lettre","mj_km_l{k}"],width:1.4f,height:1.4f,response:1b}}',
            )
        ],
        # the first one waits higher, among the needles
        "execute as @e[type=mannequin,tag=mj_km_first] at @s if entity @s["
        + zone(-47, 60, -44, 63)
        + "] run tp @s ~ ~4 ~",
        *title(here, "", "le train s'est arrêté", PALE, 40),
        tell(
            here,
            {
                "text": "Tout le monde a disparu. La cabine du conducteur est fermée à clé.\n",
                "color": "white",
            },
            {
                "text": "   Fouillez les valises. Clic droit avec la lampe : l'allumer ou l'éteindre.",
                "color": GREY,
            },
        ),
    )
    clicked = (
        "execute on target if entity @s[tag=mj_km_vivant,scores={mj_km_choc=0}] run tag @s add mj_km_moi"
    )
    F(
        "valise",  # as the bag; what is in it depends on how many were opened before
        clicked,
        "data remove entity @s interaction",
        "execute unless entity @a[tag=mj_km_moi] run return 0",
        f"scoreboard players add {n('valise')} 1",
        near("block.chest.open", 0.7, 1.3),
        *[
            f"execute if score {n('valise')} matches {k} as @a[tag=mj_km_moi,limit=1] at @s run {call(f'valise_{k}')}"
            for k in range(1, 6)
        ],
        "tag @a remove mj_km_moi",
        "kill @s",
    )
    found = lambda text: tell(
        here, who, {"text": " ouvre une valise. ", "color": GREY}, {"text": text, "color": "white"}
    )
    F(
        "valise_1",
        found("Des vêtements d'enfant. Ils sont trempés."),
        "playsound entity.fishing_bobber.splash master @s ~ ~ ~ 0.4 0.6",
    )
    clue = lambda text: [
        f"scoreboard players add {n('indices')} 1",
        f"tellraw {here} "
        + SNBT(
            [
                "",
                {"text": "✎ Indice ", "color": GOLD, "bold": True},
                {"score": {"name": f"#{i}_indices", "objective": "mj_n"}, "color": GOLD, "bold": True},
                {"text": f"/{CLUES}  ", "color": GREY},
                *text,
            ]
        ),
        sound(here, "item.book.page_turn", 1, 0.7),
    ]
    read = lambda text: [{"text": text, "color": "white", "italic": True}]
    F(
        "valise_2",
        *clue(
            read(
                "Une photo de classe, 1926. Vingt élèves. Au dos, au crayon : "
                "« Vingt-et-un sur la photo. Qui a compté ? »"
            )
        ),
    )
    F(
        "valise_3",
        found("Un petit miroir. Quelqu'un est assis derrière."),
        call("eclair"),
    )
    F(
        "valise_4",
        found("Une boîte à musique. Elle joue toute seule."),
        *[
            f"schedule function {NS}:{i}/note_{k} {1 + 9 * k}t append"
            for k, tone in enumerate(TUNE)
            if tone is not None
        ],
    )
    for k, tone in enumerate(TUNE):
        if tone is not None:
            F(f"note_{k}", sound(alive, "block.note_block.chime", 0.5, pitch(tone)))
    F(
        "valise_5",
        found("Une clé, attachée à un ruban rouge."),
        "playsound block.chain.place master @s ~ ~ ~ 1 1.6",
        call("acte_3"),
    )
    F(
        "cabine",  # as the door of the driver
        clicked,
        "data remove entity @s interaction",
        "execute unless entity @a[tag=mj_km_moi] run return 0",
        f"execute if score {n('e')} matches 3 if score {n('c')} matches 90.. run return run {call('ouvre_cabine')}",
        near("block.chain.hit", 1, 0.6),
        *title("@a[tag=mj_km_moi]", "", "fermée à clé", PALE, 20),
        "tag @a remove mj_km_moi",
    )
    steps = lambda first, xs: [  # somebody walks on the roof
        line
        for k, x in enumerate(xs)
        for line in age(
            first + 7 * k,
            f"execute positioned {cx + x} {FL + 7} {TZ} run " + near("entity.zombie.step", 1.6, 0.5),
        )
    ]
    knock = lambda c, x: [
        line
        for k in (0, 9, 18)
        for line in age(
            c + k, f"execute positioned {cx + x} {FL + 2} {TZ + 5} run " + near("block.glass.hit", 1.6, 0.6)
        )
    ]
    F(
        "scene_2",
        *steps(180, range(66, 12, -3)),
        *knock(520, 40),
        *age(700, sound(alive, "block.wood.break", 0.7, 0.6, "^ ^ ^-9")),
        *age(860, f"execute as {also(alive, 'sort=random', 'limit=1')} at @s run {call('fenetre')}"),
        *steps(1300, range(14, 60, 3)),
        *knock(1700, 58),
        *age(2100, f"execute as {also(alive, 'sort=random', 'limit=1')} at @s run {call('fenetre')}"),
        *age(2400, put("c", 160)),
    )
    F(
        "fenetre",  # a face at the window beside a player; the ground is far too low for it
        "execute store result score #q mj_n run data get entity @s Pos[0]",
        f"execute store result storage {ST} f.x double 1 run scoreboard players get #q mj_n",
        f"data merge storage {ST} {{f:{{y:{FL + 0.9},z:{TZ - 4.5},r:0,t:26}}}}",
        f"{call('apparait')} with storage {ST} f",
        "playsound block.glass.hit master @s ~ ~ ~-3 1 0.5",
        "playsound entity.enderman.stare master @s ~ ~ ~ 0.5 0.6",
    )

    # ------------------------------------------------------------------ 3. the cab
    F(
        "acte_3",
        put("e", 3),
        put("c", 0),
        "kill @e[type=interaction,tag=mj_km_valise]",
    )
    F(
        "releve",  # the light comes back: they are all there, in the aisle, looking at you
        *lamps(g["bulbs"], True),
        *[
            f"execute positioned {x} {FL + 1} {TZ + (0.1 if k % 2 else 0.9)} run summon mannequin ~ ~ ~ "
            + body(["mj_km_gens"], traveller(k)[0], slim=k % 3 == 1)
            for k, x in enumerate(x0 + a for x0, _ in g["cars"] for a in (5.5, 9.5, 13.5))
        ],
        at("@e[type=mannequin,tag=mj_km_gens]", "retourne"),
        sound(here, "block.copper_bulb.turn_on", 1, 0.6),
    )
    F(
        "scene_3",
        *age(50, call("releve")),
        *age(66, gone("@e[tag=mj_km_gens]"), *lamps(g["bulbs"], False)),
        *age(66, sound(here, "entity.ghast.scream", 0.8, 0.5)),
        *age(90, *title(here, "", "la cabine, à l'avant du train", PALE, 40)),
        *steps(500, range(60, 14, -3)),
        *age(1200, put("c", 400)),
    )
    F(
        "ouvre_cabine",
        "tag @a remove mj_km_moi",
        "kill @s",
        *iron(cab, "east", True),
        near("block.iron_door.open", 1, 0.6),
        f'summon interaction {desk[0]} {desk[1]} {desk[2]} {{Tags:["mj_km_ent","mj_km_pupitre"],width:1.3f,height:1.6f,response:1b}}',
        f"tellraw {here} "
        + SNBT(
            [
                "",
                {"text": "✎ Carnet du conducteur\n", "color": GOLD, "bold": True},
                {
                    "text": "« 13 novembre. Elle est encore sur la voie. Chaque année je freine, chaque année il n'y a "
                    "personne sous les roues.\n",
                    "color": "white",
                    "italic": True,
                },
                {
                    "text": "Mon père disait : quand le chemin se répète, éteins ta lumière. Les feux bleus "
                    "connaissent la sortie.\n",
                    "color": BLUE,
                    "italic": True,
                },
                {"text": "Cette fois, je descends la chercher. »\n", "color": "white", "italic": True},
                {"text": "   Le bouton des phares est sur le pupitre.", "color": GREY},
            ]
        ),
        sound(here, "item.book.page_turn", 1, 0.7),
    )
    F(
        "pupitre",
        clicked,
        "data remove entity @s interaction",
        "execute unless entity @a[tag=mj_km_moi] run return 0",
        "tag @a remove mj_km_moi",
        "kill @s",
        call("acte_4"),
    )

    # ------------------------------------------------------------------ 4. the headlights
    beam = lambda c: f"setblock {at_(c)} light[level=13]"
    dark = [*lamps(g["heads"], False), *[f"setblock {at_(c)} air" for c in rails]]
    off = lambda c: age(c, *dark, sound(here, "block.copper_bulb.turn_off", 1, 0.6))
    on = lambda c, k: age(
        c, *lamps(g["heads"], True), beam(rails[k]), sound(here, "block.copper_bulb.turn_on", 1, 0.7)
    )
    F("acte_4", put("e", 4), put("c", 0), gone("@e[tag=mj_km_fille]"), near("block.lever.click", 1, 0.7))
    F(
        "scene_4",
        *on(10, 0),
        *age(10, girl(-5.5, Y + 1, TZ + 0.5, -90, 400)),
        *age(24, sound(here, "entity.enderman.stare", 0.4, 0.5)),
        *off(70),
        *age(78, girl(1.5, Y + 1, TZ + 0.5, -90, 400)),
        *on(86, 1),
        *off(118),
        *age(122, girl(6.5, Y + 1.4, TZ + 0.5, -90, 400)),
        *on(130, 2),
        *off(150),
        # against the glass
        *age(170, girl(9.3, FL + 1.1, TZ - 0.6, -90, 400)),
        *on(174, 2),
        *age(174, sound(here, "entity.ghast.scream", 1, 0.6), sound(here, "entity.fox.screech", 1, 0.5)),
        *off(188),
        *age(188, gone("@e[tag=mj_km_fille]")),
        *on(230, 0),
        *age(300, call("acte_5")),
    )

    # ------------------------------------------------------------------ 5. out of the train
    F(
        "acte_5",
        put("e", 5),
        put("c", 0),
        *[line for c in g["exits"] for line in iron(c, "south", True)],
        sound(here, "block.iron_door.open", 1, 0.5),
        girl(-9.5, Y + 1, 87.5, -70, 12000),
        tell(
            here,
            {"text": "Les portes se sont ouvertes toutes seules. ", "color": "white"},
            {"text": "Dehors, quelqu'un rit.", "color": GREY},
        ),
    )
    F(
        "scene_5",
        *age(30, sound(alive, "entity.witch.celebrate", 0.5, 1.9, "^ ^ ^14")),
        *age(400, sound(alive, "entity.witch.celebrate", 0.5, 1.9, "^ ^ ^14")),
        *age(800, put("c", 100)),
        # she does not wait
        f"execute as @e[type=mannequin,tag=mj_km_fille] at @s if entity {also(alive, 'distance=..13')} run scoreboard players set @s mj_km_attend 1",
        f"execute if entity {also(alive, zone(-24, 66, -12, 100))} run {call('acte_6')}",
    )

    # ------------------------------------------------------------------ 6. the path
    def gather(ahead, late):
        """Brings the last ones beside the first, once those waited long enough."""
        return [
            "tag @a remove mj_km_tete",
            f"tag {also(alive, 'tag=!mj_km_prise', ahead, 'limit=1')} add mj_km_tete",
            f"execute if entity @a[tag=mj_km_tete] as {also(alive, 'tag=!mj_km_prise', late)} at @s run {call('ramene')}",
            "tag @a remove mj_km_tete",
        ]

    F(
        "ramene",
        "effect give @s blindness 2 0 true",
        "tp @s @a[tag=mj_km_tete,limit=1]",
        "playsound block.creaking_heart.spawn master @s ~ ~ ~ 1 0.6",
        *title("@s", "", "la forêt t'a rapproché des autres", PALE, 20),
    )
    wait = (
        lambda ahead, late, then: [  # the first one passed: the others have a moment, unless they are all there
            f"execute if entity {also(alive, 'tag=!mj_km_prise', ahead)} run scoreboard players add {n('passe')} 1",
            f"execute if score {n('passe')} matches 1.. unless entity {also(alive, 'tag=!mj_km_prise', late)} run {put('passe', LATE)}",
            f"execute if score {n('passe')} matches {LATE}.. run {call(then)}",
        ]
    )
    F(
        "acte_6",
        put("e", 6),
        put("c", 0),
        put("passe", 0),
        gone("@e[type=mannequin,tag=mj_km_fille]"),
        *title(here, "la forêt", "chapitre 2", PALE, 70),
        sound(here, "entity.creaking.ambient", 1, 0.5),
        sound(here, "ambient.cave", 1, 0.6),
    )
    F(
        "ferme_retour",  # nobody goes back to the train
        *gather(zone(-90, -112, -26, 86), zone(-25, 40, 90, 112)),
        shut(hedges["back"]),
        put("clos", 1),
        sound(alive, "block.azalea_leaves.place", 1, 0.5),
        sound(alive, "block.wood.break", 1, 0.5, "^ ^ ^-6"),
        says(here, "Une voix d'enfant", "Vous êtes venus nombreux."),
    )
    once = lambda k, where: (  # what happens when the first player comes to a place, only once
        f"execute if score {n('regle')} matches {k - 1} if entity {also(alive, where)} run {call(f'chemin_{k}')}"
    )
    F(
        "scene_6",
        f"execute if score {n('clos')} matches 0 run {call('attend_retour')}",
        once(1, zone(-40, 60, -24, 78)),
        once(2, zone(-49, 50, -42, 68)),
        once(3, zone(-70, 40, -52, 56)),
        f"execute if entity {also(alive, zone(-80, -20, -50, 38))} run {call('acte_7')}",
    )
    F("attend_retour", *wait(zone(-90, -112, -26, 86), zone(-25, 40, 90, 112), "ferme_retour"))
    F(
        "chemin_1",
        put("regle", 1),
        sound(alive, "block.wood.break", 1, 0.5, "^4 ^ ^-5"),
        girl(-46, Y + 1, 60.5, -60, 70),
    )
    drop = "@e[type=mannequin,tag=mj_km_first,limit=1,sort=nearest,x={},y={},z={}]".format(
        cx - 45.5, Y + 6, 61.5
    )
    F(
        "chemin_2",  # it falls before their eyes and stays there, at the end of its chain
        put("regle", 2),
        f"execute as {drop} at @s run tp @s ~ ~-4 ~",
        f"execute as {drop} at @s run {call('retourne')}",
        sound(alive, "block.chain.break", 1, 0.5),
        sound(alive, "entity.fox.screech", 1, 0.7),
        sound(alive, "block.chain.place", 1, 0.5),
    )
    F(
        "chemin_3",
        put("regle", 3),
        at(alive, "voix"),
        sound(alive, "entity.witch.celebrate", 0.5, 1.8, "^ ^ ^-10"),
    )
    F(
        "lettre",  # as the interaction of a letter
        clicked,
        "data remove entity @s interaction",
        "execute unless entity @a[tag=mj_km_moi] run return 0",
        "tag @a remove mj_km_moi",
        *[
            f"execute if entity @s[tag=mj_km_l{k}] run {call(f'lettre_{k}')}"
            for k in range(1, len(g["letters"]) + 1)
        ],
        "kill @s",
    )
    for k, text in enumerate(
        (
            read(
                "« Maman, j'ai trouvé une amie dans la forêt. Elle sait compter jusqu'à nous tous. » Kiyo, 9 ans."
            ),
            read(
                "Un carnet de camp, 1951 : « On était six autour du feu. J'ai servi sept bols. Personne n'a rien dit. »"
            ),
            [
                *read("Les tombes n'ont pas de nom, seulement un nombre. La dernière est fraîche. Dessus : "),
                {"score": {"name": f"#{i}_joue", "objective": "mj_n"}, "color": RED, "bold": True},
                {"text": ".", "color": "white"},
            ],
        ),
        1,
    ):
        F(f"lettre_{k}", f"kill @e[type=item_display,tag=mj_km_l{k}]", *clue(text))

    # ------------------------------------------------------------------ 7. the path that repeats itself
    statues = "@e[type=mannequin,tag=mj_km_statue]"
    F(
        "acte_7",
        put("e", 7),
        put("c", 0),
        put("noir", 0),
        f"execute if score {n('clos')} matches 0 run {call('ferme_retour')}",
    )
    F(
        "scene_7",
        f"tag {also(alive, zone(-90, -120, -40, 28))} add mj_km_dedans",
        f"execute if score {n('boucle')} matches 0 if entity {also(alive, zone(-80, -120, -50, 8))} run {call('passage')}",
        f"execute if score {n('boucle')} matches 1 if entity {also(alive, zone(-80, -120, -50, -36))} run {call('passage')}",
        f"execute if entity {also(alive, zone(-90, -125, -50, -80))} run {call('tourne')}",
        f"execute if entity {also(alive, 'tag=mj_km_dedans', zone(-90, 38, -50, 60))} run {call('recule')}",
        # not one lamp: the way shows itself
        f"execute store result score #lampes mj_n if entity {also(alive, 'scores={mj_km_lampe=1}')}",
        f"execute if score #lampes mj_n matches 1.. run {put('noir', 0)}",
        f"execute if score #lampes mj_n matches 0 if score {n('boucle')} matches 1.. run {call('attend_noir')}",
        f"execute if score {n('noir')} matches {DARK}.. run {call('acte_8')}",
    )
    F(
        "tourne",  # the end of the third turn is the end of the second: nobody sees the difference
        gone("@e[type=mannequin,tag=mj_km_fille]"),
        f"execute as {also(alive, zone(-90, -125, -20, -16))} at @s run tp @s ~ ~ ~{PERIOD}",
        *gather(zone(-90, -90, -20, 30), zone(-90, 31, -20, 90)),
        call("passage"),
    )
    F(
        "recule",  # the same for who turns back
        gone("@e[type=mannequin,tag=mj_km_fille]"),
        f"execute as {also(alive, 'tag=mj_km_dedans', zone(-90, -28, -20, 60))} at @s run tp @s ~ ~ ~-{PERIOD}",
    )
    F(
        "attend_noir",
        f"scoreboard players add {n('noir')} 1",
        f"execute if score {n('noir')} matches 12 run stopsound {here} ambient",
        *[
            f"execute if score {n('noir')} matches {k} run "
            + sound(alive, "entity.warden.heartbeat", 0.8, 0.8)
            for k in (25, 45, 62, 76, 88)
        ],
        f"execute if score {n('noir')} matches 60 run "
        + sound(alive, "entity.player.breath", 0.9, 0.5, "^ ^1.5 ^-1"),
    )
    F(
        "passage",  # once more by the same place; something changed
        f"scoreboard players add {n('boucle')} 1",
        *[f"execute if score {n('boucle')} matches {k} run {call(f'passage_{k}')}" for k in range(1, 7)],
        f"execute if score {n('boucle')} matches 7.. run {call('passage_7')}",
    )
    F(
        "passage_1",  # they all look where you come from
        f"execute as {statues} at @s run rotate @s 0 0",
        sound(alive, "block.wood.break", 0.8, 0.5, "^-5 ^ ^-6"),
    )
    F(
        "passage_2",
        f"execute as {statues} at @s run rotate @s 90 0",
        sound(alive, "entity.witch.celebrate", 0.5, 1.8, "^ ^ ^-10"),
        *title(here, "", "vous êtes déjà passés ici", PALE, 40),
        at(alive, "voix"),
    )
    F(
        "passage_3",  # they have your faces
        f"execute as {statues} at @s run rotate @s -90 0",
        *[
            f"execute as {also(alive, 'sort=random', 'limit=1')} run {call('portrait')} {{j:{j}}}"
            for j in range(6)
        ],
        sound(alive, "block.stone.place", 1, 0.5),
        says(here, "Une voix d'enfant", "La lumière ment."),
    )
    F(
        "portrait",
        "tag @s add mj_km_moi",
        "item replace entity @s weapon.offhand with player_head",
        'item modify entity @s weapon.offhand {function:"minecraft:fill_player_head",entity:"this"}',
        "$execute as @e[type=mannequin,tag=mj_km_s$(j)] run data modify entity @s profile set from entity "
        "@a[tag=mj_km_moi,limit=1] "
        'equipment.offhand.components."minecraft:profile"',
        "item replace entity @s weapon.offhand with air",
        "tag @s remove mj_km_moi",
    )
    F(
        "passage_4",  # nobody on the ledge, but her
        gone(statues),
        *[
            f"execute positioned {x} {y} {z} run summon mannequin ~ ~ ~ "
            + body(["mj_km_seule"], "fille", "poupee", 0.72, -90)
            for x, y, z in g["ledge"]
        ],
        tell(
            here,
            {"text": "Le carnet du conducteur : ", "color": GREY},
            {"text": "« quand le chemin se répète, éteins ta lumière ».", "color": BLUE, "italic": True},
        ),
    )
    F(
        "passage_5",  # she is behind
        gone("@e[type=mannequin,tag=mj_km_seule]"),
        at(also(alive, "sort=random", "limit=1"), "eclair"),
        sound(alive, "entity.creaking.activate", 1, 0.5, "^ ^ ^-7"),
    )
    plain = lambda text: tell(here, {"text": text, "color": BLUE, "bold": True})
    F(
        "passage_6",
        plain("Les feux bleus ne se montrent que dans le noir. Éteignez vos lampes."),
        at(alive, "voix"),
    )
    F(
        "passage_7",
        plain("Éteignez toutes les lampes, sans exception, et attendez cinq secondes dans le noir."),
        sound(alive, "entity.warden.nearby_closest", 1, 0.7),
    )

    # ------------------------------------------------------------------ 8. the blue fires
    F(
        "bifurque",  # everybody in the second turn, the only one whose side way leads on
        f"execute as {also(alive, zone(-90, -125, -56, -52))} at @s run tp @s ~ ~ ~{PERIOD}",
        f"execute as {also(alive, zone(-90, 12, -40, 90))} at @s run tp @s ~ ~ ~-{PERIOD}",
    )
    F(
        "acte_8",
        put("e", 8),
        put("c", 0),
        put("passe", 0),
        gone("@e[type=mannequin,tag=mj_km_fille]"),
        f"execute as {also(alive, zone(-90, -125, -40, -43))} at @s run tp @s ~ ~ ~{PERIOD}",
        f"execute as {also(alive, zone(-90, 3, -20, 90))} at @s run tp @s ~ ~ ~-{PERIOD}",
        opened(hedges["way"]),
        *[
            line
            for x, y, z in fires
            for line in (
                f"fill {x} {y} {z} {x} {y} {z} light[level=8] replace air",
                f'summon block_display {x + 0.1} {y - 0.6:.1f} {z + 0.1} {{Tags:["mj_km_ent","mj_km_feu"],'
                'brightness:{sky:15,block:15},block_state:{Name:"minecraft:soul_fire"},'
                "transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],"
                "scale:[.8f,.8f,.8f]}}",
            )
        ],
        sound(alive, "block.soul_sand.place", 1, 0.5),
        sound(alive, "block.bell.resonate", 0.7, 0.6),
        tell(
            here,
            {"text": "Des feux bleus s'allument sur le côté du chemin. ", "color": BLUE},
            {"text": "Gardez vos lampes éteintes.", "color": GREY},
        ),
    )
    F(
        "rallume",  # a lamp drives them away
        put("e", 7),
        put("noir", 0),
        put("passe", 0),
        shut(hedges["way"]),
        *[f"fill {at_(c)} {at_(c)} air replace light" for c in fires],
        "kill @e[type=block_display,tag=mj_km_feu]",
        sound(alive, "block.fire.extinguish", 0.8, 0.6),
        tell(here, {"text": "La lumière a chassé les feux.", "color": GREY}),
    )
    F(
        "scene_8",
        call("bifurque"),
        "execute at @e[type=block_display,tag=mj_km_feu] run particle soul_fire_flame ~.4 ~.6 ~.4 0.2 0.3 0.2 0.01 1",
        f"execute store result score #lampes mj_n if entity {also(alive, 'scores={mj_km_lampe=1}')}",
        f"execute if score #lampes mj_n matches 1.. unless entity {also(alive, zone(-57, -50, 0, 0))} run return run {call('rallume')}",
        *wait(zone(-18, -60, 70, 30), zone(-90, -125, -19, 90), "acte_9"),
    )

    # ------------------------------------------------------------------ 9. the glade
    ax, ay, az = g["altar"]
    hx, hy, hz = g["hollow"]
    spots = lambda tag, found: [
        f'summon marker {x + 0.5} {y} {z + 0.5} {{Tags:["mj_km_ent","{tag}"]}}' for x, y, z in found
    ]
    F(
        "acte_9",
        *gather(zone(-18, -60, 70, 30), zone(-90, -125, -19, 90)),
        put("e", 9),
        put("c", 0),
        put("passe", 0),
        put("regle", 0),
        put("h", 0),
        put("ht", 500),
        shut(hedges["behind"]),
        "kill @e[type=block_display,tag=mj_km_feu]",
        *[f"fill {at_(c)} {at_(c)} air replace light" for c in fires],
        *spots("mj_km_lieu", g["comes"]),
        *spots("mj_km_cache", g["lost"]),
        f"scoreboard players operation #n mj_n = {n('but')}",
        f"execute as @e[type=marker,tag=mj_km_cache,sort=random,limit=1] at @s run {call('cache_un')}",
        "kill @e[type=marker,tag=mj_km_cache]",
        *title(here, "la clairière", "écoutez : elles pleurent", PALE, 60),
        tell(
            here,
            {"text": "Des poupées pleurent entre les arbres. ", "color": "white"},
            {"text": "Rapportez-les à l'autel, au milieu, une par une.", "color": GOLD},
        ),
    )
    F(
        "cache_un",
        call("pose_poupee"),
        "kill @s",
        "scoreboard players remove #n mj_n 1",
        f"execute if score #n mj_n matches 1.. as @e[type=marker,tag=mj_km_cache,sort=random,limit=1] at @s run {call('cache_un')}",
    )
    F(
        "pose_poupee",  # one of the lost dolls, here
        "execute positioned ~ ~.45 ~ run " + display(["mj_km_perdue"], "kokeshi", 0.75, 3),
    )
    F(
        "regles",  # at the altar, on a plate; it is the only help
        put("regle", 1),
        f"tellraw {here} "
        + SNBT(
            [
                "",
                {"text": "✎ Gravé sur l'autel\n", "color": GOLD, "bold": True},
                {"text": "« Quand elle compte, elle a le dos tourné.\n", "color": "white", "italic": True},
                {
                    "text": "Quand elle se retourne, ne bouge plus, et n'aie pas de lumière. »",
                    "color": RED,
                    "italic": True,
                },
            ]
        ),
        sound(here, "item.book.page_turn", 1, 0.7),
    )
    F(
        "scene_9",
        f"execute if score {n('regle')} matches 0 positioned {ax + 0.5} {ay} {az + 2} if entity {also(alive, 'distance=..9')} run {call('regles')}",
        f"execute if score {n('regle')} matches 0 if score {n('c')} matches 300 run {call('regles')}",
        f"scoreboard players operation #q mj_n = {n('c')}",
        "scoreboard players operation #q mj_n %= #20 mj_n",
        f"execute if score #q mj_n matches 7 as @e[type=item_display,tag=mj_km_perdue] at @s run {call('pleure')}",
        f"execute if score #q mj_n matches 0 run {call('compte_poupees')}",
        *[
            f"execute if score #q mj_n matches {k} as {free} at @s run {call('mains')}"
            for k in (2, 6, 10, 14, 18)
        ],
        call("elle"),
        f"execute if entity {also(alive, 'tag=mj_km_prise')} run {call('serrure')}",
        call("juge"),
        f"execute if score {n('pose')} >= {n('but')} run {call('acte_10')}",
    )
    F(
        "pleure",
        "execute store result score #alea mj_n run random value 1..4",
        f"execute if score #alea mj_n matches 1 if score {n('h')} matches 0..1 run playsound entity.ghast.ambient neutral {here} ~ ~ ~ 1.3 1.8",
        f"execute if score #alea mj_n matches 2 if score {n('h')} matches 0..1 run playsound entity.baby_wolf.whine neutral {here} ~ ~ ~ 1.3 0.7",
    )
    F(
        "mains",
        f"execute if entity @s[tag=mj_km_porteur] positioned {ax + 0.5} {ay} {az + 0.8} if entity @s[distance=..2.9] run return run {call('rend')}",
        "execute if entity @s[tag=!mj_km_porteur] as @e[type=item_display,tag=mj_km_perdue,distance=..1.7,limit=1]"
        f" run {call('trouvee')}",
    )
    F("trouvee", f"execute as {also(free, 'sort=nearest', 'limit=1')} at @s run {call('ramasse')}", "kill @s")
    F(
        "ramasse",
        "tag @s add mj_km_porteur",
        f'item replace entity @s hotbar.4 with paper[item_model="{NS}:npc/kokeshi",custom_name={{text:"Poupée",'
        f'color:"{GOLD}",italic:false}},custom_data={{mj:"kokeshi"}},max_stack_size=1]',
        f"attribute @s movement_speed modifier add {NS}:km_poids -0.12 add_multiplied_total",
        "playsound entity.baby_wolf.whine master @s ~ ~ ~ 1 0.6",
        *title("@s", "", "elle serre ta main. Ramène-la à l'autel", GOLD, 40),
        tell(here, who, {"text": " porte une poupée.", "color": GREY}),
    )
    F(
        "lache",  # it stays where its bearer was caught
        "execute unless entity @s[tag=mj_km_porteur] run return 0",
        "tag @s remove mj_km_porteur",
        f"clear @s {DOLL}",
        f"attribute @s movement_speed modifier remove {NS}:km_poids",
        call("pose_poupee"),
    )
    F(
        "rend",
        "tag @s remove mj_km_porteur",
        f"clear @s {DOLL}",
        f"attribute @s movement_speed modifier remove {NS}:km_poids",
        f"scoreboard players add {n('pose')} 1",
        *[
            f"execute if score {n('pose')} matches {k} positioned {ax + 0.5 + (k - 3.5) * 0.45:.2f} {ay + 1.9} {az - 0.4:.1f} run "
            + display(["mj_km_rendue"], "kokeshi", 0.6, 8)
            for k in range(1, SHARE[-1][1] + 1)
        ],
        *[
            f"execute if score {n('pose')} matches {k} unless score {n('pose')} >= {n('but')} run "
            + tell(here, {"text": text, "color": "white", "italic": True})
            for k, text in enumerate(MISSING[:-1], 1)
        ],
        f"execute if score {n('pose')} >= {n('but')} run "
        + tell(here, {"text": MISSING[-1], "color": RED, "italic": True}),
        sound(here, "block.bell.use", 0.8, 0.5),
    )
    F(
        "compte_poupees",  # somebody left with one: it is found again near the altar
        f"execute unless score {n('e')} matches 9 run return 0",
        "execute store result score #n mj_n if entity @e[type=item_display,tag=mj_km_perdue]",
        f"execute store result score #q mj_n if entity {also(alive, 'tag=mj_km_porteur')}",
        "scoreboard players operation #n mj_n += #q mj_n",
        f"scoreboard players operation #n mj_n += {n('pose')}",
        "scoreboard players set #q mj_n 0",
        f"execute if score #n mj_n >= {n('but')} run return run {put('manque', 0)}",
        f"scoreboard players add {n('manque')} 1",
        f"execute unless score {n('manque')} matches 3.. run return 0",
        put("manque", 0),
        f"execute in {DIM} positioned {ax + 5.5} {ay} {az + 4.5} run {call('pose_poupee')}",
    )

    # Who counts: 0 away, 1 comes, 2 counts, 3 looks, 4 runs at somebody, 5 breathes in a face
    F(
        "elle",
        f"execute if score {n('h')} matches 0 run return run {call('attend')}",
        f"execute unless entity {she} run return run {call('eloigne')}",
        f"execute if score {n('h')} matches 1 as {she} at @s run return run {call('approche')}",
        f"execute if score {n('h')} matches 2 as {she} at @s run return run {call('compte')}",
        f"execute if score {n('h')} matches 3 as {she} at @s run return run {call('regarde_tous')}",
        f"execute if score {n('h')} matches 4 as {she} at @s run return run {call('fond')}",
        f"execute if score {n('h')} matches 5 as {she} at @s run return run {call('respire')}",
    )
    F(
        "attend",
        f"scoreboard players remove {n('ht')} 1",
        f"execute if score {n('ht')} matches 40 run " + sound(alive, "block.bell.use", 0.5, 0.5),
        f"execute if score {n('ht')} matches ..0 if entity {free} run {call('revient')}",
    )
    counter = lambda size: body(["mj_km_elle"], "compteuse", "longs", size)
    F(
        "revient",
        f"execute at {free} run tag @e[type=marker,tag=mj_km_lieu,distance=..17] add mj_km_pres",
        f"execute as @e[type=marker,tag=mj_km_lieu,tag=!mj_km_pres,sort=random,limit=1] at @s run summon mannequin ~ ~ ~ {counter(1.45)}",
        "tag @e[type=marker,tag=mj_km_pres] remove mj_km_pres",
        f"execute unless entity {she} run return run {put('ht', 40)}",
        put("h", 1),
        put("ht", 0),
        "tag @a remove mj_km_proie",
        # those who carry a doll first
        f"execute at {she} run tag {also(free, 'tag=mj_km_porteur', 'sort=nearest', 'limit=1')} add mj_km_proie",
        f"execute unless entity @a[tag=mj_km_proie] at {she} run tag {also(free, 'sort=nearest', 'limit=1')} add mj_km_proie",
        f"execute at {she} run " + near("entity.creaking.activate", 2, 0.5),
    )
    toward = lambda speed: f"execute facing entity {prey} feet rotated ~ 0 run tp @s ^ ^ ^{speed} ~ 0"
    lost_ = f"execute unless entity {also(free, 'tag=mj_km_proie')} run return run {call('eloigne')}"
    F(
        "approche",
        lost_,
        f"scoreboard players add {n('ht')} 1",
        toward(0.17),
        f"scoreboard players operation #q mj_n = {n('ht')}",
        "scoreboard players operation #q mj_n %= #20 mj_n",
        "execute if score #q mj_n matches 0 run " + near("block.mangrove_roots.step", 1.2, 0.6),
        "execute if score #q mj_n matches 10 run " + near("block.hanging_roots.step", 1.2, 0.6),
        f"execute if entity {also(alive, 'tag=mj_km_proie', 'distance=..9')} run return run {call('commence')}",
        f"execute if score {n('ht')} matches 260.. run {call('commence')}",
    )
    F(
        "commence",  # up to one more than there are players
        put("h", 2),
        put("ht", 0),
        put("nb", 0),
        put("rythme", 24),
        f"execute store result score {n('jusque')} if entity {alive}",
        f"scoreboard players add {n('jusque')} 1",
        f"execute if score {n('jusque')} matches ..2 run {put('jusque', 3)}",
        f"execute if score {n('jusque')} matches {len(NUMBERS) + 1}.. run {put('jusque', len(NUMBERS))}",
        f"execute facing entity {prey} feet run rotate @s ~180 0",
        sound(alive, "entity.warden.sniff", 0.7, 0.6),
    )
    F(
        "compte",
        f"scoreboard players add {n('ht')} 1",
        f"execute if score {n('ht')} < {n('rythme')} run return 0",
        put("ht", 0),
        f"execute store result score {n('rythme')} run random value 9..22",
        f"execute if score {n('nb')} >= {n('jusque')} run return run {call('se_tourne')}",
        f"scoreboard players add {n('nb')} 1",
        *[
            f"execute if score {n('nb')} matches {k} run {call(f'chiffre_{k}')}"
            for k in range(1, len(NUMBERS) + 1)
        ],
    )
    for k, word in enumerate(NUMBERS, 1):
        F(
            f"chiffre_{k}",
            f"title {alive} times 0 16 6",
            f"title {alive} subtitle " + SNBT({"text": word + "...", "color": PALE, "italic": True}),
            f'title {alive} title ""',
            near("entity.vex.ambient", 1.6, round(0.5 + 0.04 * k, 2)),
            sound(alive, "block.note_block.basedrum", 0.9, round(0.5 + 0.05 * k, 2)),
        )
    F(
        "se_tourne",
        put("h", 3),
        put("ht", 0),
        f"execute facing entity {also(free, 'sort=nearest', 'limit=1')} feet run rotate @s ~ 0",
        f"title {alive} times 0 {STOP + 8} 10",
        f"title {alive} subtitle " + SNBT({"text": "ne bouge plus", "color": RED, "bold": True}),
        f'title {alive} title ""',
        near("entity.creaking.freeze", 2, 0.5),
        sound(alive, "entity.enderman.stare", 0.7, 0.5),
    )
    F(
        "regarde_tous",
        f"scoreboard players add {n('ht')} 1",
        f"execute if score {n('ht')} matches {STOP}.. as {also(free, f'distance=..{SEES}')} at @s run {call('regarde_un')}",
        f"execute unless score {n('h')} matches 3 run return 0",
        f"scoreboard players operation #q mj_n = {n('ht')}",
        "scoreboard players operation #q mj_n %= #20 mj_n",
        # her head goes from one to the other
        f"execute if score #q mj_n matches 0 facing entity {also(free, 'sort=random', 'limit=1')} feet run rotate @s ~ 0",
        "execute if score #q mj_n matches 0 run " + near("entity.creaking.twitch", 1.6, 0.6),
        f"execute if score {n('ht')} matches 90.. run {call('souffle')}",
    )
    F(
        "regarde_un",  # as each player in her sight
        f"execute unless score {n('h')} matches 3..5 run return 0",
        f"execute if score @s mj_km_lampe matches 1 run return run {call('vu')}",
        f"execute if predicate {NS}:km_bouge run {call('vu')}",
    )
    F(
        "vu",
        f"execute if score {n('h')} matches 4 run return 0",
        "tag @a remove mj_km_proie",
        "tag @s add mj_km_proie",
        put("h", 4),
        put("ht", 0),
        "playsound entity.elder_guardian.curse master @s ~ ~ ~ 1 0.8",
        f"execute at {she} run " + near("entity.enderman.scream", 2, 0.5),
    )
    F(
        "fond",
        lost_,
        f"scoreboard players add {n('ht')} 1",
        toward(0.75),
        f"execute at @s as {also(free, 'tag=mj_km_proie', 'distance=..1.6')} at @s run return run {call('par_elle')}",
        f"execute if score {n('ht')} matches 100.. run {call('eloigne')}",
    )
    F("par_elle", call("attrape"), call("eloigne"))
    F(
        "souffle",  # nobody moved: she comes to look closer
        put("h", 5),
        put("ht", 0),
        "tag @a remove mj_km_proie",
        f"tag {also(free, f'distance=..{SEES}', 'sort=random', 'limit=1')} add mj_km_proie",
        f"execute unless entity @a[tag=mj_km_proie] run return run {call('eloigne')}",
        f"execute at {prey} rotated ~ 0 positioned ^ ^ ^1.5 facing entity {prey} feet run tp @s ~ ~ ~ ~ 0",
        f"execute as {prey} at @s run playsound entity.player.breath master @s ~ ~ ~ 1 0.5",
        f"execute as {prey} at @s run playsound entity.warden.nearby_closest master @s ~ ~ ~ 1 0.7",
    )
    F(
        "respire",
        lost_,
        f"scoreboard players add {n('ht')} 1",
        f"execute if score {n('ht')} matches {STOP}.. as {also(free, 'tag=mj_km_proie')} at @s run {call('regarde_un')}",
        f"execute if score {n('h')} matches 5 if score {n('ht')} matches 45.. run {call('eloigne')}",
    )
    F(
        "eloigne",
        f"execute at {she} run particle smoke ~ ~1.3 ~ 0.4 1 0.4 0.01 50",
        f"execute at {she} run " + near("entity.creaking.death", 1, 0.6),
        gone("@e[type=mannequin,tag=mj_km_elle]"),
        "tag @a remove mj_km_proie",
        put("h", 0),
        f"execute store result score {n('ht')} run random value 200..340",
        f"scoreboard players operation #q mj_n = {n('pose')}",
        "scoreboard players operation #q mj_n *= #20 mj_n",
        f"scoreboard players operation {n('ht')} -= #q mj_n",
    )

    # ------------------------------------------------------------------ caught
    F(
        "attrape",
        "execute unless entity @s[tag=mj_km_vivant,tag=!mj_km_prise,scores={mj_km_choc=0}] run return 0",
        f"scoreboard players set @s mj_km_choc {SHOCK}",
        call("lache"),
        f"attribute @s movement_speed modifier add {NS}:km_choc -1 add_multiplied_total",
        f"attribute @s jump_strength modifier add {NS}:km_choc -1 add_multiplied_total",
        mask(1),
        "playsound entity.ghast.scream master @s ~ ~ ~ 1 0.5",
        "playsound entity.fox.screech master @s ~ ~ ~ 1 0.5",
        "playsound entity.elder_guardian.curse master @s ~ ~ ~ 1 0.8",
        near("entity.ghast.scream", 2, 0.5),
        tell(here, who, {"text": " a disparu.", "color": RED}),
    )
    F(
        "choc",
        "scoreboard players remove @s mj_km_choc 1",
        f"execute if score @s mj_km_choc matches {SHOCK - 7} run {mask(2)}",
        f"execute if score @s mj_km_choc matches {SHOCK - 12} run {mask(3)}",
        "execute if score @s mj_km_choc matches 1.. run return 0",
        f"clear @s {MASK}",
        f"attribute @s movement_speed modifier remove {NS}:km_choc",
        f"attribute @s jump_strength modifier remove {NS}:km_choc",
        call("cachot"),
    )
    F(
        "cachot",  # in the dead tree, with those of before
        "tag @s add mj_km_prise",
        f"tp @s {hx + 0.5} {hy} {hz + 0.5} 0 0",
        "effect give @s blindness 3 0 true",
        "playsound block.mangrove_roots.break master @s ~ ~ ~ 1 0.5",
        f"execute if score {n('joue')} matches 2.. run "
        + tell(
            here,
            who,
            {"text": " est dans l'arbre mort, au nord-est de la clairière. ", "color": "white"},
            {"text": "Restez devant ses racines pour les arracher.", "color": GREY},
        ),
    )
    F(
        "serrure",  # while somebody is in the tree
        f"execute positioned {hx + 0.5} {hy} {hz + 5.2} as {also(free, 'distance=..2.6', 'limit=1')} at @s run return run {call('force')}",
        f"execute if score {n('verrou')} matches 1.. run scoreboard players remove {n('verrou')} 1",
    )
    F(
        "force",
        f"scoreboard players add {n('verrou')} 1",
        f"scoreboard players operation #q mj_n = {n('verrou')}",
        "scoreboard players operation #q mj_n %= #20 mj_n",
        "execute if score #q mj_n matches 1 run " + near("block.mangrove_roots.break", 1, 0.6),
        bar({"text": "Tu arraches les racines...", "color": GOLD}),
        f"execute if score {n('verrou')} matches {FREE}.. run {call('libere')}",
    )
    F(
        "libere",
        put("verrou", 0),
        *title(also(alive, "tag=mj_km_prise"), "libre", "ne la laisse pas te voir bouger", GOLD, 40),
        f"tp {also(alive, 'tag=mj_km_prise')} {hx + 0.5} {hy} {hz + 5.5} 0 0",
        f"execute positioned {hx + 0.5} {hy} {hz + 5} run " + near("block.wood.break", 1.5, 0.5),
        "tag @a remove mj_km_prise",
    )
    F(
        "juge",  # they are all in the tree: once more
        f"execute if entity {free} run return 0",
        f"execute if entity {also(alive, 'scores={mj_km_choc=1..}')} run return 0",
        f"execute if entity {also(alive, 'tag=mj_km_sorti')} run return 0",
        f"execute if entity {alive} run {call('recommence')}",
    )
    glade, flight = (cx - 7.5, Y + 1, -21.5, -90), (cx + 57.5, Y + 1, -31.5, -110)
    F(
        "recommence",  # the dolls on the altar stay there
        "tag @a remove mj_km_prise",
        put("verrou", 0),
        gone("@e[type=mannequin,tag=mj_km_elle]"),
        put("h", 0),
        put("ht", 300),
        f"effect give {alive} blindness 2 0 true",
        f"execute if score {n('e')} matches 9 run tp {alive} {' '.join(map(str, glade))} 0",
        f"execute if score {n('e')} matches 11 run tp {alive} {' '.join(map(str, flight))} 0",
        f"execute if score {n('e')} matches 11 run {put('ht', 50)}",
        *title(here, "", "elle recommence à compter", RED, 50),
        sound(alive, "block.bell.use", 1, 0.5),
        sound(alive, "entity.witch.celebrate", 0.6, 1.8, "^ ^ ^-6"),
    )

    # ------------------------------------------------------------------ 10. silence, then the flight
    F(
        "acte_10",
        put("e", 10),
        put("c", 0),
        gone("@e[type=mannequin,tag=mj_km_elle]"),
        "tag @a remove mj_km_proie",
        put("h", 0),
        f"execute if entity {also(alive, 'tag=mj_km_prise')} run {call('libere')}",
    )
    F(
        "tait",
        f"stopsound {here} ambient",
        f"stopsound {here} hostile",
        f"stopsound {here} neutral",
    )
    voice = lambda c, word, where: age(
        c,
        f"title {alive} times 0 14 6",
        f"title {alive} subtitle " + SNBT({"text": word, "color": RED, "italic": True}),
        f'title {alive} title ""',
        sound(alive, "entity.vex.ambient", 0.9, 0.5, where),
    )
    F(
        "scene_10",
        *age(1, call("tait")),
        *age(60, call("tait"), girl(26.5, Y + 1, -12.5, 180, 90)),
        *age(90, *title(alive, "", "merci", PALE, 30)),
        *voice(170, "un...", "^3 ^ ^-3"),
        *voice(192, "deux...", "^-3 ^ ^-3"),
        *voice(210, "trois...", "^ ^ ^-2"),
        *voice(224, "quatre", "^ ^ ^-1"),
        *voice(234, "cinq", "^ ^1 ^1"),
        *age(244, call("acte_11")),
    )
    F(
        "acte_11",
        put("e", 11),
        put("c", 0),
        put("h", 0),
        put("ht", 60),
        put("passe", 0),
        opened(hedges["rope"]),
        *title(here, "courez", "le torii, à l'est !", RED, 50),
        sound(here, "entity.ghast.scream", 1, 0.5),
        sound(here, "entity.wither.spawn", 0.4, 0.6),
        says(here, "Une voix d'enfant", "À mon tour de chercher.", RED),
    )
    F(
        "scene_11",
        f"execute if score {n('h')} matches 0 run scoreboard players remove {n('ht')} 1",
        f"execute if score {n('h')} matches 0 if score {n('ht')} matches ..0 run {call('surgit')}",
        f"execute if score {n('h')} matches 1 as {she} at @s run {call('poursuit')}",
        f"execute if entity {also(alive, 'tag=mj_km_prise')} run {call('serrure')}",
        # the dolls of the last way laugh when one passes
        f"execute as @e[type=mannequin,tag=mj_km_flight] at @s if entity {also(alive, 'distance=..6')} run {call('rit')}",
        f"execute as {also(free, zone(-24, -112, 11, -84))} at @s run {call('sauve')}",
        f"execute if entity {also(alive, 'tag=mj_km_sorti')} run scoreboard players add {n('passe')} 1",
        call("juge"),
        f"execute if score {n('passe')} matches 1.. unless entity {free} unless entity {also(alive, 'scores={mj_km_choc=1..}')}"
        f" run return run {call('acte_12')}",
        f"execute if score {n('passe')} matches 600.. run {call('acte_12')}",
    )
    F(
        "surgit",  # from the far side of the glade
        put("h", 1),
        f"execute positioned {cx + 6.5} {Y + 1} -18.5 run summon mannequin ~ ~ ~ {counter(1.8)}",
        f"execute at {she} run " + near("entity.enderman.scream", 3, 0.5),
    )
    F(
        "poursuit",
        "tag @a remove mj_km_proie",
        f"tag {also(free, 'sort=nearest', 'limit=1')} add mj_km_proie",
        "execute unless entity @a[tag=mj_km_proie] run return 0",
        # fast when far, a little slower than who runs when near
        f'data modify storage {ST} v.v set value "0.62"',
        *[
            f'execute if entity {also(alive, "tag=mj_km_proie", f"distance=..{far}")} run data modify storage {ST} v.v set value "{speed}"'
            for far, speed in ((24, 0.4), (14, 0.29), (6, 0.25))
        ],
        f"{call('foule')} with storage {ST} v",
        f"scoreboard players operation #q mj_n = {n('c')}",
        "scoreboard players operation #q mj_n %= #20 mj_n",
        "execute if score #q mj_n matches 0 run " + near("entity.creaking.attack", 2, 0.5),
        "execute if score #q mj_n matches 10 run " + near("block.wood.break", 2, 0.5),
        f"execute at @s as {also(free, 'distance=..1.7', 'limit=1')} at @s run {call('attrape')}",
    )
    F("foule", "$" + toward("$(v)"))
    F(
        "rit",
        "tag @s remove mj_km_flight",
        call("retourne"),
        near("entity.witch.celebrate", 1.5, 1.9),
        near("block.chain.break", 1.2, 0.6),
        "tp @s ~ ~-.6 ~",
    )
    F(
        "sauve",
        "tag @s add mj_km_sorti",
        "tag @s add mj_km_classe",
        "scoreboard players set @s mj_place 1",
        f"scoreboard players add {n('sauves')} 1",
        *title("@s", "une lumière", "tu as traversé la forêt", GOLD, 40),
        sound("@s", "block.bell.use", 0.8, 0.8),
        tell(here, who, {"text": " a atteint les premières maisons.", "color": GOLD}),
    )

    # ------------------------------------------------------------------ 12. the first houses
    F(
        "acte_12",
        put("e", 12),
        put("c", 0),
        put("h", 0),
        gone("@e[type=mannequin,tag=mj_km_elle]"),
        "tag @a remove mj_km_prise",
        "tag @a remove mj_km_proie",
        # one for all: those she kept come out of the trees
        f"tp {also(alive, 'tag=!mj_km_sorti')} {cx + 6.5} {Y + 1} -97.5 90 0",
        f"execute as {also(alive, 'tag=!mj_km_sorti')} at @s run {call('sauve')}",
    )
    score = lambda k, col=GOLD: {
        "score": {"name": f"#{i}_{k}", "objective": "mj_n"},
        "color": col,
        "bold": True,
    }
    F(
        "scene_12",
        *age(1, call("tait"), f"execute store result score {n('sauves')} if entity {alive}"),
        *age(50, *title(here, "le village", "chapitre 3 : à suivre", PALE, 80)),
        *age(150, tell(here, {"text": "Voyageurs descendus du train : ", "color": GREY}, score("sauves"))),
        *age(190, f"scoreboard players add {n('sauves')} 1"),
        *age(
            190,
            tell(here, {"text": "Voyageurs arrivés au village : ", "color": GREY}, score("sauves", RED)),
            sound(alive, "block.note_block.basedrum", 1, 0.5),
        ),
        *age(
            230,
            tell(
                here,
                {"text": "Indices trouvés : ", "color": GREY},
                score("indices"),
                {"text": f"/{CLUES}", "color": GREY},
            ),
        ),
        *age(290, call("fin")),
    )
    F(
        "fin",
        f"function {NS}:phase/{i}_3",
        put("e", 13),
        put("h", 0),
        f"execute as @e[type=marker,tag=mj_km_lum] at @s run {call('noir')}",
        gone("@e[tag=mj_km_ent]"),
        there("ferme"),
        f"tellraw {here} " + SNBT({"text": "Partie finie, retour au hub dans 8 secondes.", "color": GREY}),
        f"schedule function {NS}:{i}/sortie 160t",
    )
    F("sortie", f"execute as {here} at @s run {leave}")

    # ------------------------------------------------------------------ every tick
    F(
        "partie",
        f"scoreboard players add {n('t')} 1",
        f"execute if score {n('t')} matches 2.. as @a[{inside},tag=!mj_vivant_{i},tag=!mj_km_regarde] at @s run {call('arrive')}",
        f"execute if score {n('t')} matches 5 run {call('tirage')}",
        f"execute unless score {n('e')} matches 1..12 run return 0",
        # everybody left
        f"execute if score {n('t')} matches 20.. unless entity {alive} run return run {call('fin')}",
        f"scoreboard players add {n('c')} 1",
        at(also(alive, "scores={mj_tir=1..}"), "clic"),
        *[
            f"execute as @e[type=interaction,tag=mj_km_{name}] if data entity @s interaction at @s run {call(name)}"
            for name in ("valise", "cabine", "pupitre", "lettre")
        ],
        at(also(alive, "scores={mj_km_choc=1..}"), "choc"),
        at(also(alive, "scores={mj_km_flash=1..}"), "flash"),
        at(also(alive, "scores={mj_km_suivi=1..}"), "suit"),
        f"execute if score {n('e')} matches 2.. as @e[type=mannequin,tag=mj_km_fille] at @s run {call('fille')}",
        f"scoreboard players operation #q mj_n = {n('t')}",
        "scoreboard players operation #q mj_n %= #2 mj_n",
        f"execute if score #q mj_n matches 0 as {alive} at @s run {call('lampe')}",
        f"scoreboard players operation #scene mj_n = {n('e')}",
        *[f"execute if score #scene mj_n matches {k} run {call(f'scene_{k}')}" for k in range(1, 13)],
    )

    # ------------------------------------------------------------------ what only one player hears
    F(
        "suit",  # steps behind, that stop a moment after yours
        "scoreboard players remove @s mj_km_suivi 1",
        "scoreboard players operation #q mj_n = @s mj_km_suivi",
        "scoreboard players operation #q mj_n %= #5 mj_n",
        "execute unless score #q mj_n matches 0 run return 0",
        f"execute {moves} run scoreboard players set @s mj_km_echo 2",
        "execute if score @s mj_km_echo matches 1.. rotated ~ 0 run playsound block.gravel.step master @s ^ ^ ^-3.5 0.9 0.7",
        "execute if score @s mj_km_echo matches 1.. run scoreboard players remove @s mj_km_echo 1",
        "execute if score @s mj_km_suivi matches 0 run playsound entity.player.breath master @s ^ ^1.5 ^-1 0.8 0.6",
    )
    dreams = [  # in the train, then among the trees
        ("block.wood.break", "^4 ^ ^-6", 0.8, 0.5),
        ("entity.creaking.ambient", "^-7 ^2 ^-4", 0.9, 0.6),
        ("block.wood.break", "^-5 ^ ^-3", 0.9, 0.7),
        ("entity.vex.ambient", "^-1 ^1 ^-1", 0.6, 0.5),
        ("entity.witch.celebrate", "^ ^ ^-11", 0.6, 1.9),
        ("block.creaking_heart.idle", "^6 ^1 ^4", 1, 0.6),
        ("entity.phantom.flap", "^ ^8 ^", 1, 0.5),
        ("entity.fox.screech", "^-9 ^ ^-9", 0.5, 0.6),
        ("block.chain.step", "^3 ^4 ^3", 1, 0.5),
        ("entity.player.breath", "^ ^1.5 ^-1", 0.9, 0.6),
    ]
    aboard = [
        ("block.wood.step", "^ ^ ^-4", 1, 0.7),
        ("block.glass.hit", "^4 ^1 ^", 0.9, 0.6),
        ("block.iron_door.close", "^ ^ ^-12", 0.7, 0.6),
        ("entity.vex.ambient", "^-1 ^1 ^-1", 0.5, 0.5),
        ("entity.player.breath", "^ ^1.5 ^-1", 0.9, 0.6),
        ("block.chest.open", "^-6 ^ ^3", 0.6, 0.6),
    ]
    play = lambda found: [
        f"execute if score #alea mj_n matches {k} run return run playsound {what} master @s {where} {vol} {tone}"
        for k, (what, where, vol, tone) in enumerate(found, 1)
    ]
    F(
        "songe",
        "execute store result score @s mj_km_songe run random value 7..19",
        f"execute if score {n('e')} matches 1..4 run return run {call('songe_train')}",
        f"execute if score {n('e')} matches 10.. run return 0",
        f"execute store result score #alea mj_n run random value 1..{len(dreams) + 6}",
        *play(dreams),
        f"execute if score #alea mj_n matches {len(dreams) + 1}..{len(dreams) + 2} run return run scoreboard players set @s mj_km_suivi 120",
        f"execute if score #alea mj_n matches {len(dreams) + 3} if score @s mj_km_voix matches 0 run return run {call('voix')}",
        f"execute if score #alea mj_n matches {len(dreams) + 4} if score @s mj_km_repit matches 0 run return run {call('eclair')}",
        "scoreboard players set #pas mj_n 0",
        f"execute if score {n('h')} matches 0 rotated ~ 0 positioned ~ ~1 ~ run {call('ombre')}",
    )
    F(
        "songe_train",
        f"execute if score {n('e')} matches 1 run return 0",
        f"execute store result score #alea mj_n run random value 1..{len(aboard) + 1}",
        *play(aboard),
        "scoreboard players set @s mj_km_suivi 100",
    )
    F(
        "ombre",  # she stands at the edge of what one sees
        "scoreboard players add #pas mj_n 1",
        f"execute if score #pas mj_n matches ..13 positioned ^ ^ ^1 if block ~ ~ ~ #{NS}:km_creux run return run {call('ombre')}",
        "execute if score #pas mj_n matches ..8 run return 0",
        f"execute positioned ~ ~-1 ~ if block ~ ~ ~ #{NS}:km_creux unless block ~ ~-1 ~ #{NS}:km_creux run {call('silhouette')}",
    )
    F(
        "silhouette",
        gone("@e[type=mannequin,tag=mj_km_fille]"),
        "summon mannequin ~ ~ ~ " + body(["mj_km_fille"], "fille", "poupee", 0.72),
        "scoreboard players set @e[type=mannequin,tag=mj_km_fille] mj_km_attend 34",
        f"execute as @e[type=mannequin,tag=mj_km_fille] at @s run {call('retourne')}",
        "playsound entity.enderman.stare master @s ~ ~ ~ 0.5 0.5",
    )
    F(
        "voix",  # the forest writes to one player under the name of a friend; alone, under their own
        "scoreboard players set @s mj_km_voix 70",
        "tag @a remove mj_km_ami",
        "tag @s add mj_km_moi",
        f"tag {also(alive, 'tag=!mj_km_moi', 'sort=random', 'limit=1')} add mj_km_ami",
        "tag @s remove mj_km_moi",
        "execute unless entity @a[tag=mj_km_ami] run tag @s add mj_km_ami",
        f"execute store result score #alea mj_n run random value 1..{len(WHISPERS)}",
        *[
            f"execute if score #alea mj_n matches {k} run tellraw @s "
            + SNBT(["<", {"selector": "@a[tag=mj_km_ami,limit=1]"}, f"> {text}"])
            for k, text in enumerate(WHISPERS, 1)
        ],
        "tag @a remove mj_km_ami",
    )

    # ------------------------------------------------------------------ once a second
    goal = lambda k, *parts: f"execute if score {n('e')} matches {k} run return run " + bar(*parts)
    white = lambda text: {"text": text, "color": "white"}
    F(
        "role",
        "execute if score @s mj_retour matches 1.. run return 0",  # the way out is counting down
        "execute if entity @s[tag=mj_km_prise] run return run "
        + bar({"text": "Tu es dans l'arbre mort. Appelle à l'aide !", "color": RED}),
        goal(2, white("Fouillez les valises : il faut la clé de la cabine")),
        goal(3, white("Ouvrez la cabine, tout à l'avant du train")),
        goal(5, white("Descendez du train")),
        f"execute if score {n('e')} matches 7 if score {n('boucle')} matches 3.. run return run "
        + bar(white("Le chemin se répète")),
        goal("6..7", white("Suivez le chemin")),
        goal(8, {"text": "Suivez les feux bleus, sans lumière", "color": BLUE}),
        f"execute if score {n('e')} matches 9 if entity @s[tag=mj_km_porteur] run return run "
        + bar({"text": "Rapporte la poupée à l'autel", "color": GOLD}),
        f"execute if score {n('e')} matches 9 if score {n('h')} matches 0..1 run return run "
        + bar(white("Trouvez les poupées qui pleurent")),
        goal(11, {"text": "Cours !", "color": RED, "bold": True}),
    )
    beat = lambda r, vol, tone, more="": (
        f"execute if entity {also(she, f'distance=..{r}')} run {more}"
        f"playsound entity.warden.heartbeat master @s ~ ~ ~ {vol} {tone}"
    )
    F(
        "chaque",
        call("role"),
        f"execute if score {n('e')} matches 2.. unless items entity @s container.* {LAMP} unless items entity @s weapon.offhand {LAMP}"
        f" run item replace entity @s hotbar.0 with {lamp}",
        *[
            f"execute if score @s mj_km_{k} matches 1.. run scoreboard players remove @s mj_km_{k} 1"
            for k in ("repit", "voix", "songe")
        ],
        f"execute if score @s mj_km_songe matches 0 if score {n('h')} matches 0..1 run {call('songe')}",
        f"execute if score {n('h')} matches 0 run return 0",
        beat(8, 1, 1.3, "return run "),
        beat(16, 0.7, 1, "return run "),
        beat(26, 0.35, 0.8),
    )
    F(
        "horloge",
        f"effect give {alive} saturation 2 0 true",
        f"execute if score {n('e')} matches 1..12 as {alive} at @s run {call('chaque')}",
    )
    F("oublie", *[f"tag @s remove mj_km_{k}" for k in STATES])
    F(
        "sort",  # back in the lobby, or gone
        call("sans_lampe"),
        call("oublie"),
        "execute if entity @s[team=mj_kami] run team leave @s",
        "effect clear @s resistance",
        "effect clear @s blindness",
        call("vide"),
    )
    return dict(
        tick=[f"execute if score {n('p')} matches 2 in {DIM} run {call('partie')}"],
        second=[f"execute if score {n('p')} matches 2 in {DIM} run {call('horloge')}"],
        load=[
            *(f"scoreboard objectives add mj_km_{k} dummy" for k in ("id", *own, "attend")),
            "team add mj_kami",
            "team modify mj_kami nametagVisibility never",  # a name would be read through the trees
            "team modify mj_kami collisionRule never",
        ],
    )


def json(text):
    return f'"{text}"'
