"""The impostor: the rules, as functions of the data pack.

A crew on a flying ship (navire.py), each with a list of tasks (besognes.py); one of them only pretends, breaks things
(sabotages.py) and puts the others out one by one. Who finds a body, or rings the bell, calls everybody around the
table: they talk, vote, and the one they chose leaves for the moon. The dead go on with their tasks, unseen.

The number of a player, from 1 to 12, is the one of their colour: their seat, their team, their place in the vote.
"""

import math
from types import SimpleNamespace

from jeux.imposteur import annonces, besognes, epreuves, guet, mobilier, navire, sabotages
from jeux.imposteur.besognes import WORK
from jeux.imposteur.navire import CABINS, CELL, COLOURS, CRYSTALS, PASSAGES, SCREENS, TABLE, UNDER, USE, Y
from moteur.commun import GR
from outils.dessin.maisons import OPEN
from outils.pleins import WHOLE
from outils.regles.efface import gone
from rendu.hud import pill, raw, row, seg

PLAYERS, MOST = 4, 12  # below, a visit where one learns the tasks
TWO = 8  # players, from which there are two impostors
PLAY, TALK, VOTE, VERDICT, EXILE = 1, 2, 3, 4, 5
LAST = {TALK: 75, VOTE: 30, VERDICT: 6, EXILE: 9}  # seconds
LIMIT, VISIT = 15 * 60, 600  # seconds of game without the meetings, of a visit
FIRST, AGAIN = 20, 25  # seconds before the first blow, between two of them
REACH, STEP = 13, 0.25  # a blow: steps from the eyes, and their length
BLANK, KIMONO = 90, 100
ROSE, GREY, YELLOW, RED, BLUE, GREEN = "#ff9ecf", "gray", "#ffd65c", "#ff7a7a", "#7fc8ff", "#9be37a"
MARKS = (
    "vivant", "imposteur", "fantome", "regarde", "classe", "moi", "la", "non", "pret", "fen", "victime", "revient",
)  # fmt: skip
# The colour of a team is the one of its list on the right of the screen: no two of them share it
TEAMS = (
    "red", "blue", "dark_green", "yellow", "light_purple", "gold", "dark_purple", "white", "dark_gray", "dark_aqua",
    "green", "dark_red",
)  # fmt: skip
WALK, FLY = 60, 60  # ticks, for who leaves


def when(i):
    """What makes the bar change: a visit; then an alert, and the states of a meeting."""
    states = (("Débat ", TALK), ("Vote ", VOTE), ("Verdict ", VERDICT), ("Exil ", EXILE))
    return (
        f"if score #{i}_seul mj_n matches 1",
        [
            *(
                (f"{words} ".replace("œ", "oe"), f"if score #{i}_{key} mj_n matches 1")
                for key, words in sabotages.CRISES.items()
            ),
            *((name, f"if score #{i}_e mj_n matches {k}") for name, k in states),
        ],
    )


def yaw(dx, dz):
    return round(math.degrees(math.atan2(-dx, dz)))


def boxes():
    """name -> x, z, up, width, height: what one can click."""
    size = {
        "tir": (0, 2.6, 3), "kimonos": (0, 1.5, 2.2), "camera": (0, 1.3, 2.4), "ordures": (0, 1.1, 2.4), "ordures_2": (0, 1.1, 2.4),
        "reglage_vent": (0, 1.6, 3.2), "reglage_tonnerre": (0, 1.6, 3.2), "barre": (0, 1.5, 2.8), "etoiles": (0, 1.2, 2.2),
    }  # fmt: skip
    out = {name: (x, z, *size.get(name, (0, 1.12, 2.2))) for name, (x, z, *_) in USE.items()}
    out |= {f"cristal_{k}": (x, z, 0, 1.4, 2.4) for k, (x, z) in enumerate(CRYSTALS, 1)}
    out["cloche"] = (*TABLE, 0.95, 6.6, 1.9)
    for k, room in enumerate(guet.BEHIND, 1):
        x, z, *_ = SCREENS[room]
        out[f"passage_{k}"] = (x, z, 0, 2.4, 2.8)
        cabin, cell = next((q, rooms.index(room)) for q, rooms in enumerate(PASSAGES) if room in rooms)
        dx, dz, *_ = CELL[cell]
        out[f"passage_{guet.WAY_OUT + k}"] = (
            CABINS[cabin][0] + dx,
            CABINS[cabin][1] + dz,
            UNDER - Y,
            1.9,
            2.6,
        )
    return out


def second_line(g, kit):
    """The second line of the screen: (condition, pills), the last one that applies wins."""
    i, col = g["id"], g["pill"][1]
    visit, states = when(i)
    lives = pill("coeur", *kit.left("#ff8a8a", " en vie"))
    # the tasks of everybody: a drawn gauge, chosen by the rules
    work = pill("masque", raw("$(g)", "white") | {"font": annonces.FONT})
    meet = lambda name: pill("sablier", seg(name, GR), *kit.time)
    free = pill("oeil", seg("Visite libre ", col), raw(f"$({i})", "white"), seg(f"/{PLAYERS}", GR))
    return [
        ("", row(lives, work, kit.live)),
        *((f"execute {c} run ", row(lives, meet(name))) for name, c in states),
        (f"execute {visit} run ", row(free, kit.live)),
    ]


