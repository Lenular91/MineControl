"""The guides of the square: a character for each family of games, and a case where its games pass one after the other (ADR 0107).

They stand on the street, before the places of their side: no gate moves, and the drawn map does not change. A game without a
place on the square, once all of them are taken, is found here and in the compass. Their number never grows with the games.

A click on a guide opens the page of the family, one on the case opens the window of the game it shows. The case only turns while
somebody is near; the players of a family are only counted while an arena is awake, and written when their number changes.
"""

import json

from jeux.liste import FAMILIES, GAMES
from lobby import catalogue
from moteur import veille
from moteur.arenes import NUMBER
from outils.dessin.bruit import G
from rendu.fenetres import soft

# family -> its guide (x, z, turned to, name, skin, hat, tool, slim) and its case (x, z)
GUIDES = {
    "duel": ((-36.5, 5.5, -90, "Takeshi", "samourai", "casque", "katana", False), (-36.5, -5.5)),
    "last": ((-16.5, -40.5, 0, "Kage", "ninja", None, "shuriken", False), (-5.5, -40.5)),
    "course": ((5.5, 41.5, 180, "Saigyô", "moine", "kasa", "baton", False), (-5.5, 41.5)),
    "secret": ((37.5, 5.5, 90, "Byakko", "kitsune", "renard", "eventail", True), (37.5, -5.5)),
    "craft": ((16.5, -40.5, 0, "Takumi", "artisan", None, "brosse", False), (27.5, -40.5)),
}
TURNS, NEAR = 6, 24  # seconds that a game stays in the case; blocks
shown = catalogue.tabbed  # a family without games has neither guide nor case
_block = lambda x, y, z, block, size, move: (
    f"summon block_display {x} {y} {z} {{Tags:[mj_deco],block_state:{{Name:\"minecraft:{block}\"}},"
    "transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],"
    f"translation:[{move[0]}f,{move[1]}f,{move[2]}f],scale:[{size[0]}f,{size[1]}f,{size[2]}f]}}}}"
)
GLASS = {"duel": "red", "last": "orange", "course": "light_blue", "secret": "purple", "craft": "yellow"}


def put(npc, text, small):
    """What stands on the square, put again with the signs."""
    out = []
    for family in shown():
        name, _, color = FAMILIES[family]
        (x, z, yaw, who, skin, hat, tool, slim), (cx, cz) = GUIDES[family]
        out += [
            npc(x, G + 1, z, yaw, who, f"Guide {name}", skin, hat, tool, slim=slim),
            f"summon interaction {x} {G + 1} {z} {{Tags:[mj_deco,mj_guide_{family}],width:1.2f,height:2.4f,response:1b}}",
            text(
                x,
                G + 4,
                z,
                1.1,
                [{"text": small("clique pour ses jeux"), "color": color, "bold": True}],
                f"mj_deco,mj_guide_t_{family}",
            ),
            # a pedestal of dark wood, a lid, the glass between them
            _block(cx, G + 1, cz, "stripped_dark_oak_log", (1.3, 0.9, 1.3), (-0.65, 0, -0.65)),
            _block(cx, G + 1, cz, "cherry_planks", (1.5, 0.12, 1.5), (-0.75, 0.9, -0.75)),
            _block(cx, G + 1, cz, f"{GLASS[family]}_stained_glass", (1.3, 1.3, 1.3), (-0.65, 1.02, -0.65)),
            _block(cx, G + 1, cz, "cherry_planks", (1.5, 0.12, 1.5), (-0.75, 2.32, -0.75)),
            f"summon item_display {cx} {G + 2.68} {cz} {{Tags:[mj_deco,mj_tourne_hub,mj_vitrine_{family}],teleport_duration:7,"
            'item:{id:"minecraft:paper",count:1},item_display:"gui",brightness:{sky:15,block:15},'
            "transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],"
            "scale:[0.75f,0.75f,0.75f]}}",
            f"summon interaction {cx} {G + 1} {cz} {{Tags:[mj_deco,mj_case_{family}],width:1.6f,height:2.6f,response:1b}}",
            text(cx, G + 3.75, cz, 1.1, [{"text": " "}], f"mj_deco,mj_vitrine_t_{family}"),
            f"scoreboard players set #gd_vu_{family} mj_n -1",
        ]
    return out


def clicks(NS):
    """(tag of what is clicked, what the player runs)."""
    return [
        line
        for family in shown()
        for line in (
            (f"mj_guide_{family}", f"function {NS}:guide/page_{family}"),
            (f"mj_case_{family}", f"function {NS}:guide/clic_{family}"),
        )
    ]


