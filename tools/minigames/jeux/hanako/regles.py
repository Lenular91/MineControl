"""Hanako: the rules, as functions of the data pack (the school is in ecole.py).

Everybody plays together. Talismans are hidden in the rooms; each one brought to the altar of the hall puts out
some lights and makes the ghost faster. The last ones are in the old wing, where dolls move when nobody looks.

Hanako and the dolls are models without a mind (monstres.py). A walker knows its place (``mj_hn_zone``) and the one it
wants (``mj_hn_vers``); « suite » gives the ways out worth taking. It heads for a marker of its own: before the
way (step 0), then after it (step 1), then for what it wants once in the same place.
"""

from moteur.commun import GR, SNBT, T
from outils.dessin.maisons import OPEN
from outils.regles import lampe, monstres
from outils.regles.efface import gone
from rendu.hud import pill, raw, row, seg

EXIT_HOLD, RUN = 30, 60  # seconds: before the front door gives way, then to reach the torii
LONG = 15 * 60  # the longest game, in seconds
LATE = 60  # until then, who arrives plays
BATTERY, SPARE = 4800, 2400  # ticks of light at the start, and in a battery
BREATH = 120  # ticks one can run
CARRY = 2  # talismans in the hands
HELP = 90  # seconds without a talisman before a whisper names a room
FREE, ALONE = 80, 300  # ticks to force the lock, and for it to give way when nobody can come
SHOCK = 34  # ticks of her face on the screen
CALM, HEARD = 0.11, 0.17  # blocks in a tick, when she wanders, when she comes to a noise
CHASE, MORE, TOP = 225, 6, 262  # thousandths of a block in a tick: at first, for each talisman, at most
HUNT, LAST = 240, 255  # the same at the end, before and after the front door opens
DOLL = 0.17
HEAR_RUN, HEAR_WALK = 16, 6  # blocks
SHARE = (
    (1, 4, 2),
    (2, 5, 2),
    (3, 6, 2),
    (5, 7, 3),
    (7, 8, 3),
)  # from n players: talismans, those of the wing
DOLLS = ((1, 2), (3, 3), (5, 4), (7, 5))
PALE, GREY, RED, GOLD, GREEN = "#cbbcf2", "gray", "#ff5a5a", "#ffd65c", "#9be37a"
STATES = (
    "vivant",
    "prise",
    "deja",
    "casier",
    "vu",
    "sorti",
    "classe",
    "regarde",
    "moi",
    "proie",
    "aile",
    "cible",
)
LAMP = 'goat_horn[custom_data~{mj:"lampe"}]'
MASK = 'paper[custom_data~{mj:"visage"}]'
WING = ("dortoir", "poupees", "atelier", "passage_o", "passage_e", "galerie")
# « Sakura, sakura », slowly, in half tones from the lowest note of the chimes
TUNE = (
    15,
    15,
    17,
    None,
    15,
    15,
    17,
    None,
    15,
    17,
    18,
    17,
    15,
    17,
    15,
    11,
    None,
    None,
    10,
    6,
    10,
    11,
    10,
    10,
    6,
    5,
)
BELL = (10, 6, 8, 1, None, 1, 8, 10, 6)  # the four notes of a Japanese school


def when(i):
    """What makes the bar change: the front door is about to give way, then it is open."""
    return f"if score #{i}_e mj_n matches 2", f"if score #{i}_e mj_n matches 3"


def second_line(g, kit):
    """The second line of the screen: (condition, pills), the last one that applies wins."""
    i = g["id"]
    soon, open_ = (f"execute {c} run " for c in when(i))
    lives = pill("coeur", *kit.left("#ff8a8a", " en vie"))
    found = pill("fantome", raw("$(a)", "#ffd65c"), seg("/", GR), raw("$(b)", GR), seg(" talismans", GR))
    return [
        ("", row(found, lives, kit.live)),
        (soon, row(lives, pill("sablier", seg("La porte cède dans ", GR), *kit.digits("#ff8a8a")))),
        (open_, row(lives, pill("torii", seg("Fuyez ! ", "#9be37a"), *kit.digits("#ff8a8a")))),
    ]