def rules(g, kit):
    """Writes the functions; returns the lines to run every tick, every second and at load."""
    i, NS, SC, SNBT, bar, leave = g["id"], kit.NS, kit.SC, kit.SNBT, kit.bar, kit.leave
    ST, DIM, cx = f"{NS}:imposteur", f"{NS}:arenes", g["x"]
    here = f"@a[tag=mj_{i}]"
    playing = f"@a[tag=mj_vivant_{i}]"  # the dead too, until they leave
    inside = f"tag=mj_{i},scores={{mj_lieu={kit.number}}}"
    one = lambda *tags: (
        "@a[" + ",".join("tag=" + ("!" if t[0] == "!" else "") + "mj_im_" + t.lstrip("!") for t in tags) + "]"
    )
    alive, killer, good = one("vivant"), one("vivant", "imposteur"), one("vivant", "!imposteur")
    n = lambda k: f"#{i}_{k} mj_n"
    call = lambda name: f"function {NS}:{i}/{name}"
    F = lambda name, *lines: kit.W(kit.fn / f"{i}/{name}.mcfunction", "\n".join(lines) + "\n")
    at = lambda sel, name: f"execute as {sel} at @s run {call(name)}"
    state = lambda k: f"if score {n('e')} matches {k}"
    visit, game = f"if score {n('seul')} matches 1", f"if score {n('seul')} matches 0"
    me = {"selector": "@s", "color": "white"}
    say = lambda text, col=GREY: {"text": text, "color": col}
    held = lambda path, **more: {"storage": ST, "nbt": path, **more}
    number = lambda who, objective="mj_n", col=YELLOW: {
        "score": {"name": who.split()[0], "objective": objective},
        "color": col,
        "bold": True,
    }
    small_ = lambda text: text if isinstance(text, (dict, list)) else {"text": text, "color": "white"}

    def title(sel, big, small, col=ROSE, stay=50):
        return [
            f"title {sel} times 5 {stay} 10",
            f"title {sel} subtitle " + SNBT(small_(small)),
            f"title {sel} title " + SNBT({"text": SC(big), "color": col, "bold": True}),
        ]

    def banner(sel, name, small, stay=60):
        """A drawn title (annonces.py)."""
        return [
            f"title {sel} times 4 {stay} 10",
            f"title {sel} subtitle " + SNBT(small_(small)),
            f"title {sel} title " + SNBT(annonces.show(name)),
        ]

    sound = lambda sel, what, vol=1, pitch=1: (
        f"execute as {sel} at @s run playsound {what} master @s ~ ~ ~ {vol} {pitch}"
    )
    mine = lambda what, vol=1, pitch=1: f"playsound {what} master @s ~ ~ ~ {vol} {pitch}"
    near = lambda what, vol=1, pitch=1: f"playsound {what} master {here} ~ ~ ~ {vol} {pitch}"
    tell = lambda sel, *parts: f"tellraw {sel} " + SNBT(["", {"text": "◆ ", "color": ROSE}, *parts])
    at_block = lambda x, z, up=0: f"{cx + x + 0.5:.3f} {Y + 1 + up:g} {z + 0.5:.3f}"
    robe = lambda slot: (
        f"paper[dyed_color=$(c),max_stack_size=1,"
        f'item_model="minecraft:leather_{dict(chest="chestplate", legs="leggings", feet="boots")[slot]}",'
        f'equippable={{slot:"{slot}",asset_id:"{NS}:ninja",swappable:false,equip_sound:"minecraft:intentionally_empty"}},'
        'custom_data={im:"habit"},enchantments={binding_curse:1},enchantment_glint_override=false,'
        "tooltip_display={hide_tooltip:true}]"
    )
    hood = (
        f'paper[item_model="{NS}:im/capuche",dyed_color=$(c),max_stack_size=1,custom_data={{im:"habit"}},'
        "enchantments={binding_curse:1},enchantment_glint_override=false,tooltip_display={hide_tooltip:true}]"
    )

    def body(pose, tags):
        """What summons a character in the clothes of the player $(k), of the colour $(c)."""
        cloth = ",".join(
            f'{slot}:{{id:"minecraft:paper",count:1,components:{{"minecraft:dyed_color":$(c),"minecraft:equippable":'
            f'{{slot:"{slot}",asset_id:"{NS}:ninja"}}}}}}'
            for slot in ("chest", "legs", "feet")
        )
        return (
            f'$summon mannequin ~ ~ ~ {{Tags:[mj_im_ent,mj_im_jeu,{tags},mj_im_neuf],pose:"{pose}",immovable:1b,Invulnerable:1b,'
            f"Silent:1b,hide_description:1b,equipment:{{{cloth},"
            f'head:{{id:"minecraft:paper",count:1,components:{{"minecraft:dyed_color":$(c),"minecraft:item_model":"{NS}:im/capuche"}}}}}}}}'
        )

    flag = lambda **flags: {
        "condition": "minecraft:entity_properties",
        "entity": "this",
        "predicate": flags,
    }
    c = SimpleNamespace(
        i=i, NS=NS, SC=SC, SNBT=SNBT, bar=bar, ST=ST, DIM=DIM, cx=cx, F=F, call=call, at=at, n=n, one=one, state=state,
        visit=visit, game=game, say=say, number=number, title=title, banner=banner, sound=sound, mine=mine, near=near,
        tell=tell, at_block=at_block, body=body, here=here, playing=playing, alive=alive, good=good, killer=killer,
        spot=lambda place, up=0: at_block(*besognes.SPOTS[place][:2], up),
        middle=lambda room: at_block(*(sum(navire.ROOMS[room][k::2][:2]) // 2 for k in (0, 1)), 1),
        rgb=lambda col: str([round(int(col[k : k + 2], 16) / 255, 2) for k in (1, 3, 5)]),
        yaw=yaw, pitch=lambda dx, dy, dz: round(-math.degrees(math.atan2(dy, math.hypot(dx, dz)))), gone=gone,
        keys=lambda **keys: flag(type_specific={"type": "minecraft:player", "input": keys}), data=kit.data,
        look_up=call("couleur"), load=[], furniture=[], PLAY=PLAY, ROSE=ROSE, GREY=GREY, YELLOW=YELLOW, RED=RED, BLUE=BLUE,
        GREEN=GREEN,
    )  # fmt: skip

    names = sorted({b.split("[")[0] for b in kit.map.values()})
    solid = lambda b: b in kit.FULL or b in WHOLE or "leaves" in b or "glass" in b or b == "barrier"
    stops = {b for b in names if solid(b) and not (b + "[").startswith(OPEN)} | set(sabotages.DOOR)
    kit.data(
        "tags/block/mur_navire.json", {"values": [f"minecraft:{b}" for b in sorted(stops)]}
    )  # it stops a blow
    kit.data(
        "enchantment/ombre.json",
        {
            "description": {"text": "Ombre"},
            "supported_items": "minecraft:stick",
            "weight": 1,
            "max_level": 1,
            "min_cost": {"base": 1, "per_level_above_first": 1},
            "max_cost": {"base": 1, "per_level_above_first": 1},
            "anvil_cost": 1,
            "slots": ["hand"],
            "effects": {
                "minecraft:post_piercing_attack": [
                    {"effect": {"type": "minecraft:run_function", "function": f"{NS}:{i}/frappe"}}
                ]
            },
        },
    )
    scores = besognes.write(c) + guet.write(c, g)
    broken = sabotages.write(c, g)
    close = f"execute as {one('fen')} run {call('ferme')}"
    every = range(1, MOST + 1)

    # ------------------------------------------------------------------ the furniture
    def furnish():
        place = lambda x, z, up: f"{cx + x + 0.5:.3f} {Y + up:g} {z + 0.5:.3f}"
        for name, x, z, up, turn, size, tags, _, tilt in navire.layout():
            seat = next((int(t.rsplit("_", 1)[1]) for t in tags if t.startswith("mj_im_coussin_")), 1)
            more = "teleport_duration:20," if {"mj_im_grue", "mj_im_perle"} & set(tags) else ""
            colour = COLOURS[seat - 1][2] if name in mobilier.DYED else None
            yield (
                f"execute in {DIM} run summon item_display {place(x, z, up)} "
                + mobilier.nbt(name, ("mj_im_ent", "mj_im_decor", *tags), turn, 0, size, tilt, more, colour)
            )
        yield (
            f"execute in {DIM} run summon item_display {at_block(*navire.MAT)} "
            + mobilier.nbt("halo", ("mj_im_ent", "mj_im_decor", "mj_im_halo"), more="view_range:0f,")
        )
        for _ in range(besognes.TARGETS):
            yield (
                f"execute in {DIM} run summon item_display {at_block(besognes.SKY['x1'], besognes.SKY['z1'], 4)} "
                + mobilier.nbt(
                    "yokai", ("mj_im_ent", "mj_im_decor", "mj_im_cible"), size=1.9, more="view_range:3f,"
                )
            )
        yield f"execute as @e[tag=mj_im_cible] run {call('cible_neuve')}"
        for name, (x, z, up, w, h) in boxes().items():
            yield (
                f"execute in {DIM} run summon interaction {at_block(x, z, up)} "
                f"{{Tags:[mj_im_ent,mj_im_decor,mj_im_i,mj_im_s_{name}],width:{w}f,height:{h}f,response:1b}}"
            )
        yield from c.furniture

    F(
        "meubles",
        gone("@e[tag=mj_im_ent]"),
        *(call(f"rouvre_{room}") for room in dict.fromkeys(room for *_, room in g["doors"])),
        *furnish(),
        f"scoreboard players set {n('meuble')} 1",
    )

    # ------------------------------------------------------------------ before the game
    F(
        "attente",  # every tick, until the game starts
        f"execute as {here} at @s as @e[type=interaction,tag=mj_im_s_kimonos,distance=..6] if data entity @s interaction run {call('clics')}",
        f"execute as @a[tag=mj_{i},scores={{mj_im_choix=1..}}] at @s run {call('choix')}",
    )
    F(
        "attente_sec",
        f"execute unless entity {here} run return run {call('demeuble')}",
        f"scoreboard players enable {here} mj_im_choix",
        f"execute if score {n('meuble')} matches 1 run return 0",
        f"scoreboard players remove {n('meuble')} 1",  # two seconds, for the ship to be there
        f"execute if score {n('meuble')} matches ..-3 run {call('meubles')}",
    )
    F(
        "clic_kimonos",
        f"execute if score {n('p')} matches 2 run return run " + bar(say("On se change avant la partie.")),
        f'function {NS}:menu {{menu:"mj_im_kimonos"}}',
    )
    F(
        "enfile",  # #o: a colour, before the game
        f"execute if score {n('p')} matches 2 run return 0",
        f"scoreboard players remove #o mj_n {KIMONO}",
        "tag @s add mj_im_moi",
        "scoreboard players set #a mj_n 0",
        f"execute as @a[tag=mj_{i},tag=!mj_im_moi] if score @s mj_im_veut = #o mj_n run scoreboard players set #a mj_n 1",
        "tag @s remove mj_im_moi",
        "execute if score #a mj_n matches 1 run return run "
        + bar(say("Quelqu'un porte déjà ce kimono", RED)),
        "scoreboard players operation @s mj_im_veut = #o mj_n",
        "scoreboard players operation @s mj_im_id = #o mj_n",
        call("habille"),
        mine("item.armor.equip_leather", 1, 1.1),
    )

    # ------------------------------------------------------------------ the lists, at the right of the screen
    # Everybody in a team of that colour sees one, in any game: only while it is used
    F(
        "montre_liste",
        *[
            f"execute if score @s mj_im_id matches {k} run scoreboard objectives setdisplay sidebar.team.{col} mj_im_l{k}"
            for k, col in enumerate(TEAMS, 1)
        ],
    )
    F("cache_listes", *[f"scoreboard objectives setdisplay sidebar.team.{col}" for col in TEAMS])

    # ------------------------------------------------------------------ start
    counts = (
        "t", "seul", "e", "c", "gong", "jeu", "total", "faits", "deux", "commune", "ex", *broken, *(f"b{k}" for k in range(5)),
    )  # fmt: skip
    F(
        "pret",
        *[f"scoreboard players set {n(k)} 0" for k in dict.fromkeys(counts)],
        f"schedule clear {NS}:{i}/sortie",
        gone("@e[tag=mj_im_jeu]"),
        *[f"scoreboard players reset * mj_im_l{k}" for k in every],
        call("cache_listes"),
        f"data modify storage {NS}:hud t.g set from storage {ST} avancees[0]",
    )
    F(
        "depart",
        call("pret"),
        *[f"tag {playing} remove mj_im_{k}" for k in (*MARKS, *besognes.TAGS)],
        at(playing, "vide"),
    )
    F(
        "vide",  # nothing of the game in the hands, nor on the back
        'clear @s stick[custom_data~{im:"objet"}]',
        'clear @s *[custom_data~{im:"habit"}]',
    )
    F(
        "tirage",
        f"execute store result score #n mj_n if entity {playing}",
        f"data modify storage {ST} noms set value [{','.join(['"-"'] * MOST)}]",
        f"execute unless score {n('meuble')} matches 1 run {call('meubles')}",
        f"execute store result score {n('commune')} run random value 1..2",
        f"execute if score #n mj_n matches ..{PLAYERS - 1} run scoreboard players set {n('seul')} 1",
        f"scoreboard players set {playing} mj_im_id 0",
        f"execute as @a[tag=mj_vivant_{i},sort=random] run {call('numero')}",
        f"execute as {playing} run {call('entre')}",
        f"scoreboard players set {n('e')} {PLAY}",
        f"execute {visit} run return run {call('visites')}",
        call("designe"),
        f"execute if score #n mj_n matches {TWO}.. run {call('designe')}",
        f"execute if score #n mj_n matches {TWO}.. run scoreboard players set {n('deux')} 1",
        at(killer, "outils"),
        f"execute as {killer} run {call('liste')}",
        *[
            line
            for two, words in (
                (0, "un imposteur se cache parmi vous"),
                (1, "deux imposteurs se cachent parmi vous"),
            )
            for line in (
                f"execute if score {n('deux')} matches {two} run {part}"
                for part in banner(good, "innocent", words, 80)
            )
        ],
        *banner(killer, "imposteur", "élimine-les sans te faire voir", 80),
        sound(good, f"{NS}:kami.im_innocent", 0.8),
        sound(killer, f"{NS}:kami.im_imposteur", 0.9),
        f"scoreboard players set {killer} mj_im_cd {20 * FIRST}",
        f"scoreboard players set {n('sab')} {20 * sabotages.CALM}",
        f"scoreboard players set {n('gong')} {20 * sabotages.CALM}",
        tell(
            good,
            say("Tes tâches sont écrites à droite de l'écran, et ta carte est dans ta main. ", "white"),
            say(
                "Un corps ? Clique dessus. Un doute ? Sonne la cloche du banquet, une seule fois par partie."
            ),
        ),
        f"execute if score {n('deux')} matches 1 run "
        + tell(killer, say("Les imposteurs : ", RED), {"selector": killer, "color": "white"}),
        tell(
            killer,
            say("Clic gauche avec ta lame (première case) pour éliminer. ", "white"),
            say(
                "Deuxième case : saboter. Les paravents dorés cachent des passages que toi seul peux prendre."
            ),
        ),
        call("compte"),
    )
    F(
        "designe",  # not twice the same player before the others had their turn
        f"execute unless entity {one('vivant', '!deja', '!imposteur')} run tag {alive} remove mj_im_deja",
        f"execute as @a[tag=mj_im_vivant,tag=!mj_im_deja,tag=!mj_im_imposteur,sort=random,limit=1] run {call('est_imposteur')}",
    )
    F("est_imposteur", "tag @s add mj_im_imposteur", "tag @s add mj_im_deja")
    F(
        "numero",  # the colour they chose, or else the first one that nobody chose
        "scoreboard players set #a mj_n 0",
        "scoreboard players operation #o mj_n = @s mj_im_veut",
        f"execute as {playing} if score @s mj_im_id = #o mj_n run scoreboard players set #a mj_n 1",
        f"execute if score #o mj_n matches 1..{MOST} if score #a mj_n matches 0 run return run scoreboard players operation @s mj_im_id = #o mj_n",
        *[
            f"execute if score @s mj_im_id matches 0 unless entity @a[tag=mj_vivant_{i},scores={{mj_im_id={k}}}] "
            f"unless entity @a[tag=mj_vivant_{i},scores={{mj_im_id=0,mj_im_veut={k}}}] run scoreboard players set @s mj_im_id {k}"
            for k in every
        ],
        *[
            f"execute if score @s mj_im_id matches 0 unless entity @a[tag=mj_vivant_{i},scores={{mj_im_id={k}}}] run scoreboard players set @s mj_im_id {k}"
            for k in every
        ],
    )
    own = ("cd", "appel", "b", "saut", "dest", "vue", "meurt", "vise", "voix", "fait")
    F(
        "entre",
        *[f"scoreboard players set @s mj_im_{k} 0" for k in own],
        "scoreboard players set @s mj_im_choix 0",
        "scoreboard players enable @s mj_im_choix",
        "tag @s add mj_im_vivant",
        "effect give @s resistance infinite 4 true",
        call("vide"),
        # the name of the player, read on their own head
        "item replace entity @s weapon.offhand with player_head",
        'item modify entity @s weapon.offhand {function:"minecraft:fill_player_head",entity:"this"}',
        call("couleur"),
        f"{call('inscrit')} with storage {ST} a",
        "item replace entity @s weapon.offhand with air",
        call("habille"),
        call("outils"),
        call("taches"),
        call("montre_liste"),
        call("figurine"),
        call("a_table"),
    )
    F(
        "inscrit",
        f'$data modify storage {ST} noms[$(i)] set from entity @s equipment.offhand.components."minecraft:profile".name',
        "$team join mj_im_$(k) @s",
        "tag @s add mj_im_equipe",
    )
    F(
        "couleur",  # a.k: their number, a.i: from 0, a.c: the colour, a.h: written
        f"execute store result storage {ST} a.k int 1 run scoreboard players get @s mj_im_id",
        "scoreboard players operation #i mj_n = @s mj_im_id",
        "scoreboard players remove #i mj_n 1",
        f"execute store result storage {ST} a.i int 1 run scoreboard players get #i mj_n",
        f"{call('teinte')} with storage {ST} a",
    )
    F(
        "teinte",
        f"$data modify storage {ST} a.c set from storage {ST} couleurs[$(i)]",
        f"$data modify storage {ST} a.h set from storage {ST} teintes[$(i)]",
    )
    F("habille", call("couleur"), f"{call('kimono')} with storage {ST} a")
    F(
        "kimono",
        f"$item replace entity @s armor.head with {hood}",
        *[f"$item replace entity @s armor.{slot} with {robe(slot)}" for slot in ("chest", "legs", "feet")],
    )
    F(
        "a_table",
        *[
            f"execute if score @s mj_im_id matches {k} in {DIM} run tp @s {x} {y} {z} {turn} 0"
            for k, (x, y, z, turn) in enumerate(g["seats"], 1)
        ],
    )
    F(
        "visites",
        *title(alive, "visite libre", "découvre le navire et ses tâches"),
        tell(
            alive,
            say(f"La partie commence dès que vous êtes {PLAYERS}. ", "white"),
            say("En attendant, entraîne-toi aux tâches, et cherche où mènent les paravents dorés."),
        ),
        call("compte"),
    )
    # Somebody enters while the game is on
    F(
        "arrive",
        f"execute if score {n('t')} matches ..4 run return run {call('rejoint')}",  # the draw is still to come
        f"execute {visit} run return run {call('rejoint')}",
        "tag @s add mj_im_regarde",
        *title("@s", "tu regardes", "vole où tu veux, et ne dis rien aux joueurs"),
        call("esprit_libre"),
    )
    F(
        "esprit_libre",
        "gamemode spectator @s",
        "scoreboard players set @s mj_tenu 0",
        f"function {NS}:spectre/aide",
    )
    F(
        "rejoint",
        f"tag @s add mj_vivant_{i}",
        f"execute if score {n('t')} matches ..4 run return 0",
        f"execute store result score #n mj_n if entity {playing}",
        f"execute if score #n mj_n matches {PLAYERS}.. run return run {call('reprise')}",
        "scoreboard players set @s mj_im_id 0",
        call("numero"),
        call("entre"),
        *title("@s", "visite libre", f"la partie commence à {PLAYERS} joueurs"),
    )
    F("reprise", tell(here, me, say(" arrive : la partie commence !")), call("depart"))

    # ------------------------------------------------------------------ what one holds
    tool = lambda model, name, kind, col, does, more: (
        f'stick[item_model="{model}",max_stack_size=1,custom_name={{text:"{name}",color:"{col}",italic:false}},'
        f'lore=[{{text:"{does}",color:"gray",italic:false}}],custom_data={{im:"objet",outil:"{kind}"}},{more}]'
    )
    PRESS = 'consumable={consume_seconds:100000f,animation:"none",has_consume_particles:false}'
    chart = tool(f"{NS}:carte", "Carte du navire", "carte", YELLOW, "Clic droit : où aller", PRESS)
    F(
        "outils",  # the others see an empty hand (ombres.py)
        'clear @s stick[custom_data~{im:"objet"}]',
        f"execute unless entity @s[tag=mj_im_vivant,tag=mj_im_imposteur] run return run item replace entity @s hotbar.0 with {chart}",
        "item replace entity @s hotbar.0 with "
        + tool(
            f"{NS}:lame_ombre",
            "Lame d'ombre",
            "lame",
            RED,
            "Clic gauche, de près : éliminer. Toi seul la vois",
            "piercing_weapon={deals_knockback:false,dismounts:false},"
            f'enchantments={{"{NS}:ombre":1}},enchantment_glint_override=false,'
            "tooltip_display={hidden_components:[enchantments,piercing_weapon]}",
        ),
        "item replace entity @s hotbar.1 with "
        + tool(f"{NS}:esprit", "Saboter", "masque", RED, "Clic droit : choisir un sabotage", PRESS),
        f"item replace entity @s hotbar.2 with {chart}",
    )
    F(
        "clics",  # as something one clicked
        "scoreboard players set #droit mj_n 1",
        "tag @a remove mj_im_moi",
        "execute on target run tag @s add mj_im_moi",
        "data remove entity @s interaction",
        call("trie"),
        "tag @a remove mj_im_moi",
    )
    F(
        "coups",  # or hit; a blade has other things to do
        "scoreboard players set #droit mj_n 0",
        "tag @a remove mj_im_moi",
        "execute on attacker run tag @s[tag=!mj_im_imposteur] add mj_im_moi",
        "data remove entity @s attack",
        call("trie"),
        "tag @a remove mj_im_moi",
    )
    living = ("corps", "cloche", "camera", "lumieres", "appel", "main_1", "main_2", "code_1", "code_2")
    what = {"corps": "signale", "cloche": "cloche"} | {f"cristal_{k}": "cristal" for k in range(1, 5)}
    what |= {name: "paravent" for name in boxes() if name.startswith("passage_")}
    F(
        "trie",
        f"execute if entity @s[tag=mj_im_s_kimonos] as {one('moi')} at @s run return run {call('clic_kimonos')}",
        f"execute unless score {n('p')} matches 2 run return 0",
        f"execute unless {state(PLAY)[3:]} run return 0",
        f"execute unless entity {one('moi', 'vivant')} unless entity {one('moi', 'fantome')} run return 0",
        *[
            f"execute if entity @s[tag=mj_im_s_{name}] run scoreboard players set #o mj_n {name.rsplit('_', 1)[1]}"
            for name in what
            if "_" in name
        ],
        *[
            f"execute if entity @s[tag=mj_im_s_{name}] as {one('moi', *(['vivant'] if name in living or 'passage' in name else []))} "
            f"at @s run return run {call(what.get(name, f'clic_{name}'))}"
            for name in ("corps", *boxes())
            if name != "kimonos"
        ],
    )

    # ------------------------------------------------------------------ the blade
    met = lambda who, run: (
        f"execute positioned ~-.8 ~-.8 ~-.8 as {who[:-1]},dx=0,dy=0,dz=0]"
        f" positioned ~.6 ~.6 ~.6 if entity @s[dx=0,dy=0,dz=0] run {run}"
    )
    F(
        "frappe",  # a left click with the blade
        f"execute unless score {n('p')} matches 2 run return 0",
        f"execute unless {state(PLAY)[3:]} run return 0",
        "execute unless entity @s[tag=mj_im_vivant,tag=mj_im_imposteur] run return 0",
        "execute if score @s mj_im_cd matches 1.. run return 0",
        "tag @a remove mj_im_moi",
        "tag @s add mj_im_moi",
        "scoreboard players set #pas mj_n 0",
        f"execute anchored eyes positioned ^ ^ ^ run {call('lame')}",
        "tag @s remove mj_im_moi",
    )
    F(
        "lame",
        "scoreboard players add #pas mj_n 1",
        met(
            "@a[tag=mj_im_vivant,tag=!mj_im_moi,tag=!mj_im_imposteur,gamemode=adventure]",
            f"return run {call('tue')}",
        ),
        met("@e[type=mannequin,tag=mj_im_double]", f"return run {call('tue_double')}"),
        f"execute if block ~ ~ ~ #{NS}:mur_navire run return 0",
        f"execute if score #pas mj_n matches ..{REACH} positioned ^ ^ ^{STEP} run return run {call('lame')}",
    )
    F(
        "tue_double",  # they were looking through a mirror
        "scoreboard players operation #k mj_n = @s mj_im_id",
        f"execute as @a[tag=mj_im_vivant,scores={{mj_im_vue=1..}}] if score @s mj_im_id = #k mj_n run {call('surpris')}",
    )
    F(
        "surpris",
        "execute if entity @s[tag=mj_im_imposteur] run return 0",
        call("rentre"),
        call("tue"),
    )
    F(
        "tue",  # as who was hit
        "execute unless entity @s[tag=mj_im_vivant,tag=!mj_im_imposteur] run return 0",
        f"scoreboard players set {one('moi')} mj_im_cd {20 * AGAIN}",
        f"execute at @s run {call('corps')}",
        f"execute at @s run tp {one('moi')} ~ ~ ~",  # the shadow leaps where the other one stood
        f"execute if entity @s[tag=mj_im_fen] run {call('ferme')}",
        "scoreboard players set @s mj_im_meurt 1",
        call("fantome"),
        call("juge"),
    )
    F(
        "corps",
        call("couleur"),
        f"{call('tombe')} with storage {ST} a",
        "tp @e[tag=mj_im_neuf,type=mannequin,limit=1] ~ ~ ~ ~ 0",
        "data modify entity @e[tag=mj_im_neuf,type=mannequin,limit=1] profile.id set from entity @s UUID",
        "scoreboard players operation @e[tag=mj_im_neuf] mj_im_id = @s mj_im_id",
        "tag @e[tag=mj_im_neuf] remove mj_im_neuf",
        "particle dust{color:[0.7,0.05,0.1],scale:1.2} ~ ~1 ~ 0.3 0.4 0.3 0 25",
        f"playsound {NS}:kami.im_coup master @s ~ ~ ~ 1 1",
        # heard from very near only
        f"playsound {NS}:kami.im_coup master @a[tag=mj_{i},distance=0.01..9] ~ ~ ~ 0.5 1",
    )
    F(
        "tombe",
        body("sleeping", "mj_im_corps,mj_im_present"),
        "summon interaction ~ ~ ~ {Tags:[mj_im_ent,mj_im_jeu,mj_im_corps,mj_im_i,mj_im_s_corps,mj_im_neuf],width:2.2f,height:1f,response:1b}",
    )
    F(
        "fantome",  # nobody sees them, they see everybody, and their tasks still count
        "tag @s remove mj_im_vivant",
        "tag @s add mj_im_fantome",
        call("eteint_figurine"),
        call("vide"),
        "scoreboard players set @s mj_im_tache 0",
        "scoreboard players set @s mj_im_saut 0",
        "effect give @s invisibility infinite 0 true",
        "effect clear @s darkness",
        f"execute unless {state(EXILE)[3:]} run ride @s dismount",
        call("outils"),
        f"execute if entity @s[tag=mj_im_imposteur] run return run {call('esprit_libre')}",
        "execute if entity @s["
        + ",".join(f"tag=!mj_im_t{k}" for k in range(1, len(WORK) + 1))
        + f"] run {call('esprit_libre')}",
    )
    F(
        "meurt",  # what they see of the blow
        *[
            f"execute if score @s mj_im_meurt matches {1 + 4 * k} run title @s title "
            + SNBT(annonces.show(f"coup_{k}"))
            for k in range(annonces.FALL)
        ],
        "execute if score @s mj_im_meurt matches 1 run title @s times 0 12 6",
        'execute if score @s mj_im_meurt matches 1 run title @s subtitle ""',
        "scoreboard players add @s mj_im_meurt 1",
        f"execute if score @s mj_im_meurt matches ..{4 * annonces.FALL + 8} run return 0",
        "scoreboard players set @s mj_im_meurt 0",
        *title("@s", "éliminé !", "finis tes tâches : elles comptent toujours", RED, 60),
    )

    # ------------------------------------------------------------------ meetings
    F(
        "signale",  # as who found somebody
        "execute if score #droit mj_n matches 0 if entity @s[tag=mj_im_imposteur] run return 0",
        "tag @a remove mj_im_victime",
        "execute store result score #k mj_n run scoreboard players get @e[type=interaction,tag=mj_im_s_corps,sort=nearest,limit=1] mj_im_id",
        f"execute as {playing} if score @s mj_im_id = #k mj_n run tag @s add mj_im_victime",
        f'data modify storage {ST} lieu set value "un couloir"',
        *[
            f'execute if entity @s[x={x1},y={Y},z={z1},dx={x2 - x1},dy=6,dz={z2 - z1}] run data modify storage {ST} lieu set value "{name}"'
            for name, x1, z1, x2, z2 in g["rooms"].values()
        ],
        tell(
            here,
            me,
            say(" a trouvé le corps de "),
            {"selector": one("victime"), "color": RED},
            say(" ("),
            held("lieu", interpret=True, color="white"),
            say(")"),
        ),
        *banner(here, "corps", ["", me, say(" a trouvé un corps", "white")], 60),
        sound(here, f"{NS}:kami.im_corps", 0.9),
        call("reunion"),
    )
    F(
        "cloche",
        f"execute {visit} run return run " + bar(say(f"La cloche sert à partir de {PLAYERS} joueurs")),
        "scoreboard players operation #v mj_n = " + n("gong"),
        "scoreboard players add #v mj_n 19",
        "scoreboard players operation #v mj_n /= #20 mj_n",
        f"execute if score {n('gong')} matches 1.. run return run "
        + bar(say("La cloche vibre encore : "), number("#v"), say(" s")),
        f"execute if score {n('crise')} matches 1.. run return run "
        + bar(say("Sauvez d'abord le navire !", RED)),
        "execute if score @s mj_im_appel matches 1.. run return run "
        + bar(say("Tu as déjà sonné la cloche", RED)),
        "scoreboard players set @s mj_im_appel 1",
        tell(here, me, say(" sonne la cloche du banquet.")),
        *banner(here, "reunion", ["", me, say(" a sonné la cloche", "white")], 60),
        sound(here, f"{NS}:kami.im_gong", 0.9),
        call("reunion"),
    )
    F(
        "reunion",
        close,
        f"execute as @a[tag=mj_vivant_{i},scores={{mj_im_vue=1..}}] at @s run {call('rentre')}",
        call("calme"),
        gone("@e[tag=mj_im_corps]"),
        f"scoreboard players set {playing} mj_im_tache 0",
        f"scoreboard players set {playing} mj_im_saut 0",
        f"scoreboard players set {n('e')} {TALK}",
        f"scoreboard players set {n('c')} {20 * LAST[TALK]}",
        "tag @a remove mj_im_pret",
        f"scoreboard players set {playing} mj_im_vise 0",
        f'{call("noms")} {{v:"always"}}',
        call("sieges"),
        f"execute as {alive} run {call('assied')}",
        tell(
            here,
            say("Parlez ! ", "white"),
            say("Qui était où ? Un clic droit avec l'éventail quand tu es prêt à voter."),
        ),
    )
    F("noms", *[f"$team modify mj_im_{k} nametagVisibility $(v)" for k in every])
    F(
        "assied",
        'clear @s stick[custom_data~{im:"objet"}]',
        "ride @s dismount",
        "item replace entity @s hotbar.0 with "
        + tool(
            f"{NS}:im/conseil",
            "Éventail du conseil",
            "conseil",
            YELLOW,
            "Clic droit : prêt à voter, puis voter",
            PRESS,
        ),
        call("a_table"),
    )
    seat = lambda places, k, more="": (
        f"execute if entity @a[tag=mj_im_vivant,scores={{mj_im_id={k}}}] in {DIM} run "
        f"summon item_display {places[k - 1][0]} {places[k - 1][1]} {places[k - 1][2]} "
        f"{{Tags:[mj_im_ent,mj_im_jeu,mj_im_conseil,mj_im_siege_{k}],Rotation:[{places[k - 1][3]}f,0f]}}"
    )
    F(
        "sieges",
        *[seat(g["seats"], k) for k in every],
        *[
            f"execute if entity @a[tag=mj_im_vivant,scores={{mj_im_id={k}}}] in {DIM} run "
            f"summon text_display {x} {y + 2.15:g} {z} {{Tags:[mj_im_ent,mj_im_jeu,mj_im_conseil,mj_im_voix,mj_im_voix_{k}],"
            f'billboard:"vertical",background:0,shadow:1b,brightness:{{sky:15,block:15}},text:""}}'
            for k, (x, y, z, _) in enumerate(g["seats"], 1)
        ],
        *[f"scoreboard players set @e[tag=mj_im_voix_{k}] mj_im_id {k}" for k in every],
    )
    F(
        "monte",  # again and again: a player gets up when they crouch
        "execute on vehicle run return 0",
        *[
            f"execute if score @s mj_im_id matches {k} run ride @s mount @e[tag=mj_im_siege_{k},limit=1]"
            for k in every
        ],
    )
    F(
        "conseil",  # the click with the fan
        f"execute {state(TALK)} run return run {call('pret_a_voter')}",
        f"execute {state(VOTE)} run {call('regard')}",
    )
    F(
        "pret_a_voter",
        "execute if entity @s[tag=mj_im_pret] run return 0",
        "tag @s add mj_im_pret",
        f'{call("signe")} {{t:"✔ prêt",h:"{YELLOW}"}}',
        f"execute store result score #a mj_n if entity {one('vivant', 'pret')}",
        f"execute store result score #b mj_n if entity {alive}",
        tell(
            here, me, say(" est prêt à voter ("), number("#a"), say("/"), number("#b", col="white"), say(")")
        ),
        "scoreboard players operation #a mj_n += #a mj_n",
        f"execute if score #a mj_n > #b mj_n run {call('presse')}",
    )
    F("presse", f"execute if score {n('c')} matches 61.. run scoreboard players set {n('c')} 60")
    F(
        "signe",  # a word over their head
        "scoreboard players operation #o2 mj_n = @s mj_im_id",
        '$execute as @e[tag=mj_im_voix] if score @s mj_im_id = #o2 mj_n run data modify entity @s text set value {text:"$(t)",color:"$(h)"}',
    )
    F(
        "regard",  # who is looked at across the table; nobody: the list opens
        "tag @s add mj_im_moi",
        "scoreboard players set #pas mj_n 0",
        "scoreboard players set #o mj_n 0",
        f"execute anchored eyes positioned ^ ^ ^1 run {call('avise')}",
        "tag @s remove mj_im_moi",
        f"execute if score #o mj_n matches 0 run return run {call('urne')}",
        call("vote"),
    )
    F(
        "avise",
        "scoreboard players add #pas mj_n 1",
        "execute positioned ~ ~-1 ~ as @p[tag=mj_im_vivant,tag=!mj_im_moi,distance=..1]"
        " run return run scoreboard players operation #o mj_n = @s mj_im_id",
        f"execute if score #pas mj_n matches ..32 positioned ^ ^ ^.5 run {call('avise')}",
    )
    F(
        "urne",
        f"data modify storage {ST} m set value {{"
        + ",".join(f'j{k}:"-",e{k}:"ninja_0"' for k in every)
        + "}",
        "tag @s add mj_im_non",
        *[
            f"execute if entity @a[tag=mj_vivant_{i},tag=!mj_im_non,scores={{mj_im_id={k}}}] run "
            f"data modify storage {ST} m.j{k} set from storage {ST} noms[{k - 1}]"
            for k in every
        ],
        *[
            f'execute if entity @a[tag=mj_im_vivant,scores={{mj_im_id={k}}}] run data modify storage {ST} m.e{k} set value "ninja_{k}"'
            for k in every
        ],
        "tag @s remove mj_im_non",
        "tag @s add mj_im_fen",
        f"{call('ouvre_urne')} with storage {ST} m",
    )
    F(
        "ouvre_urne",
        "$zmenu open mj_im_vote @s false " + " ".join(f"j{k}:$(j{k}) e{k}:$(e{k})" for k in every),
    )
    F(
        "vote",  # #o: the number of a player, or nobody
        f"execute unless {state(VOTE)[3:]} run return 0",
        "execute unless entity @s[tag=mj_im_vivant] run return 0",
        "tag @s remove mj_im_fen",
        "execute if score #o mj_n = @s mj_im_vise run return 0",
        "execute if score #o mj_n = @s mj_im_id run return 0",
        "tag @a remove mj_im_la",
        f"execute as {alive} if score @s mj_im_id = #o mj_n run tag @s add mj_im_la",
        f"execute unless score #o mj_n matches {BLANK} unless entity {one('la')} run return 0",
        "execute if score @s mj_im_vise matches 0 run " + tell(here, me, say(" a voté.")),
        "scoreboard players operation @s mj_im_vise = #o mj_n",  # they can still change their mind
        f"execute if entity {one('la')} run "
        + bar(say("Tu votes contre "), {"selector": one("la"), "color": RED}),
        f"execute if score #o mj_n matches {BLANK} run " + bar(say("Tu votes blanc", "white")),
        f'{call("signe")} {{t:"✔ a voté",h:"{GREEN}"}}',
        sound(here, f"{NS}:kami.im_vote", 0.7),
        f"execute unless entity @a[tag=mj_im_vivant,scores={{mj_im_vise=0}}] run {call('presse')}",
    )
    F(
        "depouille",  # voices of each player, the most in #max, how many have it in #ex, blank ones in #bl
        f"scoreboard players set {alive} mj_im_voix 0",
        "scoreboard players set #max mj_n 0",
        f"data modify storage {ST} v set value {{"
        + ",".join(f'k{k}:[{{text:"",bold:1b}}]' for k in every)
        + "}",
        f"execute as {alive} run {call('voix')}",
        f"scoreboard players operation #max mj_n > {alive} mj_im_voix",
        "scoreboard players set #ex mj_n 0",
        f"execute as {alive} if score @s mj_im_voix = #max mj_n run scoreboard players add #ex mj_n 1",
        f"execute store result score #bl mj_n if entity @a[tag=mj_im_vivant,scores={{mj_im_vise={BLANK}}}]",
        *[
            f"execute as @e[tag=mj_im_voix_{k},limit=1] run data modify entity @s text set from storage {ST} v.k{k}"
            for k in every
        ],
    )
    F(
        "voix",  # as each one: who they chose is only told now
        "execute if score @s mj_im_vise matches 0 run return run " + tell(here, me, say(" n'a pas voté.")),
        f"execute if score @s mj_im_vise matches {BLANK} run return run "
        + tell(here, me, say(" a voté blanc.")),
        "scoreboard players operation #o2 mj_n = @s mj_im_vise",
        "tag @a remove mj_im_la",
        f"execute as {alive} if score @s mj_im_id = #o2 mj_n run tag @s add mj_im_la",
        f"scoreboard players add {one('la')} mj_im_voix 1",
        tell(here, me, say(" a voté contre "), {"selector": one("la"), "color": RED}),
        call("couleur"),
        f"execute store result storage {ST} a.v int 1 run scoreboard players get @s mj_im_vise",
        f"{call('pastille')} with storage {ST} a",
    )
    F("pastille", f'$data modify storage {ST} v.k$(v) append value {{text:"⏺ ",color:"$(h)"}}')
    F(
        f"fin_{TALK}",
        f"scoreboard players set {n('e')} {VOTE}",
        f"scoreboard players set {n('c')} {20 * LAST[VOTE]}",
        *title(alive, "votez !", "regarde un joueur et fais un clic droit", RED, 50),
        tell(
            alive,
            say("Qui est l'imposteur ? ", "white"),
            say("Regarde un joueur et clique, ou clique dans le vide pour ouvrir la liste."),
        ),
        *[f'data modify entity @e[tag=mj_im_voix_{k},limit=1] text set value ""' for k in every],
        sound(here, "block.note_block.bell", 1, 0.8),
    )
    F(
        f"fin_{VOTE}",
        close,
        f"scoreboard players set {n('e')} {VERDICT}",
        f"scoreboard players set {n('c')} {20 * LAST[VERDICT]}",
        f"scoreboard players set {n('ex')} 0",
        call("depouille"),
        sound(here, "block.bell.use", 1, 0.8),
        f"execute if score #max mj_n matches 0 run return run {call('personne')}",
        f"execute if score #ex mj_n matches 2.. run return run {call('personne')}",
        f"execute if score #bl mj_n >= #max mj_n run return run {call('personne')}",
        f"execute as {alive} if score @s mj_im_voix = #max mj_n run {call('choisi')}",
    )
    F(
        "personne",
        *title(here, "personne", "le conseil n'a exilé personne", GREY, 80),
        tell(here, say("Pas de majorité : personne n'est exilé.", "white")),
    )
    F(
        "choisi",
        f"scoreboard players operation {n('ex')} = @s mj_im_id",
        *title(here, "exil", ["", me, say(" quitte le navire", "white")], RED, 80),
        tell(here, me, say(" est exilé.", RED)),
    )
    F(
        f"fin_{VERDICT}",
        f"execute if score {n('ex')} matches 0 run return run {call('reprend')}",
        f"execute as {alive} if score @s mj_im_id = {n('ex')} run {call('exil')}",
        f"execute unless {state(EXILE)[3:]} run {call('reprend')}",  # they left in the meantime
    )

    # ------------------------------------------------------------------ who leaves for the moon
    F(
        "exil",  # as who is sent away
        f"scoreboard players set {n('e')} {EXILE}",
        f"scoreboard players set {n('c')} {20 * LAST[EXILE]}",
        f"execute as {alive} run ride @s dismount",
        gone("@e[tag=mj_im_conseil]"),
        *[seat(g["stands"], k) for k in every],
        f"execute as {alive} run {call('au_balcon')}",
        f'{call("noms")} {{v:"never"}}',
        call("couleur"),
        f"execute in {DIM} positioned {at_block(0, 45)} run {call('condamne')} with storage {ST} a",
        "data modify entity @e[tag=mj_im_exile,limit=1] profile.id set from entity @s UUID",
        "tag @e[tag=mj_im_neuf] remove mj_im_neuf",
        "tag @a remove mj_im_la",
        "tag @s add mj_im_la",
        "scoreboard players set #a mj_n 0",
        "execute if entity @s[tag=mj_im_imposteur] run scoreboard players set #a mj_n 1",
        f"scoreboard players operation {n('ex')} = #a mj_n",  # from now on: was it one of them?
        f"execute if score {n('deux')} matches 1 run scoreboard players add {n('ex')} 2",
        call("fantome"),
        f"execute store result score {n('reste')} if entity {killer}",
        f"title {here} times 0 40 10",
        sound(here, f"{NS}:kami.im_gong", 0.5, 0.8),
    )
    F("condamne", body("standing", "mj_im_exile"))
    F(
        "au_balcon",
        *[
            f"execute if score @s mj_im_id matches {k} in {DIM} run tp @s {x} {y} {z} {turn} -8"
            for k, (x, y, z, turn) in enumerate(g["stands"], 1)
        ],
    )
    start = 20 * LAST[EXILE] - 1
    edge = start - WALK
    who = "@e[tag=mj_im_exile,limit=1]"
    F(
        "exil_tic",
        f"execute if score {n('c')} matches {edge + 1}..{start} as {who} at @s run tp @s ~ ~ ~{9.4 / WALK:.3f} 0 0",
        f"scoreboard players operation #v mj_n = {n('c')}",
        "scoreboard players operation #v mj_n %= #8 mj_n",
        f"execute if score {n('c')} matches {edge + 1}..{start} if score #v mj_n matches 0 at {who} run "
        + near("block.wood.step", 1.2, 0.9),
        f"execute if score {n('c')} matches {edge} run " + sound(here, f"{NS}:kami.im_exil", 0.9),
        f"execute if score {n('c')} matches {edge - FLY}..{edge} as {who} at @s run tp @s ~ ~{14 / FLY:.3f} ~{29 / FLY:.3f} ~14 ~",
        f"execute if score {n('c')} matches {edge - FLY}..{edge} at {who} run particle cherry_leaves ~ ~ ~ 0.3 0.3 0.3 0 2 force",
        f"execute if score {n('c')} matches {edge - FLY} at {who} run particle firework ~ ~ ~ 0 0 0 0.3 60 force",
        f"execute if score {n('c')} matches {edge - FLY} run {gone(who)}",
        f"execute if score {n('c')} matches {edge - 60}..{edge} if score #v mj_n matches 0..7 run {call('exil_dit')}",
        f"execute if score {n('c')} matches {edge - 64} run {call('exil_reste')}",
    )
    said = {
        0: " n'était pas l'imposteur.",
        1: " était l'imposteur.",
        2: " n'était pas un imposteur.",
        3: " était un imposteur.",
    }
    F(
        "exil_dit",  # letter after letter
        f"scoreboard players set #p mj_n {edge}",
        f"scoreboard players operation #p mj_n -= {n('c')}",
        *[f"execute if score {n('ex')} matches {k} run {call(f'exil_dit_{k}')}" for k in said],
    )
    for k, words in said.items():
        F(
            f"exil_dit_{k}",
            *[
                f"execute if score #p mj_n matches {2 * q} run title {here} subtitle "
                + SNBT(["", {"selector": one("la"), "color": "white"}, say(words[: q + 1], "white")])
                for q in range(1, len(words), 2)
            ],
            f'execute if score #p mj_n matches ..{2 * len(words)} run title {here} title " "',
            f"execute if score #p mj_n matches {2 * len(words)} run title {here} subtitle "
            + SNBT(["", {"selector": one("la"), "color": "white"}, say(words, GREEN if k % 2 else RED)]),
            f"execute if score #p mj_n matches {2 * len(words)} run title {here} times 0 90 10",
            f'execute if score #p mj_n matches {2 * len(words)} run title {here} title " "',
        )
    F(
        "exil_reste",
        *[
            f"execute if score {n('reste')} matches {k} as {here} run " + bar(say(words, "white"))
            for k, words in (
                (0, "Il ne reste aucun imposteur."),
                (1, "Il reste un imposteur."),
                (2, "Il reste deux imposteurs."),
            )
        ],
        *[
            f"execute if score {n('ex')} matches {k} run "
            + tell(here, {"selector": one("la"), "color": "white"}, say(words, GREEN if k % 2 else RED))
            for k, words in said.items()
        ],
    )
    F(f"fin_{EXILE}", call("reprend"))
    F(
        "reprend",  # back to the tasks
        "scoreboard players set #fini mj_n 0",
        call("juge"),
        "execute if score #fini mj_n matches 1 run return 0",
        call("leve"),
        f"execute as {playing} unless entity @s[gamemode=spectator] run {call('a_table')}",
        f"scoreboard players set {n('e')} {PLAY}",
        f"scoreboard players set {killer} mj_im_cd {20 * FIRST}",
        f"scoreboard players set {n('sab')} {20 * sabotages.CALM}",
        f"scoreboard players set {n('gong')} {20 * sabotages.CALM}",
        at(playing, "outils"),
        tell(here, say("Le conseil est terminé, retournez à vos tâches.", "white")),
    )
    F(
        "leve",
        f"execute as {playing} run ride @s dismount",
        gone("@e[tag=mj_im_conseil]"),
        gone("@e[tag=mj_im_exile]"),
        f'{call("noms")} {{v:"never"}}',
        'clear @a stick[custom_data~{outil:"conseil"}]',
        f"scoreboard players set {playing} mj_im_b 1",
    )

    # ------------------------------------------------------------------ the end
    F(
        "juge",
        f"execute unless score {n('p')} matches 2 run return 0",
        f"execute {visit} run return 0",
        f"execute store result score #a mj_n if entity {killer}",
        f"execute store result score #b mj_n if entity {good}",
        "execute if score #a mj_n matches 0 if score #b mj_n matches 0 run return 0",  # nobody is left
        f"execute if score #a mj_n matches 0 run return run {call('gagne_bons')}",
        f"execute if score #a mj_n >= #b mj_n run return run {call('gagne_ombre')}",
        f"execute if score {n('total')} matches 1.. if score {n('faits')} >= {n('total')} run return run {call('gagne_taches')}",
        f"execute if score {n('jeu')} matches {20 * LIMIT}.. run return run {call('gagne_temps')}",
    )
    crew, shadow = f"@a[tag=mj_{i},tag=!mj_im_imposteur]", f"@a[tag=mj_{i},tag=mj_im_imposteur]"
    for name, words, win in (
        ("gagne_bons", "l'imposteur a quitté le navire", "!"),
        ("gagne_taches", "toutes les tâches sont faites", "!"),
        ("gagne_ombre", "plus personne pour arrêter l'imposteur", ""),
        ("gagne_temps", "la nuit est tombée sur le navire", ""),
        ("gagne_crise", "personne n'a sauvé le navire", ""),
    ):
        F(
            name,
            *banner(crew, "victoire" if win else "defaite", words, 110),
            *banner(shadow, "defaite" if win else "victoire", words, 110),
            sound(crew if win else shadow, "ui.toast.challenge_complete", 0.6, 1.2),
            sound(shadow if win else crew, f"{NS}:kami.im_imposteur", 0.6, 0.8),
            f"execute store result score {playing} mj_place if entity {playing}",
            f"scoreboard players set @a[tag=mj_vivant_{i},tag={win}mj_im_imposteur] mj_place 1",
            f"tag {playing} add mj_im_classe",
            call("fin"),
        )
    F(
        "fin",
        "scoreboard players set #fini mj_n 1",
        f"function {NS}:phase/{i}_3",
        f"execute {game} if entity {one('imposteur')} run "
        + tell(here, say("L'imposteur : "), {"selector": one("imposteur"), "color": RED}),
        f"scoreboard players set {n('e')} 0",
        close,
        f"execute as @a[tag=mj_vivant_{i},scores={{mj_im_vue=1..}}] at @s run {call('rentre')}",
        call("calme"),
        call("leve"),
        gone("@e[tag=mj_im_corps]"),
        at(playing, "vide"),
        f"effect clear {playing} invisibility",
        f"scoreboard players set {playing} mj_im_tache 0",
        *[f"scoreboard players reset * mj_im_l{k}" for k in every],
        call("cache_listes"),
        f"tellraw {here} " + SNBT({"text": "Partie finie, retour au hub dans 8 secondes.", "color": GREY}),
        f"schedule function {NS}:{i}/sortie 160t",
    )
    F(
        "sortie",
        f"execute as {here} at @s run {leave}",
        call("demeuble"),
    )
    F(
        "demeuble",  # an empty ship costs nothing
        f"execute if score {n('meuble')} matches 0 run return 0",
        gone("@e[tag=mj_im_ent]"),
        call("cache_listes"),
        f"scoreboard players set {n('meuble')} 0",
    )

    # ------------------------------------------------------------------ every tick
    F(
        "choix",  # a square of one of our windows
        "scoreboard players operation #o mj_n = @s mj_im_choix",
        "scoreboard players set @s mj_im_choix 0",
        "scoreboard players enable @s mj_im_choix",
        f"execute if score #o mj_n matches {KIMONO + 1}..{KIMONO + MOST} run return run {call('enfile')}",
        f"execute unless score {n('p')} matches 2 run return 0",
        f"execute if score #o mj_n matches 1..{BLANK} run return run {call('vote')}",
        f"execute if score #o mj_n matches 201..{epreuves.DOOR + len(navire.ROOMS)} run return run {call('sabotage')}",
        f"execute if score #o mj_n matches {epreuves.CLICK}..{epreuves.CLICK + 20} {state(PLAY)} run {call('case')}",
    )
    holds = lambda kind: (
        f'execute if items entity @s weapon.mainhand stick[custom_data~{{outil:"{kind}"}}] run return run '
    )
    F(
        "bouton",  # one action each time the button goes down
        "execute unless score @s mj_to_use matches 1 run return run scoreboard players set @s mj_im_b 0",
        "scoreboard players set @s mj_to_use 0",
        "execute if score @s mj_im_b matches 1 run return 0",
        "scoreboard players set @s mj_im_b 1",
        holds("conseil") + call("conseil"),
        f"execute unless {state(PLAY)[3:]} run return 0",
        holds("carte") + call("carte"),
        holds("masque") + call("sabote"),
    )
    F(
        "partie",
        f"scoreboard players add {n('t')} 1",
        f"execute if score {n('t')} matches 2.. as @a[{inside},tag=!mj_vivant_{i},tag=!mj_im_regarde] at @s run {call('arrive')}",
        f"execute if score {n('t')} matches 5 run {call('tirage')}",
        f"execute {state(0)} run return 0",
        f"execute as @a[tag=mj_vivant_{i},gamemode=adventure] at @s run {call('bouton')}",
        f"execute as @a[tag=mj_vivant_{i},scores={{mj_im_choix=1..}}] at @s run {call('choix')}",
        f"execute as @a[tag=mj_vivant_{i},scores={{mj_im_meurt=1..}}] run {call('meurt')}",
        f"execute {state(PLAY)} run return run {call('joue')}",
        f"scoreboard players remove {n('c')} 1",
        f"execute as {playing} run {call('monte')}",
        f"execute {state(EXILE)} run {call('exil_tic')}",
        f"execute if score {n('c')} matches 1.. run return 0",
        *[f"execute {state(k)} run return run {call(f'fin_{k}')}" for k in LAST],
    )
    # who touches what is found around the players: reading every box of the ship each tick would be long
    around = f"execute as @a[tag=mj_vivant_{i},gamemode=adventure] at @s as @e[type=interaction,tag=mj_im_i,distance=..7] if data entity @s"
    F(
        "joue",
        f"scoreboard players add {n('jeu')} 1",
        f"execute {visit} if score {n('jeu')} matches {20 * VISIT}.. run return run {call('fin')}",
        "scoreboard players remove @a[tag=mj_im_vivant,scores={mj_im_cd=1..}] mj_im_cd 1",
        f"scoreboard players remove @a[tag=mj_vivant_{i},scores={{mj_im_fio=2..}}] mj_im_fio 1",
        f"execute as @a[tag=mj_vivant_{i},scores={{mj_im_fio=1}}] at @s run {call('reagit')}",
        *[
            f"execute if score {n(k)} matches 1.. run scoreboard players remove {n(k)} 1"
            for k in ("sab", "gong")
        ],
        f"execute if score {n('crise')} matches 1.. run {call('crise_tic')}",
        f"execute unless {state(PLAY)[3:]} run return 0",
        f"{around} interaction run {call('clics')}",
        f"{around} attack run {call('coups')}",
        f"execute unless {state(PLAY)[3:]} run return 0",  # somebody called everybody
        f"execute in {DIM} positioned {c.spot('examen')} as @a[tag=mj_im_t{besognes.NUMBER['examen']},scores={{mj_im_tache=0}},distance=..1.1] at @s run {call('examen')}",
        f"execute as @a[tag=mj_vivant_{i},scores={{mj_im_tache=1..}}] at @s run {call('agit')}",
        f"execute as @a[tag=mj_vivant_{i},scores={{mj_im_vue=1..}}] at @s run {call('regarde')}",
        f"execute as @a[tag=mj_vivant_{i},scores={{mj_im_saut=1..}}] at @s run {call('traverse')}",
        f"execute as @e[type=item_display,tag=mj_im_ouvert] run {call('referme')}",
        call("juge"),
    )

    # ------------------------------------------------------------------ once a second
    F(
        "role",  # over the hotbar
        "execute if score @s mj_retour matches 1.. run return 0",  # the way out is counting down
        f"execute if score @s mj_im_vue matches 1.. run return run {call('aide_miroir')}",
        "execute if score @s mj_im_tache matches 1.. run return 0",
        "execute if entity @s[gamemode=spectator] run return 0",
        f"execute if score {n('crise')} matches 1.. run return run {call('alerte')}",
        f"execute {game} if entity @s[tag=mj_im_vivant,tag=mj_im_imposteur] run return run {call('role_ombre')}",
        "execute if score @s mj_im_fio matches 21.. run " + bar(say("L'eau de la source réagit...", BLUE)),
    )
    F(
        "role_ombre",
        "scoreboard players operation #v mj_n = @s mj_im_cd",
        "scoreboard players add #v mj_n 19",
        "scoreboard players operation #v mj_n /= #20 mj_n",
        f"scoreboard players operation #w mj_n = {n('sab')}",
        "scoreboard players add #w mj_n 19",
        "scoreboard players operation #w mj_n /= #20 mj_n",
        *[
            f"execute if score #v mj_n matches {a} if score #w mj_n matches {b} run "
            + bar(
                {"text": "◆ ", "color": RED},
                {"text": SC("imposteur"), "color": RED, "bold": True},
                say("   lame "),
                say("prête", GREEN) if a == "0" else number("#v"),
                *([] if a == "0" else [say(" s")]),
                say("   sabotage "),
                say("prêt", GREEN) if b == "0" else number("#w"),
                *([] if b == "0" else [say(" s")]),
            )
            for a in ("0", "1..")
            for b in ("0", "1..")
        ],
    )
    turn = [[0, 0, round(math.sin(a), 4), round(math.cos(a), 4)] for a in (0, math.pi / 3, 2 * math.pi / 3)]
    F(
        "decor",  # what moves in the ship
        f"scoreboard players add {n('tour')} 1",
        f"execute if score {n('tour')} matches 3.. run scoreboard players set {n('tour')} 0",
        *[
            f"execute if score {n('tour')} matches {k} as @e[tag=mj_im_tourne] run data merge entity @s "
            f"{{start_interpolation:0,interpolation_duration:20,transformation:{{left_rotation:[{','.join(f'{v}f' for v in q)}]}}}}"
            for k, q in enumerate(turn)
        ],
        "execute as @e[tag=mj_im_grue] at @s run tp @s ^ ^ ^0.7 ~34 ~",
        "execute as @e[tag=mj_im_perle] at @s run tp @s ~ ~ ~ ~40 ~",
        f"execute in {DIM} positioned {c.spot('tir')} if entity @a[tag=mj_{i},distance=..24] as @e[tag=mj_im_cible] at @s run {call('cible_vole')}",
        f"execute as @e[tag=mj_im_pilote] run {call('pilote_vide')}",
        f"execute unless entity @a[tag=mj_vivant_{i},scores={{mj_im_tache={besognes.EXAM}}}] run data modify entity @e[tag=mj_im_halo,limit=1] view_range set value 0f",
        f"execute in {DIM} positioned {at_block(*navire.MAP)} if entity @a[tag=mj_{i},distance=..9] run {call('plan')}",
        f"execute in {DIM} positioned {at_block(-3, 0)} if entity @a[tag=mj_im_vivant,x={cx - 60},dx=120,y={UNDER - 1},dy=6,z=-10,dz=20] run {call('autour')}",
    )
    F(
        "horloge",
        f"effect give {playing} saturation 2 0 true",
        # the time left, for the bar: of an alert, of the meeting, or of the game
        f"scoreboard players operation #m mj_n = {n('c')}",
        f"execute {state(PLAY)} run scoreboard players set #m mj_n {20 * LIMIT}",
        f"execute {state(PLAY)} {visit} run scoreboard players set #m mj_n {20 * VISIT}",
        f"execute {state(PLAY)} run scoreboard players operation #m mj_n -= {n('jeu')}",
        f"execute if score {n('crise')} matches 1.. run scoreboard players operation #m mj_n = {n('crise')}",
        "scoreboard players add #m mj_n 19",
        "scoreboard players operation #m mj_n /= #20 mj_n",
        "scoreboard players operation #s mj_n = #m mj_n",
        "scoreboard players operation #m mj_n /= #60 mj_n",
        "scoreboard players operation #s mj_n %= #60 mj_n",
        call("decor"),
        f"execute unless {state(PLAY)[3:]} run return 0",
        call("compte"),
        call("eclats"),
        call("eclats_pannes"),
        f"execute if score {n('portes')} matches 1.. run {call('portes_tic')}",
        f"execute as {playing} run {call('role')}",
    )
    F("oublie", *[f"tag @s remove mj_im_{k}" for k in (*MARKS, *besognes.TAGS)])  # out of the game
    F(
        "sort",  # back in the lobby
        f"execute if entity @s[tag=mj_im_vivant] run {call('eteint_figurine')}",
        "scoreboard players operation #k mj_n = @s mj_im_id",
        f"execute if score @s mj_im_vue matches 1.. as @e[type=mannequin,tag=mj_im_double] if score @s mj_im_id = #k mj_n run {gone('@s')}",
        call("oublie"),
        "tag @s remove mj_pv_attend",
        *[f"scoreboard players set @s mj_im_{k} 0" for k in ("vue", "tache", "saut", "meurt", "fio")],
        "ride @s dismount",
        "execute if entity @s[tag=mj_im_equipe] run team leave @s",
        "tag @s remove mj_im_equipe",
        *[f"effect clear @s {k}" for k in ("resistance", "darkness", "invisibility")],
        call("vide"),
    )
    return dict(
        tick=[
            f"execute if score {n('p')} matches 2 run {call('partie')}",
            f"execute if score {n('p')} matches 0..1 if entity {here} run {call('attente')}",
        ],
        second=[
            f"execute if score {n('p')} matches 2 run {call('horloge')}",
            f"execute if score {n('p')} matches 0..1 run {call('attente_sec')}",
        ],
        load=[
            *(f"scoreboard players set #{k} mj_n {k}" for k in (8, 20, 60, 100)),
            f"scoreboard players set {n('meuble')} 0",
            f"data modify storage {ST} couleurs set value [{','.join(str(col) for *_, col in COLOURS)}]",
            f"data modify storage {ST} teintes set value [{','.join(f'"#{col:06x}"' for *_, col in COLOURS)}]",
            *(
                f"scoreboard objectives add mj_im_{k} dummy"
                for k in dict.fromkeys((*scores, *own, "id", "veut"))
            ),
            "scoreboard objectives add mj_im_choix trigger",
            "team remove mj_palais",
            *(
                line
                for k, col in enumerate(TEAMS, 1)
                for line in (
                    f"team add mj_im_{k}",
                    f"team modify mj_im_{k} color {col}",
                    f"team modify mj_im_{k} nametagVisibility never",  # a name would be read through the walls
                    f"team modify mj_im_{k} collisionRule never",
                    f"team modify mj_im_{k} seeFriendlyInvisibles false",  # nobody sees the dead
                    f"scoreboard objectives add mj_im_l{k} dummy",
                    f"scoreboard objectives modify mj_im_l{k} numberformat blank",
                )
            ),
            call("cache_listes"),
            *c.load,
        ],
        windows=lambda frame: epreuves.windows(frame, g["hexa"], "masque"),
    )


def profile(g, kit):
    """What the profile of a player keeps of a game that ends (lobby/profil.py)."""
    return [kit.most("mj_im_fait")]