def write(kit, small):
    """Returns what the lobby does each second."""
    NS, SNBT = kit.NS, kit.SNBT
    ST = f"{NS}:guides"
    F = lambda name, *lines: kit.W(kit.fn / f"guide/{name}.mcfunction", "\n".join(lines) + "\n")
    call = lambda name: f"function {NS}:guide/{name}"
    near = lambda at: f"positioned {at[0]} {G + 1} {at[1]} if entity @a[distance=..{NEAR}]"
    compact = lambda what: json.dumps(what, ensure_ascii=False, separators=(",", ":"))
    of = {family: [g for g in GAMES if g["family"] == family] for family in shown()}
    F(
        "donnees",  # once, when the data pack is loaded
        *[
            f"data modify storage {ST} {family} set value "
            + compact(
                [
                    {"m": g["icon"], "t": small(g["name"]), "c": g["hexa"], "n": NUMBER[g["id"]], "f": family}
                    for g in games
                ]
            )
            for family, games in of.items()
        ],
        *(f"scoreboard players set #gd_{family} mj_n 0" for family in of),
    )
    F(
        "seconde",
        "scoreboard players add #gd_t mj_n 1",
        f"execute if score #gd_t mj_n matches {TURNS}.. run {call('tourne')}",
        # counted from the arenas that are awake, and once more when the last one falls asleep
        "execute if score #eveillees mj_n matches 1.. run scoreboard players set #gd_compte mj_n 1",
        f"execute if score #gd_compte mj_n matches 1 run {call('compte')}",
        *[
            f"execute unless score #gd_n_{family} mj_n = #gd_vu_{family} mj_n run {call(f'dit_{family}')}"
            for family in of
        ],
    )
    F(
        "tourne",
        "scoreboard players set #gd_t mj_n 0",
        *[f"execute {near(GUIDES[family][1])} run {call(f'suivant_{family}')}" for family in of],
    )
    F(
        "compte",
        "execute unless score #eveillees mj_n matches 1.. run scoreboard players set #gd_compte mj_n 0",
        *(f"scoreboard players set #gd_n_{family} mj_n 0" for family in of),
        f"data modify storage {NS}:hud t.jeux set value []",  # the bar of what is played
        "scoreboard players add #gd_tour mj_n 1",
        f"data modify storage {ST} d set from storage {veille.STORE} debout",
        call("debout"),
    )
    F(
        "debout",
        f"execute unless data storage {ST} d[0] run return 0",
        f"{call('arene')} with storage {ST} d[0]",
        f"data remove storage {ST} d[0]",
        call("debout"),
    )
    F("arene", f"$function {NS}:guide/ajoute with storage {NS}:menu ar.$(i)")
    F(
        "ajoute",
        "$scoreboard players operation #gd_n_$(f) mj_n += #$(i) mj_n",
        # once for each game, whatever its rooms and its maps: its title, and its name in the bar
        f"$execute unless score #$(a)_hub mj_n = #gd_tour mj_n run function {NS}:accueil/jeu_$(a)",
    )
    for family, games in of.items():
        title = f"@e[type=text_display,tag=mj_guide_t_{family},limit=1]"
        color = FAMILIES[family][2]
        says = lambda *parts: f"data modify entity {title} text set value " + SNBT(["", *parts])
        call_to = {"text": small("clique pour ses jeux"), "color": color, "bold": True}
        here = {"score": {"name": f"#gd_n_{family}", "objective": "mj_n"}, "color": "white", "bold": True}
        F(
            f"dit_{family}",
            f"execute unless entity {title} run return 0",
            f"scoreboard players operation #gd_vu_{family} mj_n = #gd_n_{family} mj_n",
            f"execute if score #gd_n_{family} mj_n matches 0 run return run {says(call_to)}",
            says({"text": "● ", "color": "green"}, here, {"text": " " + small("en jeu") + "\n", "color": "gray"}, call_to),
        )
        F(f"page_{family}", f"scoreboard players set #mn_v mj_n {catalogue.first_page(family)}", f"function {NS}:menu/page")
        F(
            f"suivant_{family}",
            f"scoreboard players add #gd_{family} mj_n 1",
            f"execute if score #gd_{family} mj_n matches {len(games)}.. run scoreboard players set #gd_{family} mj_n 0",
            f"execute store result storage {ST} q.k int 1 run scoreboard players get #gd_{family} mj_n",
            f'data modify storage {ST} q.f set value "{family}"',
            f"{call('montre_k')} with storage {ST} q",
            f"execute at @e[type=interaction,tag=mj_case_{family},limit=1] run particle minecraft:cherry_leaves ~ ~2.6 ~ 0.4 0.1 0.4 0 2",
        )
        F(
            f"clic_{family}",
            f"execute store result storage {ST} q.k int 1 run scoreboard players get #gd_{family} mj_n",
            f'data modify storage {ST} q.f set value "{family}"',
            f"{call('clic_k')} with storage {ST} q",
        )
    F("montre_k", f"$function {NS}:guide/montre with storage {ST} $(f)[$(k)]")
    F(
        "montre",
        '$data modify entity @e[type=item_display,tag=mj_vitrine_$(f),limit=1] item set value {id:"minecraft:$(m)",count:1}',
        '$data modify entity @e[type=text_display,tag=mj_vitrine_t_$(f),limit=1] text set value {text:"$(t)",color:"$(c)",bold:true}',
    )
    F("clic_k", f"$function {NS}:guide/ouvre with storage {ST} $(f)[$(k)]")
    F(
        "ouvre",  # the window at the gate of that game, wherever its gate is
        f"$data modify storage {NS}:menu e set from storage {NS}:menu jeux[$(n)]",
        f"function {NS}:menu/rouvre with storage {NS}:menu e",
    )
    return dict(second=[call("seconde")], load=[call("donnees")])


assert set(GUIDES) == set(FAMILIES) == set(GLASS), "a family of games has a guide"
assert all("$" not in soft(g["name"]) for g in GAMES)
