"""Hide and Seek: the rules, as functions of the data pack (the village is in village.py).

A hidden player is invisible and drags a displayed block along. After a second without a key they become a
real block of the village: a marker holds the cell, an invisible seat holds the player just above, and what was
in the cell is kept aside to be put back. Everything they own in the world carries their number, ``mj_id``.
"""

import json
import re

from jeux.hide_seek import menus
from moteur.commun import GR
from outils.dessin.maisons import OPEN
from outils.pleins import WHOLE
from rendu.hud import pill, raw, row, seg

HIDING, SEEKING = 30, 300  # seconds
STILL = 20  # ticks without a key before turning into a real block
REACH, STEP = 4.6, 0.2  # what a search reaches, as far as the game outlines a block
ASIDE = -60  # height, far below the island, where the replaced blocks wait
DRESS = (
    ("head", "leather_helmet"),
    ("chest", "leather_chestplate"),
    ("legs", "leather_leggings"),
    ("feet", "leather_boots"),
)
# What a hidden player can make heard with the bell: [shown as, its name, the sound]
SOUNDS = (
    ("cat_spawn_egg", "Chat", "entity.cat.ambient"),
    ("fox_spawn_egg", "Renard", "entity.fox.ambient"),
    ("frog_spawn_egg", "Grenouille", "entity.frog.ambient"),
    ("chicken_spawn_egg", "Poule", "entity.chicken.ambient"),
    ("villager_spawn_egg", "Villageois", "entity.villager.ambient"),
    ("witch_spawn_egg", "Rire", "entity.witch.celebrate"),
    ("panda_spawn_egg", "Éternuement", "entity.panda.sneeze"),
    ("bell", "Cloche", "block.bell.use"),
    ("firework_rocket", "Feu d'artifice", "entity.firework_rocket.large_blast"),
)
EVERYWHERE = 25  # volume: 16 blocks for each 1, so it still has two thirds of its strength across the village
LAMP = 'goat_horn[custom_data~{mj:"fouille"}]'
VIOLET, GREY, GOLD, RED = "#d59bff", "gray", "#ffd65c", "#ff7a7a"


def mark(g):
    """The start of the tags of a map: two games can go on at once, each on its own."""
    return "mj_hs" + own(g)


def own(g):
    """What follows the names a map does not share: nothing for the first one."""
    return str(g.get("level", ""))


def forms(props):
    """[block, its state, its name] for each choice; the first is never used, choices start at 1."""
    out = []
    for block, name in props:
        kind, _, states = block.partition("[")
        state = f'Name:"minecraft:{kind}"'
        if states:
            pairs = (s.split("=") for s in states[:-1].split(","))
            state += ",Properties:{" + ",".join(f'{k}:"{v}"' for k, v in pairs) + "}"
        out.append(f'{{bloc:"{block}",etat:{{{state}}},nom:{json.dumps(name, ensure_ascii=False)}}}')
    return "[{}," + ",".join(out) + "]"


def when(i):
    """What makes the bar change: alone in the village, then seekers still waiting."""
    alone = f"if score #{i}_seul mj_n matches 1"
    return alone, f"if score #{i}_seul mj_n matches 0 if score #{i}_sec mj_n matches ..-1"


def second_line(g, kit):
    """The second line of the screen: (condition, pills), the last one that applies wins."""
    i = g["id"]
    alone, before = (f"execute {c} run " for c in when(i))
    return [
        ("", row(pill("oeil", *kit.left("#d59bff", " cachés")), kit.live)),
        (
            before,
            row(
                pill("oeil", raw("$(v)", "#d59bff"), seg(" cachés", GR)),
                pill("sablier", seg("Chercheurs dans ", GR), *kit.time),
            ),
        ),
        (alone, row(pill("oeil", seg("Visite libre", "#d59bff")), kit.live)),
    ]