def rules(g, kit):
    """Writes the functions; returns the lines to run every tick, every second and at load."""
    i, NS, SC, SNBT, bar, leave = g["id"], kit.NS, kit.SC, kit.SNBT, kit.bar, kit.leave
    ST, DIM = f"{NS}:hanako", f"{NS}:arenes"
    here = f"@a[tag=mj_{i}]"
    playing = f"@a[tag=mj_vivant_{i}]"  # the lost too, until they leave
    inside = f"tag=mj_{i},scores={{mj_lieu={kit.number}}}"
    alive = "@a[tag=mj_hn_vivant]"
    free = "@a[tag=mj_hn_vivant,tag=!mj_hn_prise,scores={mj_hn_choc=0}]"
    she = "@e[type=item_display,tag=mj_hn_elle,limit=1]"
    goal = "@e[type=marker,tag=mj_hn_but,limit=1]"
    step = "@e[type=marker,tag=mj_hn_la,limit=1]"
    n = lambda k: f"#{i}_{k} mj_n"
    call = lambda name: f"function {NS}:{i}/{name}"
    F = lambda name, *lines: kit.W(kit.fn / f"{i}/{name}.mcfunction", "\n".join(lines) + "\n")
    at = lambda sel, name: f"execute as {sel} at @s run {call(name)}"
    there = lambda name: f"execute in {DIM} run {call(name)}"
    put = lambda k, v: f"scoreboard players set {n(k)} {v}"
    test = lambda name: f"if predicate {NS}:hn_{name}"
    zones = [z[0] for z in g["zones"]]
    number = {name: k for k, name in enumerate(zones)}
    pitch = lambda tone: round(2 ** ((tone - 12) / 12), 3)
    who = {"selector": "@s", "color": "white"}

    def title(sel, big, small, col=PALE, stay=50):
        return [
            f"title {sel} times 5 {stay} 10",
            f"title {sel} subtitle " + SNBT({"text": small, "color": "white"}),
            f"title {sel} title " + SNBT({"text": SC(big), "color": col, "bold": True}),
        ]

    sound = lambda sel, what, vol=1, pitch=1: (
        f"execute as {sel} at @s run playsound {what} master @s ~ ~ ~ {vol} {pitch}"
    )
    near = lambda what, vol=1, pitch=1: f"playsound {what} hostile {here} ~ ~ ~ {vol} {pitch}"
    tell = lambda sel, *parts: f"tellraw {sel} " + SNBT(["", {"text": "◆ ", "color": PALE}, *parts])

    names = sorted({b.split("[")[0] for b in kit.map.values()})
    clear = ("glass", "slab", "stairs", "fence", "iron_bars", "cauldron", "chain", "candle", "skull", "bulb")
    kit.data(  # what hides a player from her; glass does not
        "tags/block/hn_opaque.json",
        {
            "values": [
                f"minecraft:{b}"
                for b in names
                if b in kit.FULL and not (b + "[").startswith(OPEN) and not any(k in b for k in clear)
            ]
        },
    )
    kit.data("tags/block/hn_creux.json", {"values": ["minecraft:air", "minecraft:light"]})
    of = lambda **what: {"condition": "minecraft:entity_properties", "entity": "this", "predicate": what}
    kit.data("predicate/hn_court.json", of(flags={"is_sprinting": True}))
    kit.data("predicate/hn_accroupi.json", of(flags={"is_sneaking": True}))
    kit.data("predicate/hn_bouge.json", of(movement={"horizontal_speed": {"min": 1.0}}))
    box = lambda a, b: f"{a[0]} {a[1]} {a[2]} {b[0]} {b[1]} {b[2]}"
    fill = lambda c, block: f"fill {box(c[:3], c[3:])} {block}"

    # ------------------------------------------------------------------ the school, as it was
    F(
        "ferme",  # everything that a game changes in the building
        *[f"fill {box(a, b)} air replace light" for _, a, b, _ in g["zones"]],
        *[fill(c, g["seal"]) for c in (*g["seals"], g["gate"])],
        *[f"setblock {x} {y} {z} {g['bulb']}[lit=true]" for x, y, z in g["bulbs"]],
        *[
            f"setblock {x} {y + k} {z} dark_oak_door[{kind},half={half},open={'true' if open_ else 'false'}]"
            for x, y, z, kind, open_ in g["doors"]
            for k, half in ((0, "lower"), (1, "upper"))
        ],
    )
    keep = ("t", "e", "pose", "but", "aile", "id", "verrou", "seule", "aide", "panne", "fuite", "joue")
    keep += ("h", "hc", "vu", "repos", "air", "sauves", "manque")
    zero = [put(k, 0) for k in keep]
    clean = [gone("@e[tag=mj_hn_ent]"), *zero, there("ferme")]
    F("pret", *clean, f"schedule clear {NS}:{i}/sortie")
    F("depart", *clean, *[f"tag {playing} remove mj_hn_{k}" for k in STATES], at(playing, "vide"))
    own = ("zone", "lampe", "pile", "souffle", "ofuda", "choc", "abri", "songe", "presse")
    F(
        "vide",  # nothing of the last game in the hands
        f"clear @s {LAMP}",
        f"clear @s {MASK}",
        *[f"scoreboard players set @s mj_hn_{k} 0" for k in own],
        "scoreboard players set @s mj_tir 0",
        f"attribute @s movement_speed modifier remove {NS}:hn_choc",
        f"attribute @s movement_speed modifier remove {NS}:hn_souffle",
        "attribute @s jump_strength modifier remove " + f"{NS}:hn_choc",
        "xp set @s 0 levels",
        "xp set @s 0 points",
    )

    # ------------------------------------------------------------------ the draw
    marker = lambda tag, c, score, value: (
        f'summon marker {c[0]} {c[1]} {c[2]} {{Tags:["mj_hn_ent","{tag}","mj_hn_neuf"]}}',
        f"scoreboard players set @e[type=marker,tag=mj_hn_neuf] {score} {value}",
        "tag @e[type=marker,tag=mj_hn_neuf] remove mj_hn_neuf",
    )
    middle = lambda c: (c[0] + 0.5, c[1], c[2] + 0.5)
    F(
        "tirage",
        f"execute store result score {n('joue')} if entity {playing}",
        "scoreboard players reset * mj_hn_capture",  # those who are away too
        f"execute as {playing} at @s run {call('entre')}",
        *[
            line
            for least, all_, there_ in SHARE
            for line in (
                f"execute if score {n('joue')} matches {least}.. run {put('but', all_)}",
                f"execute if score {n('joue')} matches {least}.. run {put('aile', there_)}",
            )
        ],
        call("cache"),
        *[
            line
            for x, y, z, yaw in g["lockers"]
            for line in (
                f"summon interaction {x - (yaw == 90) + (yaw == -90)} {y} {z + (yaw == 0) - (yaw == 180)} "
                f'{{Tags:["mj_hn_ent","mj_hn_porte"],width:1.02f,height:2f,response:1b,Rotation:[{yaw}f,0f]}}',
            )
        ],
        *[
            line
            for k, c in enumerate(g["bulbs"])  # they die in eight groups
            for line in marker("mj_hn_ampoule", middle(c), "mj_hn_piece", 1 + k * 8 // len(g["bulbs"]))
        ],
        *marker("mj_hn_but", g["middles"]["wc_haut"], "mj_hn_zone", number["wc_haut"]),
        put("e", 1),
        put("hc", 500),  # she leaves her stall after twenty-five seconds
        *title(playing, "Hanako", "trouvez les talismans, sortez ensemble", RED, 80),
        sound(playing, "ambient.cave", 1, 0.6),
        tell(
            playing,
            {"text": "Rapportez les talismans à l'autel du hall : ", "color": "white"},
            {"score": {"name": f"#{i}_but", "objective": "mj_n"}, "color": GOLD, "bold": True},
            {"text": " en tout.\n", "color": "white"},
            {
                "text": "   Clic droit : lampe. Elle entend courir, un peu marcher, jamais accroupi.\n"
                "   Clic droit sur un casier : s'y cacher. Accroupi : en sortir.",
                "color": GREY,
            },
        ),
    )
    F(
        "cache",  # one talisman in a room, drawn among the rooms
        *[
            line
            for name, spots in g["talismans"].items()
            for c in spots
            for line in marker(
                "mj_hn_lieu_aile" if name in WING else "mj_hn_lieu", middle(c), "mj_hn_piece", number[name]
            )
        ],
        f"scoreboard players operation #n mj_n = {n('but')}",
        f"scoreboard players operation #n mj_n -= {n('aile')}",
        f"execute if score #n mj_n matches 1.. as @e[type=marker,tag=mj_hn_lieu,sort=random,limit=1] at @s run {call('cache_un')}",
        f"scoreboard players operation #n mj_n = {n('aile')}",
        "execute if score #n mj_n matches 1.. as @e[type=marker,tag=mj_hn_lieu_aile,sort=random,limit=1] at @s"
        f" run {call('cache_aile')}",
        "kill @e[type=marker,tag=mj_hn_lieu]",
        "kill @e[type=marker,tag=mj_hn_lieu_aile]",
        *[line for c in g["batteries"] for line in marker("mj_hn_lieu", middle(c), "mj_hn_piece", 0)],
        f"scoreboard players operation #n mj_n = {n('joue')}",
        "scoreboard players add #n mj_n 4",
        "execute if score #n mj_n matches 13.. run scoreboard players set #n mj_n 12",
        f"execute as @e[type=marker,tag=mj_hn_lieu,sort=random,limit=1] at @s run {call('cache_pile')}",
        "kill @e[type=marker,tag=mj_hn_lieu]",
    )
    for name, tag, what in (
        ("cache_un", "mj_hn_lieu", "ofuda"),
        ("cache_aile", "mj_hn_lieu_aile", "ofuda"),
        ("cache_pile", "mj_hn_lieu", "pile"),
    ):
        F(
            name,
            "scoreboard players operation #piece mj_n = @s mj_hn_piece",
            call("pose_" + what),
            *(
                [f"execute as @e[type=marker,tag={tag}] if score @s mj_hn_piece = #piece mj_n run kill @s"]
                if what == "ofuda"
                else ["kill @s"]
            ),
            "scoreboard players remove #n mj_n 1",
            f"execute if score #n mj_n matches 1.. as @e[type=marker,tag={tag},sort=random,limit=1] at @s run {call(name)}",
        )
    thing = lambda what, size, bright: (
        f'summon item_display ~ ~.8 ~ {{Tags:["mj_hn_ent","mj_hn_{what}","mj_hn_neuf","mj_spin"],teleport_duration:2,'
        f"brightness:{{sky:0,block:{bright}}},"
        f'item:{{id:"minecraft:paper",count:1,components:{{"minecraft:item_model":"{NS}:npc/{what}"}}}},'
        "transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],"
        f"scale:[{size}f,{size}f,{size}f]}}}}"
    )
    F(
        "pose_ofuda",
        thing("ofuda", 0.7, 7),
        "scoreboard players operation @e[type=item_display,tag=mj_hn_neuf] mj_hn_piece = #piece mj_n",
        "tag @e[type=item_display,tag=mj_hn_neuf] remove mj_hn_neuf",
    )
    F("pose_pile", thing("pile", 0.5, 5), "tag @e[type=item_display,tag=mj_hn_neuf] remove mj_hn_neuf")

    # ------------------------------------------------------------------ the players
    lamp = lampe.item(NS, GOLD)
    F(
        "entre",
        f"scoreboard players add {n('id')} 1",
        call("vide"),
        f"scoreboard players operation @s mj_hn_id = {n('id')}",
        "tag @s add mj_hn_vivant",
        "scoreboard players add @s mj_hn_capture 0",  # 1 in the cell, 2 freed, 3 lost; kept by those who leave
        "team join mj_hanako @s",
        "effect give @s resistance infinite 4 true",
        f"scoreboard players set @s mj_hn_pile {BATTERY}",
        f"scoreboard players set @s mj_hn_souffle {BREATH}",
        f"scoreboard players set @s mj_hn_zone {number['hall']}",
        "scoreboard players set @s mj_hn_lampe 1",
        "scoreboard players set @s mj_hn_songe 40",
        f"item replace entity @s hotbar.0 with {lamp}",
        *lampe.give("hn"),
    )
    F(
        "arrive",
        f"execute if score {n('t')} matches ..4 run return run tag @s add mj_vivant_{i}",
        f"execute if score {n('t')} matches ..{20 * LATE} if score {n('e')} matches 1"
        f" unless score @s mj_hn_capture matches 3 run return run {call('rejoint')}",
        "tag @s add mj_hn_regarde",
        call("regarde"),
    )
    x, y, z = middle(g["starts"][0])
    F(
        "rejoint",
        f"tag @s add mj_vivant_{i}",
        f"tp @s {x} {y} {z} 180 0",
        f"execute unless score @s mj_hn_capture matches 0.. run scoreboard players add {n('joue')} 1",
        f"execute at @s run {call('entre')}",
        f"execute if score @s mj_hn_capture matches 1 run return run {call('cachot')}",
        "execute if score @s mj_hn_capture matches 2 run tag @s add mj_hn_deja",
        tell(here, who, {"text": " vous rejoint dans l'école.", "color": GREY}),
    )
    F(
        "regarde",  # the walls hide everything from the balcony
        "gamemode spectator @s",
        "scoreboard players set @s mj_tenu 0",
        *title("@s", "tu regardes", "vole où tu veux, et ne dis rien aux joueurs"),
        f"function {NS}:spectre/aide",
    )
    F(
        "zone",  # in a doorway, the last one stays
        *[
            f"execute if entity @s[x={a[0]},y={a[1]},z={a[2]},dx={b[0] - a[0]},dy={b[1] - a[1]},dz={b[2] - a[2]}]"
            f" run return run {call('zone_aile' if name in WING else 'zone_ici')} {{z:{number[name]}}}"
            for name, a, b, _ in g["zones"]
        ],
    )
    F("zone_ici", "$scoreboard players set @s mj_hn_zone $(z)", "tag @s remove mj_hn_aile")
    F("zone_aile", "$scoreboard players set @s mj_hn_zone $(z)", "tag @s add mj_hn_aile")

    # The lamp (lampe.py)
    lampe.rules(F, call, NS, "hn")
    F(
        "clic",
        "scoreboard players set @s mj_tir 0",
        "execute if score @s mj_hn_pile matches ..0 run return run playsound block.dispenser.fail master @s ~ ~ ~ 0.5 1.8",
        "scoreboard players add @s mj_hn_lampe 1",
        "execute if score @s mj_hn_lampe matches 2.. run scoreboard players set @s mj_hn_lampe 0",
        "playsound block.lever.click master @s ~ ~ ~ 0.4 1.8",
    )
    F(
        "lampe",
        "scoreboard players operation #id mj_n = @s mj_hn_id",
        lampe.mine("hn"),
        "scoreboard players operation #feu mj_n = @s mj_hn_lampe",
        "execute unless score @s mj_hn_choc matches 0 run scoreboard players set #feu mj_n 0",
        "execute if entity @s[tag=mj_hn_casier] run scoreboard players set #feu mj_n 0",
        f"execute if entity @s[tag=mj_hn_aile] if score {n('panne')} matches 1.. run scoreboard players set #feu mj_n 0",
        # it trembles when she is near, and when it is about to go out
        "execute store result score #alea mj_n run random value 1..7",
        f"execute if score #alea mj_n matches 1..2 if entity {she[:-1]},distance=..11] run scoreboard players set #feu mj_n 0",
        "execute if score #alea mj_n matches 1 if score @s mj_hn_pile matches ..400 run scoreboard players set #feu mj_n 0",
        "scoreboard players set #pas mj_n 0",
        f"execute if score #feu mj_n matches 0 run {call('eteint')}",
        f"execute if score #feu mj_n matches 1.. anchored eyes positioned ^ ^ ^ run {call('rayon')}",
        "tag @e[type=marker,tag=mj_hn_ici] remove mj_hn_ici",
        "execute if score @s mj_hn_lampe matches 1.. run scoreboard players remove @s mj_hn_pile 2",
        "execute if score @s mj_hn_lampe matches 1.. if score @s mj_hn_pile matches ..0 run " + call("morte"),
    )
    F(
        "morte",
        "scoreboard players set @s mj_hn_lampe 0",
        "scoreboard players set @s mj_hn_pile 0",
        "playsound block.fire.extinguish master @s ~ ~ ~ 0.4 1.6",
        *title("@s", "plus de lumière", "trouve une pile dans une salle", GOLD, 30),
    )
    wear = (
        '{function:"minecraft:set_damage",damage:{type:"minecraft:score",target:{type:"minecraft:context",target:"this"},'
        f'score:"mj_hn_pile",scale:{round(1 / BATTERY, 8)}}}}}'
    )
    F(
        "usure",  # the bar under the lamp
        *[
            f"execute if items entity @s {slot} {LAMP} run return run item modify entity @s {slot} {wear}"
            for slot in (*(f"hotbar.{k}" for k in range(9)), "weapon.offhand")
        ],
        f"execute unless items entity @s container.* {LAMP} run item replace entity @s hotbar.0 with {lamp}",
    )

    # Breath, and what she hears
    F(
        "souffle",
        f"execute {test('court')} {test('bouge')} run return run {call('court')}",
        "execute if score @s mj_hn_souffle matches ..-1 run scoreboard players set @s mj_hn_souffle 0",
        f"execute if score @s mj_hn_souffle matches ..{BREATH - 1} run scoreboard players add @s mj_hn_souffle 2",
        f"execute if score @s mj_hn_souffle matches 40.. run attribute @s movement_speed modifier remove {NS}:hn_souffle",
    )
    F(
        "court",  # called every four ticks
        "scoreboard players remove @s mj_hn_souffle 4",
        "execute if score @s mj_hn_souffle matches 1.. run return 0",
        # out of breath: slowed down, one pants at once, then every two seconds (below zero, the score counts them)
        f"execute store success score #neuf mj_n run attribute @s movement_speed modifier add {NS}:hn_souffle -0.3 add_multiplied_total",
        "execute if score #neuf mj_n matches 0 if score @s mj_hn_souffle matches -39.. run return 0",
        "scoreboard players set @s mj_hn_souffle 0",
        "playsound entity.player.breath player @a ~ ~ ~ 0.7 0.8",
    )
    F(
        "bruit",  # four times a second, unless one is hidden
        f"execute unless score {n('h')} matches 1..2 run return 0",
        "execute if entity @s[tag=mj_hn_aile] run return 0",
        f"execute {test('accroupi')} run return 0",
        f"execute unless {test('bouge')[3:]} run return 0",
        f"execute {test('court')} if entity {she[:-1]},distance=..{HEAR_RUN}] run return run {call('entend')}",
        f"execute if entity {she[:-1]},distance=..{HEAR_WALK}] run {call('entend')}",
    )
    F(
        "entend",  # as who made the noise, where it was made
        f"execute unless score {n('h')} matches 1..2 run return 0",
        f"execute if score {n('h')} matches 1 at {she} run " + near("entity.vex.ambient", 1.2, 0.5),
        put("h", 2),
        put("repos", 0),
        f"tp {goal} ~ ~ ~",
        f"scoreboard players operation {goal} mj_hn_zone = @s mj_hn_zone",
    )
    F(
        "joueur",  # every four ticks, as each player still in
        call("zone"),
        f"execute if entity @s[tag=mj_hn_casier] run return run {call('abri')}",
        call("souffle"),
        "execute store result score #n mj_n run scoreboard players get @s mj_hn_souffle",
        "scoreboard players operation #n mj_n /= #20 mj_n",
        *[f"execute if score #n mj_n matches {k} run xp set @s {k} points" for k in range(7)],
        "execute if entity @s[tag=mj_hn_prise] run return 0",
        call("bruit"),
        f"execute if score @s mj_hn_ofuda matches ..{CARRY - 1} as"
        f" @e[type=item_display,tag=mj_hn_ofuda,distance=..1.7,limit=1] run {call('ofuda')}",
        "execute as @e[type=item_display,tag=mj_hn_pile,distance=..1.6,limit=1] run " + call("pile"),
        "execute if score @s mj_hn_ofuda matches 1.. positioned {} {} {} if entity @s[distance=..2.4] run {}".format(
            g["altar"][0] + 0.5, g["altar"][1], g["altar"][2] - 0.5, call("depose")
        ),
    )

    # ------------------------------------------------------------------ talismans and batteries
    F(
        "ofuda",  # as the talisman, at its player
        f"execute as @p[tag=mj_hn_vivant,tag=!mj_hn_prise] at @s run {call('ramasse')}",
        "kill @s",
    )
    F(
        "ramasse",
        "scoreboard players add @s mj_hn_ofuda 1",
        put("aide", 0),
        f"playsound block.amethyst_block.chime master {here} ~ ~ ~ 1 0.7",
        "playsound item.book.page_turn master @s ~ ~ ~ 1 0.8",
        *title("@s", "talisman", f"rapporte-le à l'autel du hall ({CARRY} au plus)", GOLD, 30),
        tell(here, who, {"text": " a trouvé un talisman.", "color": GREY}),
    )
    F("pile", f"execute as @p[tag=mj_hn_vivant] at @s run {call('recharge')}", "kill @s")
    F(
        "recharge",
        f"scoreboard players add @s mj_hn_pile {SPARE}",
        f"execute if score @s mj_hn_pile matches {BATTERY}.. run scoreboard players set @s mj_hn_pile {BATTERY}",
        "playsound block.copper_bulb.turn_on master @s ~ ~ ~ 1 1.4",
        call("usure"),
        *title("@s", "", "une pile : ta lampe tient plus longtemps", GOLD, 20),
    )
    ax, ay, az = g["altar"]
    F(
        "depose",
        "execute if score @s mj_hn_ofuda matches ..0 run return 0",
        f"execute unless score {n('e')} matches 1 run return 0",
        "scoreboard players remove @s mj_hn_ofuda 1",
        f"scoreboard players add {n('pose')} 1",
        put("aide", 0),
        *[
            f"execute if score {n('pose')} matches {k} run summon item_display {ax + 0.5 + (k - 4.5) * 0.36:.2f} {ay + 2.15} "
            f'{az + 0.5} {{Tags:["mj_hn_ent"],brightness:{{sky:0,block:12}},item:{{id:"minecraft:paper",count:1,'
            f'components:{{"minecraft:item_model":"{NS}:npc/ofuda"}}}},transformation:{{left_rotation:[0f,0f,0f,1f],'
            "right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],scale:[.6f,.6f,.6f]}}"
            for k in range(1, SHARE[-1][1] + 1)
        ],
        tell(
            here,
            who,
            {"text": " pose un talisman : ", "color": GREY},
            {"score": {"name": f"#{i}_pose", "objective": "mj_n"}, "color": GOLD, "bold": True},
            {"text": "/", "color": GREY},
            {"score": {"name": f"#{i}_but", "objective": "mj_n"}, "color": GREY},
            {"text": ". Des lumières s'éteignent.", "color": GREY},
        ),
        *[  # the bell of the school, slow and low
            f"schedule function {NS}:{i}/cloche_{k} {1 + 12 * k}t append"
            for k, tone in enumerate(BELL)
            if tone is not None
        ],
        call("ampoules"),
        f"scoreboard players operation #n mj_n = {n('but')}",
        f"scoreboard players operation #n mj_n -= {n('aile')}",
        f"execute if score {n('pose')} = #n mj_n run {call('ouvre_aile')}",
        f"execute if score {n('pose')} >= {n('but')} run {call('traque')}",
        f"execute if score @s mj_hn_ofuda matches 1.. if score {n('e')} matches 1 run {call('depose')}",
    )
    for k, tone in enumerate(BELL):
        if tone is not None:
            F(f"cloche_{k}", sound(here, "block.note_block.bell", 0.7, pitch(tone)))
    F(
        "ampoules",  # those whose turn has come die for good; the others tremble around her
        f"scoreboard players operation #n mj_n = {n('pose')}",
        "scoreboard players operation #n mj_n *= #8 mj_n",
        f"scoreboard players operation #n mj_n /= {n('but')}",
        f"execute as @e[type=marker,tag=mj_hn_ampoule] if score @s mj_hn_piece <= #n mj_n at @s run {call('grille')}",
    )
    bulb = g["bulb"]
    F("grille", f"setblock ~ ~ ~ {bulb}[lit=false]", near("block.glass.break", 0.5, 0.6), "kill @s")
    F(
        "tremble",
        f"execute unless score {n('h')} matches 1.. run return run setblock ~ ~ ~ {bulb}[lit=true]",
        f"execute unless entity {she[:-1]},distance=..9] run return run setblock ~ ~ ~ {bulb}[lit=true]",
        "execute store result score #alea mj_n run random value 1..3",
        f"execute if score #alea mj_n matches 1 run return run setblock ~ ~ ~ {bulb}[lit=true]",
        f"setblock ~ ~ ~ {bulb}[lit=false]",
    )

    # ------------------------------------------------------------------ lockers
    F(
        "porte",  # as a locker that somebody clicked, turned like it
        "execute on target if entity @s[tag=mj_hn_vivant,tag=!mj_hn_prise,tag=!mj_hn_casier,scores={mj_hn_choc=0}]"
        " run tag @s add mj_hn_moi",
        "data remove entity @s interaction",
        "execute if entity @s[tag=mj_hn_plein] run tag @a remove mj_hn_moi",
        "execute unless entity @a[tag=mj_hn_moi] run return 0",
        "tag @s add mj_hn_plein",
        "scoreboard players operation @s mj_hn_id = @a[tag=mj_hn_moi,limit=1] mj_hn_id",
        f"execute as @a[tag=mj_hn_moi,limit=1] run {call('se_cache')}",
        "tag @a remove mj_hn_moi",
    )
    F(
        "se_cache",
        "tag @s add mj_hn_casier",
        "scoreboard players set @s mj_hn_abri 0",
        "tp @s ^ ^ ^-1 ~ 0",
        near("block.iron_trapdoor.close", 0.8, 0.8),
        *title("@s", "", "caché : ne bouge plus. Accroupi, tu sors", PALE, 30),
        # she saw it: the locker will open
        f"execute if entity @s[tag=mj_hn_proie] if score {n('vu')} matches ..16 run return run tag @s add mj_hn_vu",
        f"execute if entity @s[tag=mj_hn_proie] if score {n('h')} matches 3 run {call('perd')}",
    )
    F(
        "abri",  # every four ticks, inside
        "scoreboard players add @s mj_hn_abri 1",
        f"execute if score @s mj_hn_abri matches 6.. {test('accroupi')} run return run {call('sort_casier')}",
        "execute if score @s mj_hn_abri matches 80.. run scoreboard players set @s mj_hn_abri 70",
        # after a quarter of a minute one can be heard breathing
        "execute unless score @s mj_hn_abri matches 75 run return 0",
        "playsound entity.player.breath player @a ~ ~ ~ 0.6 0.7",
        f"execute if entity {she[:-1]},distance=..5] run {call('entend')}",
    )
    F(
        "sort_casier",
        "scoreboard players operation #id mj_n = @s mj_hn_id",
        "tag @s add mj_hn_moi",
        "execute as @e[type=interaction,tag=mj_hn_plein] if score @s mj_hn_id = #id mj_n at @s run "
        + call("vide_casier"),
        "tag @s remove mj_hn_moi",
        "tag @s remove mj_hn_casier",
        "tag @s remove mj_hn_vu",
    )
    F(
        "vide_casier",
        "tag @s remove mj_hn_plein",
        near("block.iron_trapdoor.open", 0.8, 0.8),
        "execute as @a[tag=mj_hn_moi] run tp @s ^ ^ ^.4 ~ 0",
    )

    # ------------------------------------------------------------------ walkers
    F(
        "marche",  # as a walker; « cible »: what it wants; storage v: its speed
        "scoreboard players operation #w mj_n = @s mj_hn_id",
        "execute as @e[type=marker,tag=mj_hn_pas] if score @s mj_hn_id = #w mj_n run tag @s add mj_hn_la",
        f"execute if score @s mj_hn_sens matches 1 if entity {step[:-1]},distance=..0.3] run {call('passe')}",
        "execute if score @s mj_hn_sens matches 0 if score @s mj_hn_zone = @s mj_hn_vers"
        " run scoreboard players set @s mj_hn_plan -1",
        "execute if score @s mj_hn_sens matches 0 if score @s mj_hn_zone = @s mj_hn_vers"
        f" run tp {step} @e[tag=mj_hn_cible,limit=1]",
        "execute if score @s mj_hn_sens matches 0 unless score @s mj_hn_zone = @s mj_hn_vers"
        f" unless score @s mj_hn_plan = @s mj_hn_vers run {call('cap')}",
        "execute if score @s mj_hn_sens matches 0 unless score @s mj_hn_zone = @s mj_hn_vers"
        f" if entity {step[:-1]},distance=..0.3] run {call('seuil')}",
        f"execute if score @s mj_hn_attend matches ..0 run {call('pas')} with storage {ST} v",
        "tag @e[type=marker,tag=mj_hn_la] remove mj_hn_la",
    )
    F("pas", f"$execute facing entity {step} feet run tp @s ^ ^ ^$(v) ~ 0")
    F(
        "passe",
        "scoreboard players operation @s mj_hn_zone = @s mj_hn_apres",
        "scoreboard players set @s mj_hn_sens 0",
        "scoreboard players set @s mj_hn_plan -1",
    )
    F(
        "seuil",  # before a way: straight through, unless its door is closed
        "scoreboard players set @s mj_hn_sens 1",
        "execute store result score #porte mj_n run data get entity " + step + " data.p",
        f"data modify entity {step} Pos set from entity {step} data.b",
        "execute if score #porte mj_n matches ..-1 run return 0",
        f"execute store result storage {ST} c.p int 1 run scoreboard players get #porte mj_n",
        f"{call('lit_porte')} with storage {ST} c",
        f"{call('fermee')} with storage {ST} d",
    )
    F("lit_porte", f"$data modify storage {ST} d set from storage {ST} portes[$(p)]")
    F(
        "fermee",
        "$execute unless block $(x) $(y) $(z) dark_oak_door[open=false] run return 0",
        "$scoreboard players set @s mj_hn_porte $(p)",
        "scoreboard players set @s mj_hn_attend 24",
        f"execute if score {n('e')} matches 2.. run scoreboard players set @s mj_hn_attend 8",
    )
    F(
        "frappe",  # she knocks, three times, then the door slams open
        "scoreboard players remove @s mj_hn_attend 1",
        *[
            f"execute if score @s mj_hn_attend matches {k} run "
            + near("entity.zombie.attack_wooden_door", 0.7, 0.6)
            for k in (22, 15, 7)
        ],
        "execute if score @s mj_hn_attend matches 1.. run return 0",
        f"execute store result storage {ST} c.p int 1 run scoreboard players get @s mj_hn_porte",
        f"{call('lit_porte')} with storage {ST} c",
        f"{call('ouvre')} with storage {ST} d",
    )
    F(
        "ouvre",
        "$setblock $(x) $(y) $(z) dark_oak_door[$(k),half=lower,open=true]",
        "$setblock $(x) $(h) $(z) dark_oak_door[$(k),half=upper,open=true]",
        near("entity.zombie.break_wooden_door", 0.6, 0.8),
        near("block.wooden_door.open", 1.5, 0.6),
    )
    F(
        "cap",  # the way out that leaves the least to walk
        f"execute store result storage {ST} c.a int 1 run scoreboard players get @s mj_hn_zone",
        f"execute store result storage {ST} c.b int 1 run scoreboard players get @s mj_hn_vers",
        f"data remove storage {ST} l",
        f"{call('lit_suite')} with storage {ST} c",
        f"execute unless data storage {ST} l[0] run return 0",
        *[
            f"execute store result score #{k} mj_n run data get entity @s Pos[{j}]"
            for j, k in enumerate("xyz")
        ],
        "scoreboard players set #mieux mj_n 1000000",
        call("compare"),
        f"data modify entity {step} Pos set from storage {ST} o.a",
        f"data modify entity {step} data set from storage {ST} o",
        f"execute store result score @s mj_hn_apres run data get storage {ST} o.n",
        "scoreboard players operation @s mj_hn_plan = @s mj_hn_vers",
    )
    F("lit_suite", f"$data modify storage {ST} l set from storage {ST} suite.z$(a)_$(b)")
    F(
        "compare",
        f"execute store result score #d mj_n run data get storage {ST} l[0].r",
        *[
            line
            for j, k in enumerate("xyz")
            for line in (
                f"execute store result score #q mj_n run data get storage {ST} l[0].a[{j}]",
                f"scoreboard players operation #q mj_n -= #{k} mj_n",
                "execute if score #q mj_n matches ..-1 run scoreboard players operation #q mj_n *= #-1 mj_n",
                "scoreboard players operation #d mj_n += #q mj_n",
            )
        ],
        f"execute if score #d mj_n < #mieux mj_n run data modify storage {ST} o set from storage {ST} l[0]",
        "scoreboard players operation #mieux mj_n < #d mj_n",
        f"data remove storage {ST} l[0]",
        f"execute if data storage {ST} l[0] run {call('compare')}",
    )
    F(
        "ligne",  # from the eyes of somebody towards « vise »: 1 when nothing hides it
        f"execute if block ~ ~ ~ #{NS}:hn_opaque run return 0",
        "execute if block ~ ~ ~ dark_oak_door[open=false] run return 0",
        "execute if entity @e[tag=mj_hn_vise,distance=..1.9] run return 1",
        "scoreboard players add #pas mj_n 1",
        f"execute if score #pas mj_n matches ..44 positioned ^ ^ ^.5 run return run {call('ligne')}",
        "return 0",
    )
    walker = lambda tag, body, k: [
        "summon item_display ~ ~ ~ " + body(["mj_hn_ent", tag, "mj_hn_marcheur", "mj_hn_neuf"]),
        'summon marker ~ ~ ~ {Tags:["mj_hn_ent","mj_hn_pas","mj_hn_neuf"],data:{p:-1}}',
        f"scoreboard players set @e[tag=mj_hn_neuf] mj_hn_id {k}",
        "scoreboard players set @e[tag=mj_hn_neuf] mj_hn_sens 0",
        "scoreboard players set @e[tag=mj_hn_neuf] mj_hn_attend 0",
        "scoreboard players set @e[tag=mj_hn_neuf] mj_hn_plan -1",
        "scoreboard players operation @e[tag=mj_hn_neuf] mj_hn_zone = #piece mj_n",
        "scoreboard players operation @e[tag=mj_hn_neuf] mj_hn_vers = #piece mj_n",
        "tag @e[tag=mj_hn_neuf] remove mj_hn_neuf",
    ]

    # ------------------------------------------------------------------ Hanako
    haunted = [name for name in zones if name not in WING and name != "cour"]
    F(
        "revient",  # far from everybody
        *[
            line
            for name in haunted
            if name.startswith("couloir") or name in g["talismans"]
            for line in marker("mj_hn_lieu", g["middles"][name], "mj_hn_piece", number[name])
        ],
        f"execute at {free} run tag @e[type=marker,tag=mj_hn_lieu,distance=..20] add mj_hn_pres",
        "execute if entity @e[type=marker,tag=mj_hn_lieu,tag=!mj_hn_pres] run kill @e[type=marker,tag=mj_hn_pres]",
        # the first time, her own stall
        f"execute if score {n('t')} matches ..700 run kill @e[type=marker,tag=mj_hn_lieu]",
        *[
            f"execute if score {n('t')} matches ..700 run {line}"
            for line in marker("mj_hn_lieu", middle_home(g), "mj_hn_piece", number["wc_haut"])
        ],
        f"execute as @e[type=marker,tag=mj_hn_lieu,sort=random,limit=1] at @s run {call('apparait')}",
        "kill @e[type=marker,tag=mj_hn_lieu]",
    )
    F(
        "apparait",
        gone("@e[type=item_display,tag=mj_hn_elle]"),
        "kill @e[type=marker,tag=mj_hn_pas,scores={mj_hn_id=0}]",
        "scoreboard players operation #piece mj_n = @s mj_hn_piece",
        *walker("mj_hn_elle", lambda tags: monstres.creature("hanako", 1, tags), 0),
        put("h", 1),
        put("vu", 0),
        put("repos", 200),
        f"execute if score {n('e')} matches 2.. run {put('h', 4)}",
        near("block.wooden_door.open", 1.5, 0.5),
    )
    F(
        "disparait",
        f"execute at {she} run particle smoke ~ ~1 ~ 0.3 0.7 0.3 0.01 30",
        gone("@e[type=item_display,tag=mj_hn_elle]"),
        "kill @e[type=marker,tag=mj_hn_pas,scores={mj_hn_id=0}]",
        "tag @a remove mj_hn_proie",
        put("h", 0),
        put("hc", 240),
        f"execute if score {n('e')} matches 2.. run {put('hc', 60)}",
    )
    F(
        "elle",  # every tick, as her
        monstres.asks("hanako", None),
        "execute if score @s mj_hn_attend matches 1.. run " + monstres.asks("hanako", "frappe"),
        f"execute if score @s mj_hn_attend matches 1.. run return run {call('frappe')}",
        f"execute if score {n('h')} matches 1..2 run {call('rode')}",
        f"execute if score {n('h')} matches 3..4 run {call('chasse')}",
        "tag @e[tag=mj_hn_cible] remove mj_hn_cible",
        f"execute if score {n('h')} matches 1.. at @s as @a[tag=mj_hn_vivant,tag=!mj_hn_prise,tag=!mj_hn_casier,"
        f"scores={{mj_hn_choc=0}},distance=..1.3,limit=1,sort=nearest] at @s run {call('par_elle')}",
        f"execute if score {n('h')} matches 1.. at @s as @a[tag=mj_hn_vivant,tag=mj_hn_vu,distance=..1.9,limit=1]"
        f" at @s run {call('par_elle')}",
    )
    F(
        "rode",
        f"scoreboard players operation @s mj_hn_vers = {goal} mj_hn_zone",
        f"execute if score @s mj_hn_zone = @s mj_hn_vers if score @s mj_hn_sens matches 0 if entity {goal[:-1]},distance=..0.6]"
        f" run return run {call('ecoute')}",
        f"tag {goal} add mj_hn_cible",
        f'data modify storage {ST} v.v set value "{CALM}"',
        f'execute if score {n("h")} matches 2 run data modify storage {ST} v.v set value "{HEARD}"',
        call("marche"),
        f"scoreboard players add {n('air')} 1",
        f"execute if score {n('air')} matches {16 * len(TUNE) + 160}.. run {put('air', 0)}",
        *[
            f"execute if score {n('air')} matches {1 + 16 * k} run "
            + near("block.note_block.chime", 0.9, pitch(tone))
            for k, tone in enumerate(TUNE)
            if tone is not None
        ],
        "scoreboard players operation #q mj_n = " + n("t"),
        "scoreboard players operation #q mj_n %= #20 mj_n",
        "execute if score #q mj_n matches 0 run " + near("block.wood.step", 0.8, 0.6),
    )
    F(
        "ecoute",  # she stands still and looks around
        f"scoreboard players add {n('repos')} 1",
        "execute store result score #alea mj_n run random value 1..24",
        "execute if score #alea mj_n matches 1 run tp @s ~ ~ ~ ~70 0",
        "execute if score #alea mj_n matches 2 run tp @s ~ ~ ~ ~-110 0",
        f"execute if score {n('repos')} matches 70.. run {call('ailleurs')}",
    )
    F(
        "ailleurs",  # half of the time, where somebody is
        put("repos", 0),
        put("h", 1),
        f"scoreboard players set #piece mj_n {number['hall']}",
        "execute store result score #alea mj_n run random value 1..2",
        "execute if score #alea mj_n matches 1 as @a[tag=mj_hn_vivant,tag=!mj_hn_prise,tag=!mj_hn_aile,sort=random,limit=1]"
        " run scoreboard players operation #piece mj_n = @s mj_hn_zone",
        f"execute unless entity {free} run scoreboard players set #alea mj_n 2",
        f"execute if score #alea mj_n matches 2 store result score #tire mj_n run random value 0..{len(haunted) - 1}",
        *[
            f"execute if score #alea mj_n matches 2 if score #tire mj_n matches {k} run scoreboard players set #piece mj_n {number[name]}"
            for k, name in enumerate(haunted)
        ],
        f"scoreboard players operation {goal} mj_hn_zone = #piece mj_n",
        *[
            "execute if score #piece mj_n matches {} run tp {} {} {} {}".format(
                number[name], goal, *g["middles"][name]
            )
            for name in zones
        ],
    )
    F(
        "chasse",
        f"scoreboard players add {n('vu')} 1",
        f"execute if score {n('h')} matches 4 run {call('plus_proche')}",
        f"execute unless entity {alive[:-1]},tag=mj_hn_proie,tag=!mj_hn_prise] run return run {call('perd')}",
        f"execute if score {n('h')} matches 3 if score {n('vu')} matches 70.. run return run {call('perd')}",
        f"execute if score {n('h')} matches 3 if entity @a[tag=mj_hn_proie,tag=mj_hn_aile] run return run {call('perd')}",
        "scoreboard players operation @s mj_hn_vers = @a[tag=mj_hn_proie,limit=1] mj_hn_zone",
        "tag @a[tag=mj_hn_proie,tag=!mj_hn_casier] add mj_hn_cible",
        "scoreboard players operation #id mj_n = @a[tag=mj_hn_proie,limit=1] mj_hn_id",
        "execute if entity @a[tag=mj_hn_proie,tag=mj_hn_casier] as @e[type=interaction,tag=mj_hn_plein]"
        " if score @s mj_hn_id = #id mj_n run tag @s add mj_hn_cible",
        call("allure"),
        call("marche"),
        "scoreboard players operation #q mj_n = " + n("t"),
        "scoreboard players operation #q mj_n %= #5 mj_n",
        "execute if score #q mj_n matches 0 run " + near("block.wood.step", 1.6, 0.8),
        "execute store result score #alea mj_n run random value 1..50",
        "execute if score #alea mj_n matches 1 run " + near("entity.vex.charge", 1.6, 0.5),
    )
    F(
        "allure",  # thousandths of a block, written as a decimal number
        f"scoreboard players operation #q mj_n = {n('pose')}",
        f"scoreboard players set #r mj_n {MORE}",
        "scoreboard players operation #q mj_n *= #r mj_n",
        f"scoreboard players add #q mj_n {CHASE}",
        f"execute if score #q mj_n matches {TOP}.. run scoreboard players set #q mj_n {TOP}",
        f"execute if score {n('e')} matches 2 run scoreboard players set #q mj_n {HUNT}",
        f"execute if score {n('e')} matches 3 run scoreboard players set #q mj_n {LAST}",
        f"execute store result storage {ST} v.v double 0.001 run scoreboard players get #q mj_n",
    )
    F(
        "plus_proche",  # the hunt of the end: always after the nearest
        f"scoreboard players operation #q mj_n = {n('t')}",
        "scoreboard players operation #q mj_n %= #20 mj_n",
        "execute unless score #q mj_n matches 0 if entity @a[tag=mj_hn_proie,tag=!mj_hn_prise] run return 0",
        "tag @a remove mj_hn_proie",
        f"execute as {free[:-1]},distance=0..,sort=nearest,limit=1] run tag @s add mj_hn_proie",
        "tag @a[tag=mj_hn_proie,tag=mj_hn_casier] add mj_hn_vu",
    )
    F(
        "perd",  # she goes where she saw them last, then wanders again
        f"execute if score {n('h')} matches 4 run return 0",
        f"execute as @a[tag=mj_hn_proie,tag=!mj_hn_aile,limit=1] at @s run tp {goal} ~ ~ ~",
        f"execute if entity @a[tag=mj_hn_proie,tag=!mj_hn_aile] run scoreboard players operation {goal} mj_hn_zone ="
        " @a[tag=mj_hn_proie,limit=1] mj_hn_zone",
        "tag @a remove mj_hn_proie",
        "tag @a remove mj_hn_vu",
        put("h", 2),
        put("repos", 0),
    )
    ahead = lambda d, r: f"at {she} positioned ^ ^ ^{d} if entity @s[distance=..{r}] run {call('regard')}"
    F(
        "guette",  # as each player in reach: does she see them?
        "tag @s add mj_hn_vise",
        "scoreboard players set #vue mj_n 0",
        f"execute if score @s mj_hn_lampe matches 1 {ahead(8, 9.2)}",
        f"execute if score @s mj_hn_lampe matches 0 unless {test('accroupi')[3:]} {ahead(4, 5)}",
        f"execute if score @s mj_hn_lampe matches 0 {test('accroupi')} {ahead(2, 2.6)}",
        f"execute if score #vue mj_n matches 0 unless {test('accroupi')[3:]} at {she} if entity @s[distance=..2.8] run {call('regard')}",
        "tag @s remove mj_hn_vise",
        "execute if score #vue mj_n matches 0 run return 0",
        f"execute if entity @s[tag=mj_hn_proie] run return run {put('vu', 0)}",
        f"execute if score {n('h')} matches 3 if score {n('vu')} matches ..20 run return 0",
        call("vu"),
    )
    F(
        "regard",
        "scoreboard players set #pas mj_n 0",
        f"execute at {she} positioned ~ ~1.6 ~ facing entity @s eyes store result score #vue mj_n run {call('ligne')}",
    )
    F(
        "vu",  # as the player she has just seen
        "tag @a remove mj_hn_proie",
        "tag @s add mj_hn_proie",
        f"execute if score {n('h')} matches 1..2 run {call('cri')}",
        put("h", 3),
        put("vu", 0),
    )
    F(
        "cri",
        "playsound entity.elder_guardian.curse master @s ~ ~ ~ 0.8 0.7",
        f"execute at {she} run " + near("entity.enderman.scream", 2, 0.6),
        *title("@s", "cours !", "sors de sa vue, ou trouve un casier", RED, 20),
    )

    # ------------------------------------------------------------------ caught
    mask = lambda k: (
        f'item replace entity @s armor.head with paper[item_model="{NS}:nuit",custom_name={{text:"...",italic:false}},'
        f'equippable={{slot:"head",camera_overlay:"{NS}:misc/hanako_{k}",equip_sound:"minecraft:intentionally_empty"}},'
        'enchantments={"minecraft:binding_curse":1},enchantment_glint_override=false,custom_data={mj:"visage"}]'
    )
    F(
        "attrape",  # as the player, by her or by a doll
        "execute unless entity @s[tag=mj_hn_vivant,tag=!mj_hn_prise,scores={mj_hn_choc=0}] run return 0",
        f"execute if entity @s[tag=mj_hn_casier] run {call('sort_casier')}",
        f"scoreboard players set @s mj_hn_choc {SHOCK}",
        "scoreboard players add @s mj_pr_faute 1",  # for the achievements (profil.py)
        "scoreboard players set @s mj_hn_capture 1",
        "execute if entity @s[tag=mj_hn_deja] run scoreboard players set @s mj_hn_capture 3",
        call("lache"),
        f"attribute @s movement_speed modifier add {NS}:hn_choc -1 add_multiplied_total",
        f"attribute @s jump_strength modifier add {NS}:hn_choc -1 add_multiplied_total",
        mask(1),
        "playsound entity.ghast.scream master @s ~ ~ ~ 1 0.6",
        "playsound entity.enderman.scream master @s ~ ~ ~ 1 0.5",
        "playsound entity.elder_guardian.curse master @s ~ ~ ~ 1 1",
        near("entity.ghast.scream", 2, 0.5),
        tell(here, who, {"text": " a été attrapé.", "color": RED}),
    )
    F("par_elle", call("attrape"), call("disparait"))
    F(
        "lache",  # the talismans stay where one is caught
        "execute if score @s mj_hn_ofuda matches ..0 run return 0",
        "scoreboard players remove @s mj_hn_ofuda 1",
        "scoreboard players operation #piece mj_n = @s mj_hn_zone",
        call("pose_ofuda"),
        call("lache"),
    )
    F(
        "choc",
        "scoreboard players remove @s mj_hn_choc 1",
        f"execute if score @s mj_hn_choc matches {SHOCK - 5} run {mask(2)}",
        f"execute if score @s mj_hn_choc matches {SHOCK - 9} run {mask(3)}",
        "execute if score @s mj_hn_choc matches 1.. run return 0",
        f"clear @s {MASK}",
        f"attribute @s movement_speed modifier remove {NS}:hn_choc",
        f"attribute @s jump_strength modifier remove {NS}:hn_choc",
        f"execute if entity @s[tag=mj_hn_deja] run return run {call('perdu')}",
        call("cachot"),
    )
    cell, lock, out = middle(g["cell"]), middle(g["lock"]), middle(g["freed"])
    F(
        "cachot",
        "tag @s add mj_hn_prise",
        "tag @s add mj_hn_deja",
        "tp @s {} {} {} 180 0".format(*cell),
        f"scoreboard players set @s mj_hn_zone {number['cachot']}",
        "tag @s remove mj_hn_aile",
        "effect give @s blindness 3 0 true",
        "playsound block.iron_door.close master @s ~ ~ ~ 1 0.6",
        *title(
            "@s",
            "enfermé au sous-sol",
            "un ami peut forcer la serrure. La prochaine fois, c'est fini",
            RED,
            60,
        ),
        f"execute if score {n('joue')} matches 2.. run "
        + tell(
            here,
            who,
            {"text": " est au cachot, au sous-sol. ", "color": "white"},
            {"text": "Restez devant la grille pour ouvrir.", "color": GREY},
        ),
    )
    F(
        "serrure",  # every tick, while somebody is in the cell
        f"execute positioned {lock[0]} {lock[1]} {lock[2]} as {free[:-1]},distance=..2,limit=1] at @s run return run {call('force')}",
        f"execute if score {n('verrou')} matches 1.. run scoreboard players remove {n('verrou')} 1",
        f"execute if score {n('joue')} matches 2.. if score {n('e')} matches 1 run return 0",
        f"scoreboard players add {n('seule')} 1",
        f"execute if score {n('seule')} matches {ALONE}.. run {call('libere')}",
    )
    F(
        "force",
        f"scoreboard players add {n('verrou')} 1",
        f"scoreboard players operation #q mj_n = {n('verrou')}",
        "scoreboard players operation #q mj_n %= #20 mj_n",
        "execute if score #q mj_n matches 1 run " + near("block.iron_trapdoor.open", 1, 0.5),
        f"execute if score #q mj_n matches 1 if entity {she[:-1]},distance=..14] run {call('entend')}",
        bar({"text": "Tu forces la serrure...", "color": GOLD}),
        f"execute if score {n('verrou')} matches {FREE}.. run {call('libere')}",
    )
    F(
        "libere",
        put("verrou", 0),
        put("seule", 0),
        "scoreboard players set @a[tag=mj_hn_vivant,tag=mj_hn_prise] mj_hn_capture 2",
        "tp @a[tag=mj_hn_vivant,tag=mj_hn_prise] {} {} {} 180 0".format(*out),
        f"execute positioned {lock[0]} {lock[1]} {lock[2]} run " + near("block.iron_door.open", 1.5, 0.6),
        *title(
            "@a[tag=mj_hn_vivant,tag=mj_hn_prise]",
            "libre",
            "elle ne te laissera pas une autre chance",
            GREEN,
            40,
        ),
        "tag @a remove mj_hn_prise",
    )
    F(
        "sorti",  # out of the game, saved or lost: they watch
        "tag @s remove mj_hn_vivant",
        "tag @s remove mj_hn_prise",
        "tag @s remove mj_hn_proie",
        f"execute if entity @s[tag=mj_hn_casier] run {call('sort_casier')}",
        call("sans_lampe"),
        call("vide"),
        "gamemode spectator @s",
        "scoreboard players set @s mj_tenu 0",
        f"function {NS}:spectre/aide",
    )
    F(
        "perdu",
        call("sorti"),
        *title("@s", "elle t'a gardé", "ta partie est finie, regarde les autres", RED),
        tell(here, who, {"text": " ne reviendra pas.", "color": RED}),
    )
    F(
        "sauve",
        "tag @s add mj_hn_sorti",
        "tag @s add mj_hn_classe",
        "scoreboard players set @s mj_place 1",
        f"scoreboard players add {n('sauves')} 1",
        call("sorti"),
        *title("@s", "tu es dehors !", "tu as échappé à Hanako", GREEN),
        sound("@s", "ui.toast.challenge_complete", 0.8, 1),
        tell(here, who, {"text": " est sorti de l'école !", "color": GREEN}),
    )

    # ------------------------------------------------------------------ the old wing and its dolls
    homes = [middle(c) for name in ("poupees", "dortoir", "atelier") for c in g["talismans"][name][1:3]]
    rooms = [number[name] for name in ("poupees", "dortoir", "atelier") for _ in range(2)]
    F(
        "ouvre_aile",
        *[fill(c, "air") for c in g["seals"]],
        *[
            f"execute if score {n('joue')} matches {least}.. run scoreboard players set #n mj_n {k}"
            for least, k in DOLLS
        ],
        *[
            line
            for k, (c, room) in enumerate(zip(homes, rooms), 1)
            for line in (
                f"scoreboard players set #piece mj_n {room}",
                f"execute if score #n mj_n matches {k}.. positioned {c[0]} {c[1]} {c[2]} run {call(f'poupee_{k}')}",
            )
        ],
        *title(here, "la vieille aile", "deux passages se sont ouverts au rez-de-chaussée", RED, 60),
        tell(
            here,
            {"text": "Les derniers talismans sont dans la vieille aile. ", "color": "white"},
            {"text": "Ne quittez jamais les poupées des yeux.", "color": RED, "bold": True},
        ),
        sound(here, "entity.warden.emerge", 0.6, 0.6),
    )
    for k in range(1, len(homes) + 1):
        F(f"poupee_{k}", *walker("mj_hn_poupee", lambda tags: monstres.figure("poupee_0", 1, tags), k))
    F(
        "poupee",  # every tick, as each doll
        "execute unless entity @a[tag=mj_hn_vivant,tag=mj_hn_aile,tag=!mj_hn_prise,distance=..34] run return 0",
        "tag @s add mj_hn_guettee",
        "scoreboard players set #vue mj_n 0",
        f"execute as @a[tag=mj_hn_vivant,tag=mj_hn_aile,scores={{mj_hn_choc=0}},distance=..22] at @s run {call('fixe')}",
        "tag @s remove mj_hn_guettee",
        "execute if score #vue mj_n matches 1.. run return 0",
        "tag @a[tag=mj_hn_vivant,tag=mj_hn_aile,tag=!mj_hn_prise,scores={mj_hn_choc=0},sort=nearest,limit=1] add mj_hn_cible",
        "execute unless entity @a[tag=mj_hn_cible] run return 0",
        "scoreboard players operation @s mj_hn_vers = @a[tag=mj_hn_cible,limit=1] mj_hn_zone",
        f'data modify storage {ST} v.v set value "{DOLL}"',
        call("marche"),
        "tag @a remove mj_hn_cible",
        "execute store result score #alea mj_n run random value 1..9",
        "execute if score #alea mj_n matches 1 run " + near("block.bamboo_wood.step", 0.5, 1.8),
        # it never stands twice in the same way
        *[
            f"execute if score #alea mj_n matches {k + 2} run data modify entity @s"
            f' item.components."minecraft:item_model" set value "{NS}:monstre/poupee_{k}_tout"'
            for k in range(3)
        ],
        "execute at @s as @a[tag=mj_hn_vivant,tag=!mj_hn_prise,tag=!mj_hn_casier,scores={mj_hn_choc=0},distance=..1,limit=1]"
        f" at @s run {call('poupee_attrape')}",
    )
    F(
        "fixe",  # as a player: is the doll in sight?
        "execute if score #vue mj_n matches 1.. run return 0",
        "scoreboard players set #pas mj_n 0",
        "execute facing entity @e[type=item_display,tag=mj_hn_guettee,limit=1] feet positioned ^ ^ ^1 rotated as @s positioned ^ ^ ^-1"
        " unless entity @s[distance=..1.02] run return 0",
        # from the face of the doll to the eyes of the player
        "tag @s add mj_hn_vise",
        "execute at @e[type=item_display,tag=mj_hn_guettee,limit=1] positioned ~ ~.9 ~ facing entity @s eyes"
        f" store result score #vue mj_n run {call('ligne')}",
        "tag @s remove mj_hn_vise",
    )
    F(
        "poupee_attrape",
        near("entity.witch.celebrate", 1.5, 1.8),
        call("attrape"),
        # the others get a moment
        "scoreboard players set @e[type=item_display,tag=mj_hn_poupee] mj_hn_attend 100",
    )

    # ------------------------------------------------------------------ the end
    F(
        "traque",
        put("e", 2),
        put("fuite", 20 * EXIT_HOLD),
        put("seule", 0),
        gone("@e[type=item_display,tag=mj_hn_poupee]"),
        "kill @e[type=item_display,tag=mj_hn_pile]",
        call("disparait"),
        *title(
            here,
            "elle est furieuse",
            f"la porte du hall cède dans {EXIT_HOLD} secondes : tenez bon !",
            RED,
            60,
        ),
        sound(here, "entity.wither.spawn", 0.5, 0.6),
    )
    F(
        "porte_ouverte",
        put("e", 3),
        put("fuite", 20 * RUN),
        fill(g["gate"], "air"),
        *title(here, "fuyez !", "traversez la cour jusqu'au torii", GREEN, 60),
        sound(here, "block.bell.use", 1, 0.5),
        sound(here, "entity.zombie.break_wooden_door", 0.8, 0.5),
    )
    F(
        "fuite",  # every tick from then on
        f"scoreboard players remove {n('fuite')} 1",
        f"execute if score {n('e')} matches 2 if score {n('fuite')} matches ..0 run return run {call('porte_ouverte')}",
        f"execute as {alive[:-1]},x={g['x'] - 40},y=60,z={g['exit']},dx=80,dy=60,dz=20] at @s run {call('sauve')}",
        f"execute if score {n('e')} matches 3 if score {n('fuite')} matches ..0 as {alive} at @s run {call('perdu')}",
    )
    F(
        "juge",
        f"execute store result score #vifs mj_n if entity {alive}",
        f"execute store result score #libres mj_n if entity {alive[:-1]},tag=!mj_hn_prise]",
        f"execute if score #vifs mj_n matches 0 run return run {call('bilan')}",
        f"execute if score {n('e')} matches 1 if score {n('joue')} matches 2.. if score #libres mj_n matches 0"
        f" run return run {call('tous_pris')}",
        f"execute if score {n('t')} matches {20 * LONG}.. if score {n('e')} matches 1 run {call('trop_tard')}",
    )
    F(
        "tous_pris",
        *title(here, "tous enfermés", "personne ne viendra vous ouvrir", RED, 60),
        f"execute as {alive} at @s run {call('sorti')}",
        call("fin"),
    )
    F(
        "trop_tard",
        *title(here, "trop tard", "l'école vous a gardés pour toujours", RED, 60),
        f"execute as {alive} at @s run {call('sorti')}",
        call("fin"),
    )
    F(
        "bilan",
        f"execute if score {n('sauves')} matches 0 run return run {call('perdus')}",
        *title(here, "l'école est derrière vous", "bravo à ceux qui sont sortis", GREEN, 60),
        # the others come after those who got out
        f"scoreboard players operation @a[tag=mj_vivant_{i},tag=!mj_hn_sorti] mj_place = {n('sauves')}",
        f"scoreboard players add @a[tag=mj_vivant_{i},tag=!mj_hn_sorti] mj_place 1",
        f"tag {playing} add mj_hn_classe",
        call("fin"),
    )
    F("perdus", *title(here, "Hanako a gagné", "personne n'est sorti de l'école", RED, 60), call("fin"))
    F(
        "fin",
        f"function {NS}:phase/{i}_3",
        put("e", 4),
        put("h", 0),
        gone("@e[tag=mj_hn_ent]"),
        there("ferme"),
        sound(here, "ui.toast.challenge_complete", 0.5, 0.6),
        f"tellraw {here} " + SNBT({"text": "Partie finie, retour au hub dans 8 secondes.", "color": GREY}),
        f"schedule function {NS}:{i}/sortie 160t",
    )
    F("sortie", f"execute as {here} at @s run {leave}")  # those who watched too

    # ------------------------------------------------------------------ the game
    F(
        "partie",
        f"scoreboard players add {n('t')} 1",
        f"execute if score {n('t')} matches 2.. as @a[{inside},tag=!mj_vivant_{i},tag=!mj_hn_regarde] at @s run {call('arrive')}",
        f"execute if score {n('t')} matches 5 run {call('tirage')}",
        f"execute unless score {n('e')} matches 1..3 run return 0",
        at("@a[tag=mj_hn_vivant,scores={mj_tir=1..}]", "clic"),
        "execute as @e[type=interaction,tag=mj_hn_porte] if data entity @s interaction at @s run "
        + call("porte"),
        at("@a[tag=mj_hn_vivant,scores={mj_hn_choc=1..}]", "choc"),
        # a quarter of the work in each tick
        f"scoreboard players operation #phase mj_n = {n('t')}",
        "scoreboard players operation #phase mj_n %= #4 mj_n",
        f"execute if score #phase mj_n matches 0 as {alive} at @s run {call('joueur')}",
        f"execute if score #phase mj_n matches 1 if score {n('h')} matches 1..3 as {free[:-1]},tag=!mj_hn_casier,tag=!mj_hn_aile]"
        f" at @s if entity {she[:-1]},distance=..18] run {call('guette')}",
        f"execute if score #phase mj_n matches 1 as {alive} at @s run {call('lampe')}",
        f"execute if score #phase mj_n matches 3 as {alive} at @s run {call('lampe')}",
        f"execute if score #phase mj_n matches 2 as @e[type=marker,tag=mj_hn_ampoule] at @s run {call('tremble')}",
        f"execute if score {n('h')} matches 0 run scoreboard players remove {n('hc')} 1",
        f"execute if score {n('h')} matches 0 if score {n('hc')} matches ..0 run {call('revient')}",
        f"execute if score {n('h')} matches 1.. as {she} at @s run {call('elle')}",
        "scoreboard players remove @e[type=item_display,tag=mj_hn_poupee,scores={mj_hn_attend=1..}] mj_hn_attend 1",
        at("@e[type=item_display,tag=mj_hn_poupee,scores={mj_hn_attend=..0}]", "poupee"),
        f"execute if score {n('panne')} matches 1.. run scoreboard players remove {n('panne')} 1",
        f"execute if entity @a[tag=mj_hn_vivant,tag=mj_hn_prise] run {call('serrure')}",
        "execute as @e[tag=mj_hn_vision] run " + call("vision"),
        f"execute if score {n('e')} matches 2..3 run {call('fuite')}",
        f"execute if score {n('e')} matches 1..3 run {call('juge')}",
    )

    # ------------------------------------------------------------------ once a second
    beat = lambda r, vol, pitch, more="": (
        f"execute if entity {she[:-1]},distance=..{r}] run {more}"
        f"playsound entity.warden.heartbeat master @s ~ ~ ~ {vol} {pitch}"
    )
    F(
        "coeur",
        f"execute unless score {n('h')} matches 1.. run return 0",
        beat(9, 1, 1.3, "return run "),
        beat(15, 0.7, 1, "return run "),
        beat(21, 0.35, 0.8),
    )
    dreams = [  # only its player hears it
        ("block.wood.step", "^ ^ ^-3", 0.9, 0.8),
        ("block.wooden_door.close", "^4 ^ ^-6", 0.8, 0.6),
        ("entity.vex.ambient", "^-1 ^1 ^-1", 0.5, 0.5),
        ("entity.witch.celebrate", "^ ^ ^-8", 0.6, 1.9),
        ("block.chest.open", "^5 ^ ^2", 0.7, 0.5),
        ("entity.zombie.attack_wooden_door", "^-6 ^ ^", 0.5, 0.6),
        ("ambient.cave", "~ ~ ~", 0.9, 0.8),
        ("entity.player.breath", "^ ^1.5 ^-1", 0.9, 0.6),
    ]
    F(
        "songe",
        "execute store result score @s mj_hn_songe run random value 14..34",
        f"execute store result score #alea mj_n run random value 1..{len(dreams) + 3}",
        *[
            f"execute if score #alea mj_n matches {k} run playsound {what} master @s {where} {vol} {tone}"
            for k, (what, where, vol, tone) in enumerate(dreams, 1)
        ],
        "scoreboard players set #pas mj_n 0",
        f"execute if score #alea mj_n matches {len(dreams) + 1}.. rotated ~ 0 positioned ~ ~1 ~ run {call('ombre')}",
    )
    F(
        "ombre",  # for a blink, somebody stands there
        "scoreboard players add #pas mj_n 1",
        f"execute if score #pas mj_n matches ..11 positioned ^ ^ ^1 if block ~ ~ ~ #{NS}:hn_creux run return run {call('ombre')}",
        "execute if score #pas mj_n matches ..6 run return 0",
        f"execute if entity {she[:-1]},distance=..16] run return 0",
        f"execute if block ~ ~-1 ~ #{NS}:hn_creux unless block ~ ~-2 ~ #{NS}:hn_creux positioned ~ ~-1 ~ facing entity @s feet run {call('silhouette')}",
    )
    F(
        "silhouette",
        "summon item_display ~ ~ ~ "
        + monstres.creature("hanako", 1, ["mj_hn_ent", "mj_hn_vision", "mj_hn_neuf"]),
        "tp @e[type=item_display,tag=mj_hn_neuf] ~ ~ ~ ~ 0",
        "scoreboard players set @e[type=item_display,tag=mj_hn_neuf] mj_hn_attend 16",
        "tag @e[type=item_display,tag=mj_hn_neuf] remove mj_hn_neuf",
        "playsound block.note_block.basedrum master @s ~ ~ ~ 1 0.5",
        "playsound entity.enderman.stare master @s ~ ~ ~ 0.5 0.5",
    )
    F(
        "vision",
        "scoreboard players remove @s mj_hn_attend 1",
        "execute if score @s mj_hn_attend matches ..0 run function minijeux:efface",
    )
    piece = lambda k: g["zones"][k][3]
    F(
        "murmure",  # a whisper names the room of a talisman
        put("aide", 0),
        "scoreboard players set #piece mj_n -1",
        "scoreboard players operation #piece mj_n = @e[type=item_display,tag=mj_hn_ofuda,sort=random,limit=1] mj_hn_piece",
        *[
            f"execute if score #piece mj_n matches {number[name]} run "
            + tell(
                here,
                {"text": "Une voix d'enfant murmure : ", "color": GREY, "italic": True},
                {"text": f"« {piece(number[name])} »", "color": PALE, "bold": True},
            )
            for name in zones
        ],
        f"execute if score #piece mj_n matches 0.. as {alive} at @s run playsound entity.vex.ambient master @s ~ ~ ~ 0.7 0.6",
    )
    dot = {"text": "  •  ", "color": GREY, "bold": False}
    F(
        "role",
        "execute if score @s mj_retour matches 1.. run return 0",  # the way out is counting down
        "execute if entity @s[tag=mj_hn_prise] run return run "
        + bar({"text": "Tu es enfermé. Fais-toi entendre !", "color": RED}),
        "execute if entity @s[tag=mj_hn_casier] run return run "
        + bar(
            {"text": "Caché", "color": PALE, "bold": True},
            dot,
            {"text": "accroupi : sortir", "color": "white"},
        ),
        "scoreboard players operation #q mj_n = @s mj_hn_pile",
        f"scoreboard players set #r mj_n {BATTERY // 100}",
        "scoreboard players operation #q mj_n /= #r mj_n",
        bar(
            {"text": SC("lampe") + " ", "color": GREY},
            {"score": {"name": "#q", "objective": "mj_n"}, "color": GOLD, "bold": True},
            {"text": " %", "color": GREY},
            dot,
            {"text": SC("talismans") + " ", "color": GREY},
            {"score": {"name": "@s", "objective": "mj_hn_ofuda"}, "color": GOLD, "bold": True},
            {"text": f"/{CARRY}", "color": GREY},
        ),
    )
    F(
        "chaque",  # once a second, as each player still in
        call("role"),
        call("usure"),
        "execute if entity @s[tag=mj_hn_prise] run return 0",
        call("coeur"),
        "scoreboard players remove @s mj_hn_songe 1",
        f"execute if score @s mj_hn_songe matches ..0 if score {n('h')} matches ..2 run {call('songe')}",
    )
    F(
        "horloge",  # m and s: the time left, for the bar
        f"scoreboard players set #m mj_n {20 * LONG}",
        f"scoreboard players operation #m mj_n -= {n('t')}",
        f"execute if score {n('e')} matches 2..3 run scoreboard players operation #m mj_n = {n('fuite')}",
        "execute if score #m mj_n matches ..0 run scoreboard players set #m mj_n 0",
        "scoreboard players add #m mj_n 19",
        "scoreboard players operation #m mj_n /= #20 mj_n",
        "scoreboard players operation #s mj_n = #m mj_n",
        "scoreboard players operation #m mj_n /= #60 mj_n",
        "scoreboard players operation #s mj_n %= #60 mj_n",
        f"effect give {alive} saturation 2 0 true",
        f"execute unless score {n('e')} matches 1..3 run return 0",
        f"execute as {alive} at @s run {call('chaque')}",
        # in the old wing, every lamp fails now and then
        "execute store result score #alea mj_n run random value 1..20",
        f"execute if score #alea mj_n matches 1 if score {n('panne')} matches 0 run {put('panne', 22)}",
        call("compte"),
        f"scoreboard players add {n('aide')} 1",
        f"execute if score {n('e')} matches 1 if score {n('aide')} matches {HELP}.. run {call('murmure')}",
    )
    F(
        "compte",  # somebody left with a talisman: it comes back in front of the altar
        f"execute unless score {n('e')} matches 1 run return 0",
        "execute store result score #n mj_n if entity @e[type=item_display,tag=mj_hn_ofuda]",
        f"scoreboard players operation #n mj_n += {n('pose')}",
        f"scoreboard players operation #n mj_n += {alive} mj_hn_ofuda",
        f"execute if score #n mj_n >= {n('but')} run return run {put('manque', 0)}",
        f"scoreboard players add {n('manque')} 1",
        f"execute unless score {n('manque')} matches 3.. run return 0",
        put("manque", 0),
        f"scoreboard players set #piece mj_n {number['hall']}",
        f"execute in {DIM} positioned {ax + 0.5} {ay} {az - 1.5} run {call('pose_ofuda')}",
    )
    F("oublie", *[f"tag @s remove mj_hn_{k}" for k in STATES])  # out of the game, whatever the reason
    F(
        "sort",  # back in the lobby
        call("sans_lampe"),
        "execute if entity @s[tag=mj_hn_casier] as @e[type=interaction,tag=mj_hn_plein] if score @s mj_hn_id = #id mj_n"
        " run tag @s remove mj_hn_plein",
        call("oublie"),
        "execute if entity @s[team=mj_hanako] run team leave @s",
        "effect clear @s resistance",
        "effect clear @s blindness",
        call("vide"),
    )

    # ------------------------------------------------------------------ what the walkers know
    num = lambda c: "[" + ",".join(f"{v:.2f}d" for v in c) + "]"
    table = [
        f"data modify storage {ST} suite.z{a}_{b} set value ["
        + ",".join(
            f"{{a:{num(p)},b:{num((*q[:1], q[1], *q[2:]))},n:{after},p:{door},r:{rest}}}"
            for p, q, after, door, rest in found
        )
        + "]"
        for (a, b), found in g["ways"].items()
    ]
    F("carte", f"data remove storage {ST} suite", *table)
    doors = ",".join(
        f'{{p:{k},x:{x},y:{y},h:{y + 1},z:{z},k:"{kind}"}}' for k, (x, y, z, kind, _) in enumerate(g["doors"])
    )
    scores = ("id", *own, "piece", "vers", "sens", "plan", "apres", "attend", "porte", "capture")
    return dict(
        tick=[f"execute if score {n('p')} matches 2 in {DIM} run {call('partie')}"],
        second=[f"execute if score {n('p')} matches 2 run {call('horloge')}"],
        load=[
            call("carte"),
            f"data modify storage {ST} portes set value [{doors}]",
            *(f"scoreboard objectives add mj_hn_{k} dummy" for k in scores),
            "scoreboard players set #8 mj_n 8",
            "scoreboard players set #-1 mj_n -1",
            "team add mj_hanako",
            "team modify mj_hanako nametagVisibility never",  # a name would be read through the walls
            "team modify mj_hanako collisionRule never",
        ],
    )


def middle_home(g):
    x, y, z = g["home"]
    return x, y, z


def profile(g, kit):
    """What the profile of a player keeps of a game that ends (lobby/profil.py)."""
    return kit.escaped("ecole", "silence")


def decor(g, _):
    """The plates of the rooms: no light of their own, the lamp has to find them."""
    return [
        f"summon text_display {x} {y} {z} "
        + f"{{Tags:[mj_deco],Rotation:[{yaw}f,0f],background:{0xFF3B2A1E - (1 << 32)},view_range:0.4f,"
        + T % (0.62, 0.62, 0.62)
        + ",text:"
        + SNBT(
            [
                {"text": f" {kanji} ", "color": "#f4e6c8", "bold": True},
                {"text": f"\n {french} ", "color": "#c9b28a", "bold": False},
            ]
        )
        + "}"
        for x, y, z, yaw, kanji, french in g["signs"]
    ]
