"""Hide and Seek: the rules, as functions of the data pack (the village is in village.py).

A hidden player is invisible and drags a displayed block along. After a second without a key they become a
real block of the village: a marker holds the cell, an invisible seat holds the player just above, and what was
in the cell is kept aside to be put back. Everything they own in the world carries their number, ``mj_id``.
"""

import json

from village import OPEN, PROPS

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
MASK = 'paper[custom_data~{mj:"deguise"}]'
LAMP = 'goat_horn[custom_data~{mj:"fouille"}]'
VIOLET, GREY, GOLD, RED = "#d59bff", "gray", "#ffd65c", "#ff7a7a"


def forms():
    """[block, its state, its name] for each choice; the first is never used, choices start at 1."""
    out = []
    for block, name in PROPS:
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


def rules(g, kit):
    """Writes the functions; returns the lines to run every tick, every second and at load."""
    i, NS, SC, SNBT, bar, leave = g["id"], kit.NS, kit.SC, kit.SNBT, kit.bar, kit.leave
    ST = f"{NS}:cache"
    here = f"@a[tag=mj_{i}]"
    alive = f"@a[tag=mj_vivant_{i}]"
    inside = f"tag=mj_{i},scores={{mj_lieu={kit.number}}}"  # not those who watch from the balcony
    hidden, seekers = "@a[tag=mj_hs_cache]", "@a[tag=mj_hs_cherche]"
    n = lambda k: f"#{i}_{k} mj_n"
    call = lambda name: f"function {NS}:{i}/{name}"
    F = lambda name, *lines: kit.W(kit.fn / f"{i}/{name}.mcfunction", "\n".join(lines) + "\n")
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
    kit.data(
        "advancement/deguise.json",
        {
            "criteria": {
                "clic": {
                    "trigger": "minecraft:using_item",
                    "conditions": {"item": {"predicates": {"minecraft:custom_data": {"mj": "deguise"}}}},
                }
            },
            "rewards": {"function": f"{NS}:{i}/ouvre"},
        },
    )
    names = sorted({b.split("[")[0] for b in kit.map.values()})
    tag = lambda path, keep: kit.data(
        f"tags/block/{path}.json",
        {"values": ["#minecraft:air"] * (path != "plein") + [f"minecraft:{b}" for b in names if keep(b)]},
    )
    free = lambda b: (
        b.endswith(("_carpet", "_tulip")) or (b + "[").startswith(OPEN) and b not in ("ladder", "water")
    )
    tag("libre", free)  # a disguise may take the place of these, and gives it back
    tag("creux", lambda b: free(b) or b in ("ladder", "water"))  # no floor
    kit.data("tags/block/objets.json", {"values": [f"minecraft:{b.split('[')[0]}" for b, _ in PROPS]})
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
    F(
        "cache_toi",
        "team join mj_cache @s",
        "effect give @s invisibility infinite 0 true",
        "effect give @s resistance infinite 4 true",
        "item replace entity @s hotbar.0 with paper["
        f'item_model="{NS}:masque",custom_name={{text:"Changer de déguisement",color:"{VIOLET}",italic:false}},'
        'lore=[{text:"Clic droit : choisir un objet du village",color:"gray",italic:false}],'
        'custom_data={mj:"deguise"},max_stack_size=1,'
        'consumable={consume_seconds:100000f,animation:"none",has_consume_particles:false}]',
        "scoreboard players set @s mj_choix 0",
        "scoreboard players enable @s mj_choix",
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
                {"text": "Tu es seul : découvre le village et les déguisements. ", "color": "white"},
                {"text": "La partie commence dès qu'un autre joueur arrive.", "color": GREY},
            ]
        ),
    )
    F("masque", f'function {NS}:menu {{menu:"mj_deguise"}}')
    F(
        "ouvre",  # like the way out: a click after a pause, not a held button
        f"advancement revoke @s only {NS}:deguise",
        "execute store result score #now mj_clic run time query gametime",
        "scoreboard players operation #ecart mj_clic = #now mj_clic",
        "scoreboard players operation #ecart mj_clic -= @s mj_clic",
        "scoreboard players operation @s mj_clic = #now mj_clic",
        f"execute unless score #ecart mj_clic matches 0..5 if entity @s[tag=mj_hs_cache] run {call('masque')}",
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
        f"execute align xyz unless block ~ ~ ~ #{key('libre')} run return run {call('refus')}",
        f"execute align xyz if block ~ ~-1 ~ #{key('creux')} run return run {call('refus')}",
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
        "scoreboard players reset @s mj_choix",
        f"clear @s {MASK}",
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
        f'can_place_on={{blocks:"#{key("objets")}"}},tooltip_display={{hidden_components:[instrument,can_place_on]}},'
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
        f"clear {hidden} {MASK}",
        *title(hidden, "ils arrivent !", "ne bouge plus quand ils te regardent"),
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
        f"execute if block ~ ~ ~ #{key('plein')} run return run {call('rien')}",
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
            f"execute if score #k mj_n matches 0 run playsound entity.cat.ambient master {here} ~ ~ ~ 1 1",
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
        "scoreboard players reset @s mj_choix",
    )
    return dict(
        tick=[f"execute if score {n('p')} matches 2 run {call('partie')}"],
        second=[
            f"execute if score {n('p')} matches 2 run {call('horloge')}",
            f"execute as @e[tag=mj_hs_ent] run {call('menage')}",
        ],
        load=[
            f"data modify storage {ST} formes set value {forms()}",
            *(f"scoreboard objectives add {k} dummy" for k in ("mj_id", "mj_deg", "mj_fixe")),
            "scoreboard objectives add mj_choix trigger",
            "scoreboard objectives add mj_corne minecraft.used:minecraft.goat_horn",
            *(f"scoreboard players set #{k} mj_n {k}" for k in (7, 10, 25, 100)),
            "team add mj_cache",
            "team modify mj_cache nametagVisibility never",
            "team modify mj_cache seeFriendlyInvisibles false",
            "team modify mj_cache collisionRule never",
            "team add mj_cherche",
            "team modify mj_cherche color red",
            "team modify mj_cherche collisionRule never",
        ],
    )


WHOLE = (  # whole cubes that solid.json leaves out
    "bamboo_block",
    "bee_nest",
    "cauldron",
    "cherry_log",
    "chiseled_stone_bricks",
    "composter",
    "dried_kelp_block",
    "hay_block",
    "jack_o_lantern",
    "melon",
    "mud_bricks",
    "mushroom_stem",
    "pumpkin",
    "sandstone",
    "white_concrete",
    "white_wool",
)