def rules(g, kit):
    """Writes the functions; returns the lines to run every tick, every second and at load."""
    i, NS, SC, SNBT, bar, leave = g["id"], kit.NS, kit.SC, kit.SNBT, kit.bar, kit.leave
    ST, T, PROPS = f"{NS}:cache{own(g)}", mark(g), g["props"]
    mask, bell = (f'paper[custom_data~{{mj:"{what}{own(g)}"}}]' for what in ("deguise", "bruit"))
    here = f"@a[tag=mj_{i}]"
    alive = f"@a[tag=mj_vivant_{i}]"
    inside = f"tag=mj_{i},scores={{mj_lieu={kit.number}}}"  # not those who watch from the balcony
    hidden, seekers = "@a[tag=mj_hs_cache]", "@a[tag=mj_hs_cherche]"
    # who hears a hidden player, and how loud: the seekers from one end of the village to the other
    ears = (seekers, EVERYWHERE), (f"@a[tag=mj_{i},tag=!mj_hs_cherche]", 1)
    n = lambda k: f"#{i}_{k} mj_n"
    call = lambda name: f"function {NS}:{i}/{name}"
    # The tags are written « mj_hs_ » below, and get here the name of the map. All of them share who has
    # already been a seeker, « deja »: each one in turn, wherever the evening goes.
    here_only = lambda text: re.sub(r"\bmj_hs_(?!deja)", f"{T}_", text)
    F = lambda name, *lines: kit.W(kit.fn / f"{i}/{name}.mcfunction", here_only("\n".join(lines)) + "\n")
    at = lambda sel, name: f"execute as {sel} at @s run {call(name)}"
    mine = lambda kind, run: f"execute as @e[{kind}] if score @s mj_id = #id mj_id {run}"
    key = lambda k: f"{NS}:{k}"
    END = 20 * (HIDING + SEEKING)
    name = {"storage": ST, "nbt": "f.nom", "interpret": True, "color": VIOLET}

    def title(who, big, small, col=VIOLET, stay=50):
        return [
            f"title {who} times 5 {stay} 10",
            f"title {who} subtitle " + SNBT({"text": small, "color": "white"}),
            f"title {who} title " + SNBT({"text": SC(big), "color": col, "bold": True}),
        ]

    sound = lambda who, what, vol=1, pitch=1: (
        f"execute as {who} at @s run playsound {what} master @s ~ ~ ~ {vol} {pitch}"
    )

    pressed = lambda k: {
        "condition": "minecraft:entity_properties",
        "entity": "this",
        "predicate": {"type_specific": {"type": "minecraft:player", "input": {k: True}}},
    }
    kit.data(
        "predicate/touche.json",
        {
            "condition": "minecraft:any_of",
            "terms": [pressed(k) for k in ("forward", "backward", "left", "right", "jump", "sneak")],
        },
    )
    kit.data(
        "predicate/au_sol.json",
        {
            "condition": "minecraft:entity_properties",
            "entity": "this",
            "predicate": {"flags": {"is_on_ground": True}},
        },
    )
    for what, opens in (("deguise", "masque"), ("bruit", "bruits")):
        kit.data(
            f"advancement/{what}{own(g)}.json",
            {
                "criteria": {
                    "clic": {
                        "trigger": "minecraft:using_item",
                        "conditions": {
                            "item": {"predicates": {"minecraft:custom_data": {"mj": what + own(g)}}}
                        },
                    }
                },
                "rewards": {"function": f"{NS}:{i}/clic_{what}"},
            },
        )
        F(
            f"clic_{what}",  # like the way out: a click after a pause, not a held button
            f"advancement revoke @s only {NS}:{what}{own(g)}",
            "execute store result score #now mj_clic run time query gametime",
            "scoreboard players operation #ecart mj_clic = #now mj_clic",
            "scoreboard players operation #ecart mj_clic -= @s mj_clic",
            "scoreboard players operation @s mj_clic = #now mj_clic",
            f"execute unless score #ecart mj_clic matches 0..5 if entity @s[tag=mj_hs_cache] run {call(opens)}",
        )
    names = sorted({b.split("[")[0] for b in kit.map.values()})
    tag = lambda path, keep: kit.data(
        f"tags/block/{path}{own(g)}.json",
        {"values": ["#minecraft:air"] * (path != "plein") + [f"minecraft:{b}" for b in names if keep(b)]},
    )
    free = lambda b: (
        b.endswith(("_carpet", "_tulip")) or (b + "[").startswith(OPEN) and b not in ("ladder", "water")
    )
    tag("libre", free)  # a disguise may take the place of these, and gives it back
    tag("creux", lambda b: free(b) or b in ("ladder", "water"))  # no floor
    kit.data(
        f"tags/block/objets{own(g)}.json", {"values": [f"minecraft:{b.split('[')[0]}" for b, _ in PROPS]}
    )
    # a search stops there; it goes between the bars of a fence as the eyes do
    tag("plein", lambda b: b in kit.FULL or b in WHOLE or "leaves" in b or "glass" in b)

    # ------------------------------------------------------------------ start
    clean = [at("@e[type=marker,tag=mj_hs_pos]", "rend"), "kill @e[tag=mj_hs_ent]"]
    zero = [f"scoreboard players set {n(k)} 0" for k in ("t", "seul", "sec", "k")]
    F("pret", *zero, f"schedule clear {NS}:{i}/sortie", *clean)
    F(
        "depart",
        *zero,
        *clean,
        *[f"tag {alive} remove mj_hs_{k}" for k in ("cache", "cherche", "pose", "premier", "classe")],
    )
    F(
        "tirage",
        f"execute store result score #n mj_n if entity {alive}",
        f"execute if score #n mj_n matches ..1 run scoreboard players set {n('seul')} 1",
        "scoreboard players set #id mj_id 0",
        f"execute as {alive} run {call('numero')}",
        f"tag {alive} add mj_hs_cache",
        # one seeker for about five players
        *[f"execute if score #n mj_n matches {k}.. run {call('designe')}" for k in (2, 8, 13, 18)],
        at(hidden, "cache_toi"),
    )
    F(
        "numero",
        "scoreboard players add #id mj_id 1",
        "scoreboard players operation @s mj_id = #id mj_id",
        "scoreboard players set @s mj_fixe 0",
        "scoreboard players reset @s mj_bruit",
        "execute store result score @s mj_deg run random value 1..%d" % len(PROPS),
    )
    F(
        "designe",  # not twice the same player before the others had their turn
        "execute unless entity @a[tag=mj_hs_cache,tag=!mj_hs_deja] run tag @a[tag=mj_hs_cache] remove mj_hs_deja",
        at("@a[tag=mj_hs_cache,tag=!mj_hs_deja,sort=random,limit=1]", "premier"),
    )
    F(
        "premier",
        "tag @s add mj_hs_deja",
        "tag @s add mj_hs_premier",
        call("recrue"),
    )
    F(
        "recrue",  # a new seeker: in the village, or in the room as long as the others hide
        call("cherche"),
        f"execute if score {n('t')} matches {20 * HIDING}.. run return run {call('lache')}",
        "tp @s {} {} {} 180 0".format(g["room"][0] + 0.5, g["room"][1], g["room"][2] + 0.5),
        *title("@s", "tu cherches !", "attends ici, les autres se cachent", RED, 70),
        "execute at @s run playsound block.note_block.bell master @s ~ ~ ~ 1 0.7",
    )
    # Somebody enters while the game is on: it starts for good if there was only a visit
    says = lambda text: (
        f"tellraw {here} "
        + SNBT(
            [
                "",
                {"text": "◆ ", "color": VIOLET},
                {"selector": "@s", "color": "white"},
                {"text": text, "color": GREY},
            ]
        )
    )
    F(
        "arrive",
        f"execute if score {n('seul')} matches 1 run {call('reprise')}",
        f"tag @s add mj_vivant_{i}",
        f"execute if score {n('t')} matches ..4 run return run {call('place')}",  # the draw is still to come
        says(" arrive en cours de partie et cherche avec les autres."),
        call("recrue"),
    )
    F(
        "reprise",
        says(" arrive : la partie commence !"),
        at(hidden, "oublie"),
        call("depart"),
        f"execute as {alive} run {call('place')}",
    )
    F(
        "place",
        f"scoreboard players add {n('k')} 1",
        *[
            f"execute if score {n('k')} matches {k} run tp @s {x + 0.5} {y} {z + 0.5} 180 0"
            for k, (x, y, z) in enumerate(g["starts"], 1)
        ],
    )
    # Only the player sees it; a right click opens a window
    tool = lambda slot, model, name, lore, what: (
        f"item replace entity @s hotbar.{slot} with paper["
        f'item_model="{NS}:{model}",custom_name={{text:"{name}",color:"{VIOLET}",italic:false}},'
        f'lore=[{{text:"Clic droit : {lore}",color:"gray",italic:false}}],'
        f'custom_data={{mj:"{what}"}},max_stack_size=1,'
        'consumable={consume_seconds:100000f,animation:"none",has_consume_particles:false}]'
    )
    F(
        "cache_toi",
        "team join mj_cache @s",
        "effect give @s invisibility infinite 0 true",
        "effect give @s resistance infinite 4 true",
        tool(0, "masque", "Changer de déguisement", "choisir un objet du décor", "deguise" + own(g)),
        tool(1, "clochette", "Faire du bruit", "choisir un son", "bruit" + own(g)),
        *[
            line
            for k in ("mj_choix", "mj_son")
            for line in (f"scoreboard players set @s {k} 0", f"scoreboard players enable @s {k}")
        ],
        call("apparait"),
        f"execute if score {n('seul')} matches 1 run return run {call('visite')}",
        *title("@s", "cache-toi !", f"choisis ton objet, tu as {HIDING} secondes", stay=60),
        "playsound block.note_block.bell master @s ~ ~ ~ 1 1.4",
    )
    F(
        "visite",
        *title("@s", "visite libre", "change-toi en objet, puis ne bouge plus"),
        "tellraw @s "
        + SNBT(
            [
                {"text": "◆ ", "color": VIOLET},
                {"text": "Tu es seul : découvre la carte, les objets et les sons. ", "color": "white"},
                {"text": "La partie commence dès qu'un autre joueur arrive.", "color": GREY},
            ]
        ),
    )
    F("masque", f'function {NS}:menu {{menu:"mj_deguise{own(g)}"}}')
    F("bruits", f'function {NS}:menu {{menu:"mj_bruit"}}')
    F(
        "bruit",  # a sound was chosen; mj_bruit: seconds since then
        "scoreboard players operation #c mj_n = @s mj_son",
        "scoreboard players set @s mj_son 0",
        "scoreboard players enable @s mj_son",
        f"execute unless score #c mj_n matches 1..{len(SOUNDS)} run return 0",
        # as a block: two seconds for what follows before « tu es un vrai bloc » comes back
        "execute if entity @s[tag=mj_hs_pose] run scoreboard players set @s mj_fixe 3",
        "execute if score @s mj_bruit matches ..2 run return run "
        + bar({"text": "Attends un peu avant de refaire du bruit.", "color": GREY}),
        "scoreboard players set @s mj_bruit 0",
        *[
            f"execute if score #c mj_n matches {k} run playsound {what} master {who} ~ ~ ~ {loud} 1"
            for k, (*_, what) in enumerate(SOUNDS, 1)
            for who, loud in ears
        ],
        bar({"text": "♪ ", "color": VIOLET}, {"text": "On t'entend !", "color": "white"}),
    )

    # ------------------------------------------------------------------ disguise
    F(
        "forme",  # f: the object of this player
        f"execute store result storage {ST} a.i int 1 run scoreboard players get @s mj_deg",
        f"{call('forme_lit')} with storage {ST} a",
    )
    F("forme_lit", f"$data modify storage {ST} f set from storage {ST} formes[$(i)]")
    F(
        "apparait",
        "scoreboard players operation #id mj_id = @s mj_id",
        mine("type=block_display,tag=mj_hs_bloc", "run kill @s"),
        call("forme"),
        f"{call('montre')} with storage {ST} f",
        "scoreboard players operation @e[tag=mj_hs_neuf] mj_id = @s mj_id",
        "tag @e[tag=mj_hs_neuf] remove mj_hs_neuf",
    )
    F(
        "montre",
        "$summon block_display ~ ~ ~ {Tags:[mj_hs_ent,mj_hs_bloc,mj_hs_neuf],teleport_duration:1,block_state:$(etat),"
        "transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[-0.5f,0f,-0.5f],scale:[1f,1f,1f]}}",
    )
    F(
        "choisit",
        "scoreboard players operation #c mj_n = @s mj_choix",
        "scoreboard players set @s mj_choix 0",
        "scoreboard players enable @s mj_choix",
        f"execute unless score #c mj_n matches 1..{len(PROPS)} run return 0",
        f"execute if score {n('seul')} matches 0 if score {n('t')} matches {20 * HIDING}.. run return run "
        + bar({"text": "Trop tard : les chercheurs sont là.", "color": RED}),
        "scoreboard players operation @s mj_deg = #c mj_n",
        f"execute if entity @s[tag=mj_hs_pose] run {call('leve')}",
        f"execute at @s run {call('apparait')}",
        "scoreboard players set @s mj_fixe 0",
        bar(
            {"text": "Tu es ", "color": "white"},
            name,
            {"text": " : ne bouge plus pour te figer", "color": GREY},
        ),
        "playsound item.armor.equip_leather master @s ~ ~ ~ 1 1.2",
        "particle cherry_leaves ~ ~1 ~ 0.4 0.4 0.4 0 12",
    )
    F(
        "cache",  # every tick, for each hidden player
        f"execute if entity @s[tag=mj_hs_pose] run return run {call('fixe')}",
        "scoreboard players operation #id mj_id = @s mj_id",
        mine("type=block_display,tag=mj_hs_bloc", "run tp @s ~ ~ ~"),
        f"execute if predicate {key('touche')} run return run scoreboard players set @s mj_fixe 0",
        f"execute unless predicate {key('au_sol')} run return run scoreboard players set @s mj_fixe 0",
        "scoreboard players add @s mj_fixe 1",
        f"execute if score @s mj_fixe matches {STILL}.. run {call('fige')}",
    )
    no = bar({"text": "Tu ne peux pas te figer ici : décale-toi un peu.", "color": GREY})
    busy = "execute if score @s mj_retour matches 1.. run return 0"  # the way out is counting down
    F(
        "refus",
        "execute if score @s mj_fixe matches %d.. run scoreboard players set @s mj_fixe %d"
        % (STILL + 40, STILL),
        busy,
        f"execute if score @s mj_fixe matches {STILL} run {no}",
    )
    F(
        "fige",  # a whole floor below, nothing and nobody in the cell
        "execute store result score #y mj_n run data get entity @s Pos[1] 100",
        "scoreboard players operation #y mj_n %= #100 mj_n",
        f"execute unless score #y mj_n matches ..10 run return run {call('refus')}",
        f"execute align xyz unless block ~ ~ ~ #{key('libre' + own(g))} run return run {call('refus')}",
        f"execute align xyz if block ~ ~-1 ~ #{key('creux' + own(g))} run return run {call('refus')}",
        "tag @s add mj_hs_moi",
        "scoreboard players set #ok mj_n 1",
        "execute align xyz if entity @a[tag=!mj_hs_moi,dx=0,dy=0,dz=0] run scoreboard players set #ok mj_n 0",
        "tag @s remove mj_hs_moi",
        f"execute if score #ok mj_n matches 0 run return run {call('refus')}",
        "scoreboard players operation #id mj_id = @s mj_id",
        mine("type=block_display,tag=mj_hs_bloc", "run kill @s"),
        call("forme"),
        call("case"),
        f"execute align xyz run {call('pose')} with storage {ST} f",
        "scoreboard players operation @e[tag=mj_hs_neuf] mj_id = @s mj_id",
        "ride @s mount @e[type=item_display,tag=mj_hs_neuf,limit=1]",
        "tag @e[tag=mj_hs_neuf] remove mj_hs_neuf",
        "tag @s add mj_hs_pose",
        "scoreboard players set @s mj_fixe 0",
        "playsound block.wood.place master @s ~ ~ ~ 0.7 1.3",
    )
    F(
        "case",  # x: where the block of number mj_id waits
        "scoreboard players operation #x mj_n = #id mj_id",
        f"scoreboard players {'add' if g['x'] >= 0 else 'remove'} #x mj_n {abs(g['x'])}",
        f"execute store result storage {ST} f.x int 1 run scoreboard players get #x mj_n",
    )
    F(
        "pose",
        f"$clone ~ ~ ~ ~ ~ ~ $(x) {ASIDE} 0 strict",
        "$setblock ~ ~ ~ $(bloc) strict",
        "summon marker ~.5 ~ ~.5 {Tags:[mj_hs_ent,mj_hs_pos,mj_hs_neuf]}",
        # The seat: the eyes stay above the block. Invisible, or F3+B would draw it through the block
        'summon item_display ~.5 ~.3 ~.5 {"Bukkit.invisible":1b,Tags:[mj_hs_ent,mj_hs_siege,mj_hs_neuf]}',
    )
    F(
        "fixe",  # every tick, for each player turned into a block
        "scoreboard players add @s mj_fixe 1",
        f"execute if predicate {key('touche')} run return run {call('libre')}",
        "scoreboard players set #ok mj_n 0",
        "execute on vehicle if entity @s[tag=mj_hs_siege] run scoreboard players set #ok mj_n 1",
        f"execute if score #ok mj_n matches 0 run return run {call('libre')}",
        "execute if score @s mj_fixe matches 41.. run scoreboard players set @s mj_fixe 1",
        busy,
        # at once, over the game's own « press shift to dismount »
        "execute if score @s mj_fixe matches 1..2 run "
        + bar(
            {"text": "◆ ", "color": VIOLET},
            {"text": SC("tu es un vrai bloc"), "color": "white"},
            {"text": "   " + SC("bouge pour repartir"), "color": GREY},
        ),
    )
    F("libre", call("leve"), f"execute at @s run {call('apparait')}", 'title @s actionbar ""')
    F(
        "leve",
        "tag @s remove mj_hs_pose",
        "scoreboard players set @s mj_fixe 0",
        "ride @s dismount",
        "scoreboard players operation #id mj_id = @s mj_id",
        "tag @s add mj_hs_moi",
        mine("tag=mj_hs_ent", f"at @s run {call('range')}"),
        "tag @s remove mj_hs_moi",
    )
    F(
        "range",
        f"execute if entity @s[tag=mj_hs_pos] run {call('rend')}",
        # near: whoever goes back to the lobby is already there when this runs
        "execute if entity @s[tag=mj_hs_pos] run tp @a[tag=mj_hs_moi,distance=..4,limit=1] ~ ~ ~",
        "kill @s",
    )
    F(
        "rend",  # as the marker: the cell gets back what it held
        "scoreboard players operation #id mj_id = @s mj_id",
        call("case"),
        f"{call('remet')} with storage {ST} f",
    )
    F("remet", f"$clone $(x) {ASIDE} 0 $(x) {ASIDE} 0 ~ ~ ~ strict")
    F(
        "oublie",  # no longer hidden, whatever the reason
        "execute unless entity @s[tag=mj_hs_cache] run return 0",
        f"execute if entity @s[tag=mj_hs_pose] run {call('leve')}",
        "scoreboard players operation #id mj_id = @s mj_id",
        mine("tag=mj_hs_ent", "run kill @s"),
        "tag @s remove mj_hs_cache",
        "effect clear @s invisibility",
        *[f"scoreboard players reset @s mj_{k}" for k in ("choix", "son")],
        *[f"clear @s {item}" for item in (mask, bell)],
        'title @s actionbar ""',
    )

    # ------------------------------------------------------------------ search
    red = "dyed_color=9180224,unbreakable={},enchantments={binding_curse:1},enchantment_glint_override=false"
    # Seekers cannot strike what they do not see: the sound of the blow would give invisible players away
    short = (
        'attribute_modifiers=[{type:"entity_interaction_range",amount:-10,operation:"add_value",slot:"chest",id:"%s:bras"}]'
        % NS
    )
    F(
        "cherche",
        call("oublie"),
        "tag @s add mj_hs_cherche",
        "team join mj_cherche @s",
        "effect give @s resistance infinite 4 true",
        *[
            f"item replace entity @s armor.{slot} with {item}[{red}{',' + short if slot == 'chest' else ''}]"
            for slot, item in DRESS
        ],
    )
    F(
        "lanterne",
        "scoreboard players set @s mj_corne 0",
        "item replace entity @s hotbar.0 with goat_horn["
        f'item_model="minecraft:soul_lantern",custom_name={{text:"Fouiller",color:"{RED}",italic:false}},'
        'lore=[{text:"Clic droit sur un objet : est-ce un joueur ?",color:"gray",italic:false}],'
        'custom_data={mj:"fouille"},max_stack_size=1,'
        'instrument={sound_event:"minecraft:intentionally_empty",use_duration:1.5f,range:1f,description:""},'
        # no block has an outline in adventure mode, except those an item can be placed on
        f'can_place_on={{blocks:"#{key("objets" + own(g))}"}},tooltip_display={{hidden_components:[instrument,can_place_on]}},'
        "use_effects={can_sprint:true,speed_multiplier:1f,interact_vibrations:false}]",
    )
    F(
        "lache",  # a seeker enters the village
        call("lanterne"),
        "tp @s {} {} {} 180 0".format(g["plaza"][0] + 0.5, g["plaza"][1], g["plaza"][2] + 0.5),
        *title("@s", "trouve-les !", "clic droit avec la lanterne sur un objet", RED),
    )
    F(
        "ouverture",
        at(seekers, "lache"),
        f"clear {hidden} {mask}",
        *title(hidden, "ils arrivent !", "ne bouge plus quand ils te regardent"),
        f"tellraw {hidden} "
        + SNBT(
            [
                {"text": "♪ ", "color": VIOLET},
                {"text": "Nargue-les avec ta clochette. ", "color": "white"},
                {"text": "Si tu ne t'en sers pas, tu miaules tout seul de temps en temps.", "color": GREY},
            ]
        ),
        sound(here, "block.bell.use", 0.8, 0.8),
    )
    F(
        "fouille",
        "scoreboard players set @s mj_corne 0",
        "tag @s add mj_hs_moi",
        "scoreboard players set #pas mj_n 0",
        f"execute anchored eyes positioned ^ ^ ^ run {call('rayon')}",
        "tag @s remove mj_hs_moi",
    )
    cell = "execute align xyz positioned ~.5 ~ ~.5"
    held = "@e[type=marker,tag=mj_hs_pos,distance=..0.2,limit=1]"
    F(
        "rayon",
        "scoreboard players add #pas mj_n 1",
        f"{cell} if entity {held} run return run {call('touche')}",
        "execute positioned ~ ~-0.5 ~ as @a[tag=mj_hs_cache,tag=!mj_hs_pose,distance=..0.75,sort=nearest,limit=1]"
        f" run return run {call('trouve')}",
        f"execute if block ~ ~ ~ #{key('plein' + own(g))} run return run {call('rien')}",
        f"execute if score #pas mj_n matches ..{round(REACH / STEP)} positioned ^ ^ ^{STEP} run return run {call('rayon')}",
        call("rien"),
    )
    F(
        "touche",
        f"execute as {held} run scoreboard players operation #id mj_id = @s mj_id",
        f"execute as @a[tag=mj_hs_pose] if score @s mj_id = #id mj_id run {call('trouve')}",
    )
    F(
        "rien",
        "particle smoke ~ ~ ~ 0.1 0.1 0.1 0.01 6",
        "execute as @a[tag=mj_hs_moi] run " + bar({"text": SC("personne ici"), "color": GREY}),
        "playsound block.wood.hit master @a[tag=mj_hs_moi] ~ ~ ~ 0.8 0.7",
    )
    F(
        "trouve",  # as the hidden player; mj_hs_moi: who found them
        f"execute store result score @s mj_place if entity {hidden}",
        "tag @s add mj_hs_classe",
        call("forme"),
        f"tellraw {here} "
        + SNBT(
            [
                "",
                {"text": "◆ ", "color": VIOLET},
                {"selector": "@s", "color": "white"},
                {"text": " était ", "color": GREY},
                name,
                {"text": ", trouvé par ", "color": GREY},
                {"selector": "@a[tag=mj_hs_moi,limit=1]", "color": RED},
            ]
        ),
        "execute at @s run particle poof ~ ~0.6 ~ 0.3 0.3 0.3 0.02 20",
        "execute at @s run particle cherry_leaves ~ ~1.5 ~ 0.8 0.6 0.8 0 40",
        call("cherche"),
        call("lanterne"),
        *title("@s", "trouvé !", "à ton tour de chercher les autres", RED),
        f"playsound entity.cat.hurt master {here} ~ ~ ~ 1 1",
        sound(here, "block.note_block.bell", 1, 1.4),
    )

    # ------------------------------------------------------------------ the game
    F(
        "partie",
        f"scoreboard players add {n('t')} 1",
        f"execute if score {n('t')} matches 2.. as @a[{inside},tag=!mj_vivant_{i}] at @s run {call('arrive')}",
        f"execute if score {n('t')} matches 5 run {call('tirage')}",
        f"execute if score {n('t')} matches 30 as {hidden} run {call('masque')}",
        *[
            f"execute if score {n('seul')} matches 0 if score {n('t')} matches {20 * (HIDING - k)} run {x}"
            for k in (3, 2, 1)
            for x in (
                f"title {here} times 0 25 5",
                f'title {here} subtitle ""',
                f"title {here} title " + SNBT({"text": str(k), "color": GOLD, "bold": True}),
                sound(here, "block.note_block.pling", 1, 0.8),
            )
        ],
        f"execute if score {n('seul')} matches 0 if score {n('t')} matches {20 * HIDING} run {call('ouverture')}",
        at("@a[tag=mj_hs_cache,scores={mj_choix=1..}]", "choisit"),
        at("@a[tag=mj_hs_cache,scores={mj_son=1..}]", "bruit"),
        at(hidden, "cache"),
        at("@a[tag=mj_hs_cherche,scores={mj_corne=1..}]", "fouille"),
        f"execute if score {n('t')} matches 6.. run {call('juge')}",
    )
    F(
        "juge",
        f"execute store result score #caches mj_n if entity {hidden}",
        f"execute store result score #autres mj_n if entity {seekers}",
        # empty: the arena ends by itself
        "execute if score #caches mj_n matches 0 if score #autres mj_n matches 0 run return 0",
        f"execute if score #caches mj_n matches 0 run return run {call('gagne_chercheurs')}",
        f"execute if score {n('seul')} matches 1 if score {n('t')} matches {END}.. run return run {call('fin')}",
        f"execute if score {n('seul')} matches 1 run return 0",
        f"execute if score {n('t')} matches {END}.. run return run {call('gagne_caches')}",
        "execute if score #autres mj_n matches 1.. run return 0",
        f"execute if score #caches mj_n matches 1 run return run {call('gagne_caches')}",
        call("designe"),  # the last seeker left
        f"tellraw {here} "
        + SNBT({"text": "Le chercheur est parti : un autre est tiré au sort.", "color": GREY}),
    )
    F(
        "gagne_chercheurs",  # they come first, then the last found
        "scoreboard players add @a[tag=mj_hs_classe] mj_place 1",
        "scoreboard players set @a[tag=mj_hs_premier] mj_place 1",
        "tag @a[tag=mj_hs_premier] add mj_hs_classe",
        *title(here, "tous trouvés !", "les chercheurs gagnent", RED),
        call("fin"),
    )
    F(
        "gagne_caches",
        f"scoreboard players set {hidden} mj_place 1",
        f"tag {hidden} add mj_hs_classe",
        *title(here, "bien cachés !", "les cachés gagnent"),
        f"execute as {hidden} run {call('annonce')}",
        call("fin"),
    )
    F(
        "annonce",
        call("forme"),
        f"tellraw {here} "
        + SNBT(
            [
                "",
                {"text": "◆ ", "color": VIOLET},
                {"selector": "@s", "color": "white"},
                {"text": " n'a pas été trouvé : ", "color": GREY},
                name,
            ]
        ),
    )
    F(
        "fin",
        f"function {NS}:phase/{i}_3",
        at(hidden, "revele"),
        *clean,
        f"clear {alive} {LAMP}",
        sound(here, "ui.toast.challenge_complete", 0.6, 1.2),
        f"tellraw {here} " + SNBT({"text": "Partie finie, retour au hub dans 8 secondes.", "color": GREY}),
        f"schedule function {NS}:{i}/sortie 160t",
    )
    F("revele", call("oublie"), "effect give @s glowing 8 0 true")
    F("sortie", f"execute as @a[{inside}] at @s run {leave}")  # also who came in after the end

    # ------------------------------------------------------------------ once a second
    miaou = lambda every, span: (
        f"execute if score {n('sec')} matches {span} as {hidden} at @s run {call(f'indice_{every}')}"
    )
    for every in (25, 10):  # each at their own time
        F(
            f"indice_{every}",
            "scoreboard players operation #k mj_n = @s mj_id",
            "scoreboard players operation #k mj_n *= #7 mj_n",
            f"scoreboard players operation #k mj_n += {n('sec')}",
            f"scoreboard players operation #k mj_n %= #{every} mj_n",
            # not for who made a noise of their own a moment ago
            *[
                f"execute if score #k mj_n matches 0 unless score @s mj_bruit matches ..{every - 1}"
                f" run playsound entity.cat.ambient master {who} ~ ~ ~ {loud} 1"
                for who, loud in ears
            ],
        )
    F(
        "horloge",  # sec: since the seekers came in; m and s: the time left, for the bar
        f"scoreboard players operation {n('sec')} = {n('t')}",
        f"scoreboard players operation {n('sec')} /= #20 mj_n",
        f"scoreboard players remove {n('sec')} {HIDING}",
        f"scoreboard players set #m mj_n {SEEKING}",
        f"execute if score {n('seul')} matches 0 if score {n('sec')} matches ..-1 run scoreboard players set #m mj_n 0",
        f"scoreboard players operation #m mj_n -= {n('sec')}",
        "scoreboard players operation #s mj_n = #m mj_n",
        "scoreboard players operation #m mj_n /= #60 mj_n",
        "scoreboard players operation #s mj_n %= #60 mj_n",
        f"effect give {alive} saturation 2 0 true",
        "scoreboard players add @a[tag=mj_hs_cache,scores={mj_bruit=0..}] mj_bruit 1",
        f"execute if score {n('seul')} matches 1 run return 0",
        miaou(25, f"75..{SEEKING - 61}"),
        miaou(10, f"{SEEKING - 60}.."),
    )
    F(
        "menage",  # what a player who left or lost the connection left behind
        "scoreboard players operation #id mj_id = @s mj_id",
        "scoreboard players set #ok mj_n 0",
        f"execute as {hidden} if score @s mj_id = #id mj_id run scoreboard players set #ok mj_n 1",
        "execute if score #ok mj_n matches 1 run return 0",
        f"execute if entity @s[tag=mj_hs_pos] at @s run {call('rend')}",
        "kill @s",
    )
    F(
        "sort",  # back in the lobby
        *[f"tag @s remove mj_hs_{k}" for k in ("cache", "cherche", "pose", "premier", "classe")],
        *[f"execute if entity @s[team={t}] run team leave @s" for t in ("mj_cache", "mj_cherche")],
        *[f"effect clear @s {e}" for e in ("invisibility", "resistance", "glowing")],
        *[f"scoreboard players reset @s mj_{k}" for k in ("choix", "son", "bruit")],
    )
    return dict(
        tick=[f"execute if score {n('p')} matches 2 run {call('partie')}"],
        second=[
            f"execute if score {n('p')} matches 2 run {call('horloge')}",
            f"execute as @e[tag={T}_ent] run {call('menage')}",
        ],
        load=[
            f"data modify storage {ST} formes set value {forms(PROPS)}",
            *(() if own(g) else SHARED),
        ],
        windows=lambda titled: menus.windows(g, titled, own(g), SOUNDS),
    )


# What all the maps use, made once
SHARED = (
    *(f"scoreboard objectives add {k} dummy" for k in ("mj_id", "mj_deg", "mj_fixe", "mj_bruit")),
    *(f"scoreboard objectives add {k} trigger" for k in ("mj_choix", "mj_son")),
    "scoreboard objectives add mj_corne minecraft.used:minecraft.goat_horn",
    *(f"scoreboard players set #{k} mj_n {k}" for k in (7, 10, 25, 100)),
    "team add mj_cache",
    "team modify mj_cache nametagVisibility never",
    "team modify mj_cache seeFriendlyInvisibles false",
    "team modify mj_cache collisionRule never",
    "team add mj_cherche",
    "team modify mj_cherche color red",
    "team modify mj_cherche collisionRule never",
)


def profile(g, kit):
    """What the profile of a player keeps of a game that ends (lobby/profil.py)."""
    return [kit.most("mj_pr_t"), f"{kit.won}if entity @s[{g['alive']}] run {kit.give('cache')}"]
