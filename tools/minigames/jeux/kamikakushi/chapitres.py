"""Kamikakushi, chapters 3 to 6. The places are in bourg.py, the first two chapters in kamikakushi.py.

 13 the village: a bowl too many on every table    17 the tree: seven lanterns, in the order of the years
 14 the telephone, and the lights to put out       18 the lantern without a name
 15 the house of the doctor: two wings, two halves 19 the way back, with something behind
 16 the dark room                                  20 the train: three doors, a desk      21 the last ride

Three rules, one for each place: those who walk at night take whoever is outside or has a light; the patient
takes who looks at her; under the tree it is the dark that takes, and a light that saves.
Nobody is kept in chapters 4 and 6: who is caught wakes up a little further back.
"""

import math
from types import SimpleNamespace

from jeux.kamikakushi.bourg import BACK, FENCE, FRONT, HOMES, SPLIT, TREE, UP, WIDE
from jeux.kamikakushi.enigmes import MISSING
from jeux.kamikakushi.foret import FL, RIDE, TZ
from outils.dessin.maisons import Y
from outils.dessin.pagoda import NEXT

TRADES = [h[3] for h in HOMES]
FAMILY = (2, 5)  # how many on a photo
CALLS = ((1, 3), (2, 4), (4, 5))  # from n players: lights to put out
WARNED, STRIDE = 240, 0.2  # ticks between the bell and those who walk; their pace
SEEN = 12  # every four ticks: 2 outside, 1 behind a window with a light
SICK = (  # what each picture shows (monstres.py), as the files say it
    "six doigts à une main",
    "un crâne sans orbites",
    "deux cœurs",
    "une clé avalée",
    "le dos noué",
    "des dents de trop",
)
ROUNDS = 3
STARE = 36  # ticks before she comes
NAMES = (  # what each name means, and why it is not hers
    ("Aya", "l'étoffe tissée", "« Personne ne lui a jamais tissé d'étoffe. Elle n'en porte pas le nom. »"),
    ("Yuki", "la neige", "« Elle est venue un soir de lucioles. La neige, elle ne sait pas ce que c'est. »"),
    ("Sumi", "l'encre", "« Elle ne sait pas écrire. Aucune encre n'a jamais parlé d'elle. »"),
    ("Hana", "la fleur", "« Nous avons essayé les noms de fleurs. Elle ne s'est retournée pour aucun. »"),
)
HERS, HIS, THEIRS = "Rentre chez elle.", "Rentre chez lui.", "Rentrent chez eux."
HOME = (HERS, HIS, THEIRS, HERS, HIS, THEIRS, HERS)
CHARGE, NIGHT = 100, 7  # what a lamp holds under the tree; seconds in the dark
HOLD = 1000  # ticks to close the train
PALE, GREY, RED, GOLD, BLUE = "#b9c8e8", "gray", "#ff5a5a", "#ffd65c", "#6fd0ff"
SCORES = (
    *("juste", "vise", "vt", "cg", "cgt", "cs", "tel", "telt", "tk", "cible", "faits", "appels", "noirv"),
    *(f"{what}{k}" for what in ("ph", "bo", "ete") for k in range(1, 8)),
    *("tour4", "ecr", "ecrt", "mal", "cote", "cible4", "rid", "porte", "pa", "pat", "cl16", "clt"),
    *(f"{wing}{k}" for wing in "oe" for k in range(1, 7)),
    *("nom", *(f"{what}{j}" for what in ("el", "tr") for j in (1, 2, 3))),
    *("suite5", "esc", "vent", "choix", "fin_nom", "etape", "rac", "t20", "pf", "bord"),
)


def rules(g, k):
    """Writes the functions; returns what the rest of the story has to know."""
    F, n, call, put, at, also = k.F, k.n, k.call, k.put, k.at, k.also
    alive, free, here, NS, ST, SNBT, cx = k.alive, k.free, k.here, k.NS, k.ST, k.SNBT, g["x"]
    sound, near, tell, title, ours, says, age = k.sound, k.near, k.tell, k.title, k.ours, k.says, k.age
    notice = k.notice
    figure, creature, display, fill, gone = k.figure, k.creature, k.display, k.fill, k.gone
    P = g["bourg"]
    draw = lambda name, a, b: f"execute store result score {n(name)} run random value {a}..{b}"
    if_ = lambda name, value: f"if score {n(name)} matches {value}"
    when = lambda name, value, line: f"execute {if_(name, value)} run {line}"
    add = lambda name, v=1: f"scoreboard players {'add' if v > 0 else 'remove'} {n(name)} {abs(v)}"
    pos = lambda c: " ".join(f"{v:g}" for v in c[:3])
    moi = "@a[tag=mj_km_moi,limit=1]"
    done = "tag @a remove mj_km_moi"
    click = [
        k.clicked,
        "data remove entity @s interaction",
        "execute unless entity @a[tag=mj_km_moi] run return 0",
    ]
    white = lambda text: {"text": text, "color": "white"}
    grey = lambda text: {"text": text, "color": GREY}
    red = lambda text: {"text": text, "color": RED, "bold": True}
    gold = lambda text: {"text": text, "color": GOLD}
    who = {"selector": moi, "color": "white"}
    score = lambda name, col=GOLD: {
        "score": {"name": n(name).split()[0], "objective": "mj_n"},
        "color": col,
        "bold": True,
    }
    tags = lambda *t: ",".join(f'"{x}"' for x in ("mj_km_ent", "mj_km_haut", *t))
    touch = lambda c, w, h, *t: (
        f"summon interaction {pos(c)} {{Tags:[{tags(*t)}],width:{w}f,height:{h}f,response:1b}}"
    )
    marker = lambda c, *t: f"summon marker {pos(c)} {{Tags:[{tags(*t)}]}}"
    stands = lambda c, what: f"execute positioned {pos(c)} run summon item_display ~ ~ ~ {what}"
    thing = lambda c, name, size, yaw, *t, light=0: stands(
        c,
        figure(["mj_km_haut", *t], name, size, yaw, f"brightness:{{sky:0,block:{light}}}," if light else ""),
    )
    named = lambda sel, v: f"scoreboard players set {sel} mj_km_id {v}"
    paper = lambda label, *lines, **more: notice(here, "indice", *lines, label=[{"text": label}], **more)
    page = sound(here, "item.book.page_turn", 1, 0.7)
    bars = lambda name: fill(P["fermetures"][name], "iron_bars")
    unbar = lambda name: fill(P["fermetures"][name], "air")
    F_, R_ = P["fermetures"]["rue"], P["fermetures"]["souche"]
    fenced, roots = "dark_oak_fence", "mangrove_roots"

    def level(x1, z1, x2, z2, y=160, tall=90):
        """What a selector needs to find who stands up there between two corners."""
        return f"x={cx + min(x1, x2)},y={y},z={min(z1, z2)},dx={abs(x2 - x1)},dy={tall},dz={abs(z2 - z1)}"

    def text(c, yaw, content, size=1.0, *t, light=10, more=""):
        return (
            f"summon text_display {pos(c)} {{Tags:[{tags(*t)}],Rotation:[{yaw}f,0f],view_range:0.5f,"
            f"brightness:{{sky:0,block:{light}}},background:0,{more}"
            "transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],"
            f"scale:[{size}f,{size}f,{size}f]}},text:{SNBT(content)}}}"
        )

    def summon_id(line, tag, v):
        """Something that has to be recognised later: its number is in « mj_km_id »."""
        return [
            line,
            named(f"@e[tag={tag},tag=!mj_km_su]", v),
            f"tag @e[tag={tag}] add mj_km_su",
        ]

    hint = lambda *parts: notice(here, "foret", *parts)
    village = level(-90, FRONT + 1, 20, 56)

    # ------------------------------------------------------------------ what is put back
    lights = [c for m in P["maisons"] for c in m["lumieres"]]
    lit = lambda on: [f"setblock {pos(c)} {a if on else b}" for c, a, b in lights]
    lamps = lambda on: [f"setblock {pos(c)} {'lantern' if on else 'air'}" for c in P["rues"]]
    glow = lambda c: (math.floor(c[0]), math.floor(c[1]) + 2, math.floor(c[2]))
    curtain = lambda box: fill(box, "white_wool")
    closes = [
        *lit(True),
        *lamps(True),
        fill(F_, fenced),
        unbar("entree"),
        unbar("ouest"),
        unbar("est"),
        bars("noire"),
        bars("arriere"),
        *map(curtain, P["rideaux"]),
        fill(R_, roots),
        *[f"fill {pos(glow(c))} {pos(glow(c))} air replace light" for c in (*P["lampions"], *P["marches"])],
        *[fill(c, "air replace mangrove_roots") for c in g["rideaux_foret"]],
        *[fill(c, "air replace spruce_log") for c in g["troncs"]],
    ]

    # ------------------------------------------------------------------ 13. a village that is waiting
    F(
        "nom_tirage",  # hers, and the three that each clue crosses out
        draw("nom", 1, len(NAMES)),
        *[
            line
            for j in (1, 2, 3)
            for line in (
                f"scoreboard players operation {n(f'el{j}')} = {n('nom')}",
                add(f"el{j}", j - 1) if j > 1 else "",
                f"scoreboard players operation {n(f'el{j}')} %= #4 mj_n",
                add(f"el{j}"),
            )
            if line
        ],
    )
    for j in (1, 2, 3):
        F(
            f"trace_{j}",
            f"execute {if_(f'tr{j}', 1)} run return 0",
            put(f"tr{j}", 1),
            add("indices"),
            *[
                when(
                    f"el{j}",
                    m,
                    f"execute {if_('indices', v)} run "
                    + paper(f"Indice {v}/{k.CLUES}", {"text": why, "color": "white", "italic": True}),
                )
                for m, (_, _, why) in enumerate(NAMES, 1)
                for v in range(1, k.CLUES + 1)
            ],
            page,
        )
    F(
        "trace",  # as a sheet of paper that somebody picks up
        *click,
        done,
        *[f"execute if score @s mj_km_id matches {j} run {call(f'trace_{j}')}" for j in (1, 2)],
        "kill @e[type=item_display,tag=mj_km_feuille,distance=..2]",
        "kill @s",
    )
    sheet = lambda c, j: [
        f"execute positioned {pos(c)} positioned ~ ~.5 ~ run {display(['mj_km_haut', 'mj_spin', 'mj_km_feuille'], 'lettre', 0.6, 8)}",
        *summon_id(touch(c, 1.2, 1.3, "mj_km_trace"), "mj_km_trace", j),
    ]
    F(
        "repas_tirage",
        draw("juste", 1, len(HOMES)),
        *[
            line
            for h in range(1, len(HOMES) + 1)
            for line in (
                draw(f"ph{h}", *FAMILY),
                f"scoreboard players operation {n(f'bo{h}')} = {n(f'ph{h}')}",
                add(f"bo{h}"),
                when("juste", h, add(f"bo{h}", -1)),
            )
        ],
    )
    corner = lambda c: tuple(math.floor(v) for v in c)

    def furnish(h, m):
        yaw = m["yaw"]
        facing = "north"
        for _ in range(yaw // 90):
            facing = NEXT[facing]
        return [
            *[
                when(f"ph{h}", v, thing(m["photo"], f"photo_{v}", 1, yaw, "mj_km_portrait", light=9))
                for v in range(FAMILY[0], FAMILY[1] + 1)
            ],
            *summon_id(touch(m["photo"], 1.3, 1, "mj_km_photo"), "mj_km_photo", h),
            *[
                when(f"bo{h}", f"{j}..", thing(c, "bol", 0.95, 35 * j + yaw, light=9))
                for j, c in enumerate(m["bols"], 1)
            ],
            marker(m["table"], "mj_km_table"),
            thing(m["telephone"], "telephone", 1, yaw + 90, light=7),
            *summon_id(touch(m["telephone"], 0.95, 0.75, "mj_km_combine"), "mj_km_combine", h),
            f"summon block_display {pos(corner(m['interrupteur']))} {{Tags:[{tags()}],brightness:{{sky:0,block:9}},"
            f'block_state:{{Name:"minecraft:lever",Properties:{{face:"wall",facing:"{facing}",powered:"true"}}}}}}',
            *summon_id(touch(m["interrupteur"], 0.8, 0.8, "mj_km_inter"), "mj_km_inter", h),
            *summon_id(marker(m["porte"], "mj_km_foyer"), "mj_km_foyer", h),
        ]

    school, dolls, fish = (
        TRADES.index(t) for t in ("l'instituteur", "la fabricante de poupées", "le pêcheur")
    )
    F(
        "village_pose",
        *[line for h, m in enumerate(P["maisons"], 1) for line in furnish(h, m)],
        *[
            thing(c, f"poupee_{j % 3}", 0.9, P["maisons"][dolls]["yaw"] + 20 * j - 30)
            for j, c in enumerate(P["maisons"][dolls]["coins"])
        ],
        *[
            f"summon item_display {x} {y + 1.4:g} {z} {{Tags:[{tags()}],Rotation:[{40 * j}f,0f],"
            'item:{id:"minecraft:cod",count:1},brightness:{sky:0,block:8}}'
            for j, (x, y, z) in enumerate(P["maisons"][fish]["coins"][:3])
        ],
        *sheet(P["maisons"][school]["coins"][2], 1),
        thing(P["cloche"], "cloche", 1.4, 0),
    )
    F(
        "acte_13",
        put("e", 13),
        put("c", 0),
        put("h", 0),
        put("passe", 0),
        put("aide", 0),
        put("cg", 0),
        put("cgt", 1500),
        gone("@e[type=item_display,tag=mj_km_elle]"),
        *[f"tag @a remove mj_km_{t}" for t in ("prise", "proie", "sorti")],
        call("tait"),
        f"stopsound {here} master",
        f"effect give {alive} blindness 3 0 true",
        f"tp {alive} {pos(P['arrivee'])} 180 0",
        call("nom_tirage"),
        call("repas_tirage"),
        call("village_pose"),
        *title(here, "le village", "chapitre 3", PALE, 70),
    )
    rouse = lambda ticks: f"execute {if_('cg', 0)} {if_('cgt', f'{ticks + 1}..')} run {put('cgt', ticks)}"
    F(
        "scene_13",
        *age(
            70,
            tell(
                here,
                white("Des lanternes, des tables mises, du riz qui fume. "),
                grey("Tout est allumé, et il n'y a personne."),
            ),
        ),
        *age(
            150,
            paper(
                "Cloué sur le portail",
                {
                    "text": "« Elle s'invite à toutes les tables. On pose un bol de plus que nous ne sommes, et on ne dit rien.\n",
                    "color": "white",
                    "italic": True,
                },
                {
                    "text": "Une seule maison ne lui a jamais ouvert. Ce qu'ils savent est derrière leur portrait. »",
                    "color": GOLD,
                    "italic": True,
                },
            ),
            page,
        ),
        call("aide_repas"),
        call("foyers"),
        call("cortege"),
        call("captifs"),
    )
    F(
        "foyers",  # what makes the houses live; and who changes their mind about a portrait
        f"execute {if_('vt', '1..')} run {add('vt', -1)}",
        f"scoreboard players operation #q mj_n = {n('c')}",
        "scoreboard players operation #q mj_n %= #24 mj_n",
        "execute if score #q mj_n matches 3 at @e[type=marker,tag=mj_km_table] run particle white_smoke ~ ~.35 ~ 0.5 0.05 0.25 0.004 3",
    )
    F(
        "captifs",
        f"execute if entity {also(alive, 'tag=mj_km_prise')} run {call('serrure')}",
        call("juge"),
    )
    aimed = [  # the same thing touched twice: it was not by chance
        "scoreboard players operation #lieu mj_n = @s mj_km_id",
        "scoreboard players set #sur mj_n 0",
        f"execute {if_('vt', '1..')} if score {n('vise')} = #lieu mj_n run scoreboard players set #sur mj_n 1",
        f"scoreboard players operation {n('vise')} = #lieu mj_n",
        put("vt", 120),
    ]
    F(
        "photo",  # as the portrait of a house
        *click,
        *aimed,
        "execute if score #sur mj_n matches 0 run return run " + call("photo_vise"),
        put("vt", 0),
        f"execute if score {n('juste')} = #lieu mj_n run return run {call('photo_juste')}",
        call("photo_fausse"),
    )
    F(
        "photo_vise",
        *title(moi, "", "décrocher ce portrait ? touche encore", PALE, 30),
        done,
        near("block.wood.hit", 0.6, 0.8),
    )
    F(
        "photo_fausse",
        tell(
            here,
            who,
            grey(" a décroché un portrait. "),
            white("Derrière, il n'y a que le mur. Dehors, on a entendu."),
        ),
        f"execute as {moi} at @s run {call('eclair')}",
        near(ours("rire3"), 1.2, 0.9),
        rouse(WARNED + 20),
        done,
    )
    F(
        "photo_juste",
        "kill @e[type=interaction,tag=mj_km_photo]",
        paper(
            "Une carte, derrière le portrait",
            {
                "text": "« Cabinet du médecin. N'appelez pas : c'est lui qui appelle. "
                "Il n'ouvre sa grille que lorsque tout le village dort. »",
                "color": GOLD,
                "italic": True,
            },
        ),
        page,
        done,
        call("acte_14"),
    )
    help_ = k.help_
    help_(
        "repas",
        [hint(white("comptez les visages de chaque portrait, puis les bols sur la table."))],
        [hint(white("partout il y a un bol de trop. Cherchez la seule maison où le compte est bon."))],
        [
            when("juste", h, hint(white(f"elle n'est jamais entrée chez {who_}.")))
            for h, who_ in enumerate(TRADES, 1)
        ],
    )

    # Those who walk: 0 away, 1 in the street
    file_ = "@e[type=item_display,tag=mj_km_cort]"
    F(
        "cortege",
        f"execute {if_('noirv', 1)} run return 0",
        f"execute {if_('cg', 0)} run {add('cgt', -1)}",
        *[
            f"execute {if_('cg', 0)} if score {n('cgt')} matches {t} run {call(name)}"
            for t, name in ((WARNED, "cortege_cloche"), (WARNED // 2, "cortege_glas"), (0, "cortege_vient"))
        ],
        when("cg", 1, call("cortege_marche")),
    )
    strike = f"execute positioned {pos(P['cloche'])} run "
    F(
        "cortege_cloche",
        strike + near("block.bell.use", 4, 0.5),
        strike + near("block.bell.resonate", 4, 0.6),
        notice(
            here,
            "danger",
            red("La cloche du village. "),
            white("Ils vont passer. Entrez dans une maison, éteignez votre lampe, et attendez."),
        ),
    )
    F("cortege_glas", strike + near("block.bell.use", 4, 0.5), sound(alive, ours("cortege"), 0.25, 0.9))
    south, north = P["bouts"]
    F(
        "cortege_vient",
        put("cg", 1),
        put("cgt", 0),
        draw("cs", 0, 1),
        *[
            when(
                "cs",
                side,
                f"summon item_display {P['rue'] + (0.7 if j % 2 else -0.7):g} {P['arrivee'][1]} {start + 2.6 * j * way:g} "
                + creature(["mj_km_haut", "mj_km_cort", "mj_km_chasseur"], "villageois", 1.05, yaw),
            )
            for side, start, way, yaw in ((0, south, 1, 180), (1, north, -1, 0))
            for j in range(5)
        ],
    )
    long = round((south - north + 12) / STRIDE)
    F(
        "cortege_marche",
        add("cgt"),
        *[
            f"execute {if_('cs', side)} as {file_} at @s run tp @s ~ ~ ~{step:g}"
            for side, step in ((0, -STRIDE), (1, STRIDE))
        ],
        f"scoreboard players operation #q mj_n = {n('cgt')}",
        "scoreboard players operation #q mj_n %= #120 mj_n",
        f"execute if score #q mj_n matches 1 as {file_[:-1]},limit=1] at @s run "
        + near(ours("cortege"), 2.6),
        "scoreboard players operation #q mj_n %= #4 mj_n",
        f"execute if score #q mj_n matches 2 as {free} at @s run {call('cortege_voit')}",
        when("cgt", f"{long}..", call("cortege_passe")),
    )
    F(
        "cortege_voit",  # as each player, every four ticks
        "tag @s remove mj_km_abri",
        f"execute unless entity {file_[:-1]},distance=..16] run return run scoreboard players set @s mj_km_vu 0",
        call("abri"),
        "execute if entity @s[tag=mj_km_abri] unless score @s mj_km_lampe matches 1 run return run scoreboard players set @s mj_km_vu 0",
        "scoreboard players add @s mj_km_vu 1",
        "execute if entity @s[tag=!mj_km_abri] run scoreboard players add @s mj_km_vu 1",
        "execute if entity @s[tag=mj_km_abri] if score @s mj_km_vu matches 3 run "
        + near(ours("frappe"), 1.4),
        *[
            f"execute if entity @s[tag=mj_km_abri] if score @s mj_km_vu matches 3 run {line}"
            for line in title("@s", "", "éteins ta lampe", RED, 20)
        ],
        f"execute if score @s mj_km_vu matches {SEEN}.. run {call('cortege_prend')}",
    )
    F("cortege_prend", "scoreboard players set @s mj_km_vu 0", call("attrape"))
    F(
        "abri",
        *[
            "execute if entity @s[x={:g},y={:g},z={:g},dx={:g},dy={:g},dz={:g}] run tag @s add mj_km_abri".format(
                *m["dedans"]
            )
            for m in P["maisons"]
        ],
    )
    F(
        "cortege_passe",
        gone(file_),
        put("cg", 0),
        draw("cgt", 1100, 1600),
        f"scoreboard players set {alive} mj_km_vu 0",
        f"tag {alive} remove mj_km_abri",
    )

    # ------------------------------------------------------------------ 14. the telephone
    homes = "@e[type=marker,tag=mj_km_foyer{}]".format
    F(
        "acte_14",
        put("e", 14),
        put("c", 0),
        put("aide", 0),
        put("tel", 0),
        put("telt", 100),
        put("faits", 0),
        f"execute store result score #seul mj_n if entity {alive}",
        *[
            f"execute if score #seul mj_n matches {least}.. run {put('appels', calls)}"
            for least, calls in CALLS
        ],
    )
    F(
        "scene_14",
        call("foyers"),
        call("cortege"),
        call("captifs"),
        at("@e[type=item_display,tag=mj_km_devant]", "devant_part"),
        when("noirv", 1, call("vers_medecin")),
        f"execute {if_('noirv', 1)} run return 0",
        call("aide_appels"),
        when("tel", 0, add("telt", -1)),
        f"execute {if_('tel', 0)} {if_('telt', '..0')} run {call('sonne')}",
        when("tel", 1, call("sonnerie")),
    )
    F(
        "sonne",  # in one house; about the light of another one
        put("tel", 1),
        put("telt", 0),
        "tag @e[type=marker,tag=mj_km_cible] remove mj_km_cible",
        f"tag {homes(',tag=!mj_km_dort,sort=random,limit=1')} add mj_km_cible",
        f"scoreboard players operation {n('cible')} = {homes(',tag=mj_km_cible,limit=1')} mj_km_id",
        f"scoreboard players operation {n('tk')} = {homes(',tag=!mj_km_cible,sort=random,limit=1')} mj_km_id",
    )
    F(
        "sonnerie",
        add("telt"),
        f"execute as @e[type=interaction,tag=mj_km_combine] if score @s mj_km_id = {n('tk')} at @s run {call('sonnerie_la')}",
        when("telt", "70..", put("telt", 0)),
    )
    F("sonnerie_la", when("telt", 1, near(ours("telephone"), 3)))
    F(
        "combine",  # as a telephone that somebody picks up
        *click,
        "scoreboard players operation #lieu mj_n = @s mj_km_id",
        f"execute if score {n('tel')} matches 1..2 if score {n('tk')} = #lieu mj_n run return run {call('combine_bon')}",
        *title(moi, "", "aucune tonalité", GREY, 20),
        done,
        near("block.lever.click", 0.6, 0.8),
    )
    F(
        "combine_bon",
        when("tel", 1, f"stopsound {here} hostile {ours('telephone')}"),
        put("tel", 2),
        near("block.lever.click", 0.8, 1.2),
        f"execute as {moi} at @s run {call('combine_dit')}",
        tell(here, who, grey(" a décroché.")),
        done,
    )
    F(
        "combine_dit",  # to one ear only
        *[
            when(
                "cible",
                h,
                notice(
                    "@s",
                    "secret",
                    grey("Au bout du fil : "),
                    {
                        "text": f"« Elle n'arrive pas à dormir. Éteignez chez {who_}. »",
                        "color": GOLD,
                        "italic": True,
                    },
                ),
            )
            for h, who_ in enumerate(TRADES, 1)
        ],
        k.alone("murmure3", 1, 0.8),
        k.alone("friture", 0.5),
    )
    F(
        "inter",  # as the switch of a house
        *click,
        "scoreboard players operation #lieu mj_n = @s mj_km_id",
        near("block.lever.click", 0.8, 0.7),
        *[
            f"execute if score #lieu mj_n matches {h} {if_(f'ete{h}', 1)} run return run {done}"
            for h in range(1, 8)
        ],
        f"execute unless score {n('e')} matches 14 run return run {call('inter_rien')}",
        f"execute unless score {n('tel')} matches 2 run return run {call('inter_rien')}",
        f"execute if score {n('cible')} = #lieu mj_n run return run {call('inter_bon')}",
        tell(here, who, grey(" s'est trompé de maison. "), white("Quelqu'un a rallumé.")),
        f"execute as {moi} at @s run {call('eclair_pendu')}",
        rouse(WARNED + 20),
        done,
    )
    F("inter_rien", *title(moi, "", "la lumière reste allumée", PALE, 20), done)
    for h, m in enumerate(P["maisons"], 1):
        F(
            f"eteint_{h}",
            put(f"ete{h}", 1),
            *[f"setblock {pos(c)} {off}" for c, _, off in m["lumieres"]],
            f"execute as {homes('')} if score @s mj_km_id matches {h} run tag @s add mj_km_dort",
            f"execute positioned {pos(m['table'])} run " + near("block.candle.extinguish", 2, 0.6),
        )
    F(
        "inter_bon",
        *[f"execute if score #lieu mj_n matches {h} run {call(f'eteint_{h}')}" for h in range(1, 8)],
        add("faits"),
        put("tel", 0),
        put("telt", 160),
        put("aide", 0),
        tell(here, who, grey(" a éteint une maison. "), score("faits"), grey("/"), score("appels", GREY)),
        # somebody lived there after all
        f"execute if score {n('faits')} matches 2.. as {homes(',tag=mj_km_cible,limit=1')} at @s run {call('sur_le_seuil')}",
        done,
        f"execute if score {n('faits')} >= {n('appels')} run {call('village_noir')}",
    )
    F(
        "sur_le_seuil",  # as a house: who lives there is at the door, and looks at you
        f"execute if entity {also(alive, 'distance=..1.5')} run return 0",
        "summon item_display ~ ~ ~ "
        + creature(["mj_km_haut", "mj_km_devant", "mj_km_nu"], "villageois", 1.05),
        "scoreboard players set @e[type=item_display,tag=mj_km_nu] mj_km_attend 70",
        at("@e[type=item_display,tag=mj_km_nu]", "retourne"),
        "tag @e[type=item_display,tag=mj_km_nu] remove mj_km_nu",
        near(ours("archet"), 1.2, 0.8),
    )
    F(
        "village_noir",
        put("noirv", 1),
        put("tel", 3),
        put("passe", 0),
        gone(file_),
        *[call(f"eteint_{h}") for h in range(1, 8)],
        *lamps(False),
        at(homes(""), "sur_le_seuil"),
        f"tag {alive} remove mj_km_abri",
        call("tait"),
        sound(alive, ours("choc"), 0.9, 0.8),
        f"execute if entity {also(alive, 'tag=mj_km_prise')} run {call('libere')}",
        fill(F_, "air replace " + fenced),
        f"execute positioned {pos(P['hall'])} run " + near("block.fence_gate.open", 4, 0.5),
        notice(
            here,
            "but",
            white("Tout le village dort. "),
            gold("Au bout de la rue, la grille du médecin est ouverte."),
        ),
    )
    clinic = level(-61, BACK, -19, FRONT - 1)
    F("vers_medecin", *k.wait(clinic, village, "acte_15"))
    help_(
        "appels",
        [
            hint(
                white(
                    "un téléphone sonne dans une des maisons. Un seul entend la voix : qu'il répète aux autres."
                )
            )
        ],
        [hint(white("chaque maison a son métier. L'interrupteur est à côté de la porte, à l'intérieur."))],
        [
            when("tel", "0..1", hint(white("suivez la sonnerie, et décrochez."))),
            *[
                f"execute {if_('tel', 2)} {if_('cible', h)} run " + hint(white(f"éteignez chez {who_}."))
                for h, who_ in enumerate(TRADES, 1)
            ],
        ],
    )

    # ------------------------------------------------------------------ 15. the house of the doctor
    wings = dict(o=level(-61, BACK, -45.3, FRONT), e=level(-34.7, BACK, -19, FRONT))
    F(
        "lits",  # which bed for which picture, for each wing: all six are different
        *[
            line
            for wing in "oe"
            for line in (
                "execute store result score #a mj_n run random value 0..1",
                "scoreboard players operation #a mj_n *= #4 mj_n",
                "scoreboard players add #a mj_n 1",
                "execute store result score #b mj_n run random value 0..5",
                *[
                    x
                    for i in range(1, 7)
                    for x in (
                        put(f"{wing}{i}", i),
                        f"scoreboard players operation {n(f'{wing}{i}')} *= #a mj_n",
                        f"scoreboard players operation {n(f'{wing}{i}')} += #b mj_n",
                        f"scoreboard players operation {n(f'{wing}{i}')} %= #6 mj_n",
                        add(f"{wing}{i}"),
                        f"execute store result storage {ST} d.{wing}{i} int 1 run scoreboard players get {n(f'{wing}{i}')}",
                    )
                ],
            )
        ],
        f"{call('dossiers_o')} with storage {ST} d",
        f"{call('dossiers_e')} with storage {ST} d",
    )
    for j, (wing, other) in enumerate((("o", "e"), ("e", "o"))):
        rows = "\n".join(f"{sick} : lit $({other}{i})" for i, sick in enumerate(SICK, 1))
        side = {"o": "ouest", "e": "est"}
        F(
            f"dossiers_{wing}",  # each wing only has the files of the other one
            "$"
            + text(
                P["dossiers"][j],
                0,
                [{"text": f"DOSSIERS DE L'AILE {side[other].upper()}\n", "color": GOLD}, white(rows)],
                0.8,
                more="line_width:260,",
            ),
        )
    F(
        "acte_15",
        put("e", 15),
        put("c", 0),
        put("aide", 0),
        put("passe", 0),
        put("pat", 420),
        f"tp {also(alive, village)} {pos(P['hall'])} 180 0",
        gone("@e[tag=mj_km_devant]"),
        "kill @e[type=interaction,tag=mj_km_combine]",
        "kill @e[type=interaction,tag=mj_km_inter]",
        bars("entree"),
        call("lits"),
        *[
            line
            for j, box in enumerate(P["rideaux"], 1)
            for x, y, z in (((box[0] + box[3]) / 2 + 0.5, box[1], (box[2] + box[5]) / 2 + 0.5),)
            for s in ((1 if j < 4 else -1),)
            for line in (
                text((x + 0.53 * s, y + 3.1, z), -90 * s, gold(str(j)), 1.8),
                *summon_id(touch((x + 0.1 * s, y, z), 1.2, 2.4, "mj_km_rideau"), "mj_km_rideau", j),
            )
        ],
        *sheet(P["trace_lits"], 2),
        *title(here, "la maison du médecin", "chapitre 4", PALE, 70),
        sound(here, "block.iron_door.close", 1, 0.5),
    )
    F(
        "scene_15",
        *age(
            60,
            paper(
                "Affiché dans le hall",
                {
                    "text": "« Aile ouest, lits 1 à 3. Aile est, lits 4 à 6. Les dossiers d'une aile sont rangés dans l'autre.\n",
                    "color": "white",
                    "italic": True,
                },
                {"text": "Ne regardez pas la patiente. »", "color": RED, "italic": True},
            ),
            page,
        ),
        call("ailes"),
        when("ecr", 1, call("aide_clinique")),
        f"execute {if_('ecr', 0)} {if_('ecrt', '1..')} run {add('ecrt', -1)}",
        f"execute {if_('ecr', 0)} {if_('ecrt', 1)} run {call('ecran')}",
        when("rid", "1..", add("rid", -1)),
        when("rid", 1, call("rideaux_tirent")),
        at("@e[type=item_display,tag=mj_km_devant]", "devant_part"),
        call("patiente"),
    )
    F(
        "ailes",  # two groups that cannot see each other any more; never somebody alone behind bars
        f"execute if score {n('porte')} matches 2 run return 0",
        f"execute store result score #seul mj_n if entity {alive}",
        f"execute if score #seul mj_n matches ..1 run return run {call('ailes_ouvre')}",
        f"execute store result score #ouest mj_n if entity {also(alive, wings['o'])}",
        f"execute store result score #est mj_n if entity {also(alive, wings['e'])}",
        "scoreboard players operation #tous mj_n = #ouest mj_n",
        "scoreboard players operation #tous mj_n += #est mj_n",
        f"execute {if_('porte', 0)} if score #seul mj_n matches 2.. if score #ouest mj_n matches 1.. if score #est mj_n matches 1.."
        f" if score #tous mj_n = #seul mj_n run return run {call('ailes_ferme')}",
        *[
            f"execute {if_('porte', 1)} if score {empty} mj_n matches 0 run return run {call('ailes_ouvre')}"
            for empty in ("#ouest", "#est")
        ],
        *[
            f"execute {if_('porte', 0)} {if_('c', t)} run "
            + notice(here, "but", white("Deux ailes, deux portes. "), gold("Séparez-vous en deux groupes."))
            for t in (300, 900, 1500)
        ],
        # they will not: the house goes on without it
        f"execute {if_('porte', 0)} {if_('c', '2000..')} run {call('ailes_ouvre')}",
    )
    F(
        "ailes_ferme",
        put("porte", 1),
        put("ecrt", 60),
        bars("ouest"),
        bars("est"),
        sound(here, "block.iron_door.close", 1, 0.5),
        sound(here, ours("choc"), 0.7),
        notice(
            here,
            "but",
            red("Les grilles sont tombées. "),
            white("Vous ne vous voyez plus, mais vous pouvez encore vous parler."),
        ),
    )
    F(
        "ailes_ouvre",
        when("porte", 0, put("ecrt", 60)),
        put("porte", 2),
        unbar("ouest"),
        unbar("est"),
        sound(here, "block.iron_door.open", 0.8, 0.6),
    )
    radio = "@e[type=item_display,tag=mj_km_radio]"
    F(
        "ecran",  # one more patient; never the same one twice in a row
        put("ecr", 1),
        put("ecrt", 0),
        f"scoreboard players operation #q mj_n = {n('mal')}",
        draw("mal", 1, len(SICK)),
        f"execute if score {n('mal')} = #q mj_n run {add('mal')}",
        when("mal", f"{len(SICK) + 1}..", put("mal", 1)),
        f"scoreboard players operation {n('cote')} = {n('tour4')}",
        f"scoreboard players operation {n('cote')} %= #2 mj_n",
        *[
            f"execute {if_('cote', c)} {if_('mal', i)} run {line}"
            for c, wing in enumerate("oe")
            for i in range(1, len(SICK) + 1)
            for line in (
                f"scoreboard players operation {n('cible4')} = {n(f'{wing}{i}')}",
                thing(P["ecrans"][c], f"radio_{i}", 1.3, (-90, 90)[c], "mj_km_radio", light=15),
            )
        ],
        *[
            when(
                "cote", c, notice(here, "but", white(f"Dans l'aile {side}, "), gold("un écran s'est allumé."))
            )
            for c, side in enumerate(("ouest", "est"))
        ],
        sound(here, "block.copper_bulb.turn_on", 1, 0.6),
        sound(here, ours("friture"), 0.5),
    )
    F(
        "rideau",  # as the curtain of a bed
        *click,
        f"execute unless score {n('ecr')} matches 1 run return run {call('rideau_rien')}",
        f"execute if score {n('rid')} matches 1.. run return run {done}",
        near("block.wool.break", 1.4, 0.6),
        put("ecr", 0),
        put("aide", 0),
        gone(radio),
        *[
            f"execute if score @s mj_km_id matches {j} run {fill(box, 'air')}"
            for j, box in enumerate(P["rideaux"], 1)
        ],
        f"execute if score @s mj_km_id = {n('cible4')} run return run {call('rideau_bon')}",
        call("rideau_faux"),
    )
    F("rideau_rien", *title(moi, "", "quelqu'un respire derrière", PALE, 20), done)
    F(
        "rideau_bon",
        put("rid", 90),
        put("ecrt", 130),
        add("tour4"),
        *[
            f"execute if score @s mj_km_id matches {j} run "
            + thing(c, f"poupee_{j % 3}", 1, -90 if j < 4 else 90, "mj_km_alite", light=6)
            for j, c in enumerate(P["lits"], 1)
        ],
        tell(
            here,
            who,
            grey(" a tiré le bon rideau. Dans les mains de la poupée, un morceau de photo : "),
            score("tour4"),
            grey(f"/{ROUNDS}"),
        ),
        near("block.amethyst_block.chime", 1, 0.6),
        done,
        when("tour4", f"{ROUNDS}..", call("clinique_ok")),
    )
    F(
        "rideau_faux",
        put("rid", 40),
        put("ecrt", 110),
        *[
            f"execute if score @s mj_km_id matches {j} positioned {pos(c)} run summon item_display ~ ~-.4 ~ "
            + creature(["mj_km_haut", "mj_km_devant"], "patiente", 1, -90 if j < 4 else 90)
            for j, c in enumerate(P["lits"], 1)
        ],
        "scoreboard players set @e[type=item_display,tag=mj_km_devant] mj_km_attend 36",
        near(ours("cri2"), 1.6, 1.1),
        f"execute as {moi} at @s run {call('eclair_ombre')}",
        tell(here, grey("Ce n'était pas ce lit. "), white("Un autre écran va s'allumer.")),
        f"execute {if_('pa', 0)} {if_('pat', '101..')} run {put('pat', 100)}",
        done,
    )
    F(
        "rideaux_tirent",
        put("rid", 0),
        gone("@e[type=item_display,tag=mj_km_alite]"),
        *map(curtain, P["rideaux"]),
        sound(alive, "block.wool.place", 0.6, 0.6),
    )
    help_(
        "clinique",
        [
            hint(
                white(
                    "un écran montre un mal. Les dossiers, dans l'autre aile, disent dans quel lit il dort. "
                    "Tirez le rideau de ce lit."
                )
            )
        ],
        [
            *[
                when(
                    "mal",
                    i,
                    hint(white(f"l'écran montre ceci : {sick}. Cherchez la ligne dans l'autre aile.")),
                )
                for i, sick in enumerate(SICK, 1)
            ]
        ],
        [hint(white("tirez le rideau du lit "), score("cible4"), white("."))],
    )

    # The patient: 0 away, 1 stands before somebody, 2 runs, 3 never comes back
    her = "@e[type=item_display,tag=mj_km_pat,limit=1]"
    F(
        "patiente",
        when("pa", 0, add("pat", -1)),
        f"execute {if_('pa', 0)} {if_('pat', '..0')} run {call('patiente_vient')}",
        f"execute unless score {n('pa')} matches 1..2 run return 0",
        f"execute unless entity {her} run return run {call('patiente_part')}",
        add("pat"),
        when("pa", 2, f"execute as {her} at @s run return run {call('patiente_court')}"),
        f"execute unless score {n('pa')} matches 1 run return 0",
        at(free, "patiente_vue"),
        f"execute as {also(free, 'sort=random')} if score @s mj_km_vu matches {STARE}.. run {call('patiente_fond')}",
        f"execute {if_('pa', 1)} {if_('pat', '240..')} run {call('patiente_part')}",
    )
    F(
        "patiente_vient",  # before the eyes of somebody
        put("pat", 0),
        f"scoreboard players set {alive} mj_km_vu 0",
        "scoreboard players set #pas mj_n 0",
        f"execute as {also(free, 'sort=random', 'limit=1')} at @s rotated ~ 0 run {call('patiente_pose')}",
        f"execute unless entity {her} run return run {put('pat', 30)}",
        put("pa", 1),
        f"execute as {her} at @s run {call('retourne')}",
        f"execute at {her} run " + near(ours("os"), 1.4, 0.7),
        f"execute at {her} run " + near(ours("haleine"), 1.2, 0.6),
        *title(alive, "", "ne la regarde pas", RED, 40),
    )
    F(
        "patiente_pose",
        "scoreboard players add #pas mj_n 1",
        f"execute if score #pas mj_n matches ..6 positioned ^ ^ ^1 if block ~ ~ ~ #{NS}:km_vide if block ~ ~1 ~ #{NS}:km_vide run return run {call('patiente_pose')}",
        "execute if score #pas mj_n matches ..2 run return 0",
        "summon item_display ~ ~ ~ " + creature(["mj_km_haut", "mj_km_pat", "mj_km_chasseur"], "patiente", 1),
    )
    F(
        "patiente_vue",  # as each player: is she before their eyes?
        "scoreboard players set #vue mj_n 0",
        f"execute if entity {her[:-1]},distance=..14] facing entity {her} feet positioned ^ ^ ^1 rotated as @s"
        " positioned ^ ^ ^-1 if entity @s[distance=..0.5] run scoreboard players set #vue mj_n 1",
        "scoreboard players set #pas mj_n 0",
        f"execute if score #vue mj_n matches 1 positioned ~ ~1.5 ~ facing entity {her} feet store result score #vue mj_n run {call('patiente_ligne')}",
        "execute if score #vue mj_n matches 0 if score @s mj_km_vu matches 1.. run return run scoreboard players remove @s mj_km_vu 1",
        "execute if score #vue mj_n matches 0 run return 0",
        "scoreboard players add @s mj_km_vu 1",
        "execute if score @s mj_km_vu matches 12 run " + k.alone("haleine", 1, 0.7),
        *[
            f"execute if score @s mj_km_vu matches 12 run {line}"
            for line in title("@s", "", "détourne les yeux", RED, 15)
        ],
    )
    F(
        "patiente_ligne",
        "scoreboard players add #pas mj_n 1",
        f"execute if entity {her[:-1]},distance=..1.6] run return 1",
        f"execute if score #pas mj_n matches ..28 positioned ^ ^ ^.5 if block ~ ~ ~ #{NS}:km_vide run return run {call('patiente_ligne')}",
        "return 0",
    )
    F(
        "patiente_fond",
        f"execute unless score {n('pa')} matches 1 run return 0",
        put("pa", 2),
        put("pat", 0),
        "tag @a remove mj_km_proie",
        "tag @s add mj_km_proie",
        f"execute at {her} run " + near(ours("cri2"), 2, 1.2),
        k.alone("archet"),
    )
    F(
        "patiente_court",  # as her
        f"execute unless entity {also(free, 'tag=mj_km_proie')} run return run {call('patiente_part')}",
        "execute facing entity @a[tag=mj_km_proie,limit=1] feet rotated ~ 0 run tp @s ^ ^ ^.5 ~ 0",
        f"execute at @s as {also(free, 'tag=mj_km_proie', 'distance=..1.5')} at @s run return run {call('patiente_prend')}",
        when("pat", "70..", call("patiente_part")),
    )
    F("patiente_prend", call("attrape"), call("patiente_part"))
    F(
        "patiente_part",
        gone("@e[type=item_display,tag=mj_km_pat]"),
        "tag @a remove mj_km_proie",
        f"scoreboard players set {alive} mj_km_vu 0",
        put("pa", 0),
        draw("pat", 380, 640),
    )
    F(
        "reveille",  # caught there: one wakes up in the same wing
        f"execute store result score #vue mj_n if entity @s[{wings['o']}]",
        f"execute if score #vue mj_n matches 1 run tp @s {pos(P['reveil'][0])} 180 0",
        f"execute if score #vue mj_n matches 0 store result score #vue mj_n if entity @s[{wings['e']}]",
        f"execute if entity @s[{wings['e']}] run tp @s {pos(P['reveil'][1])} 180 0",
        f"execute if score #vue mj_n matches 0 run tp @s {pos(P['hall'])} 180 0",
        "effect give @s blindness 4 0 true",
        "playsound block.wool.place master @s ~ ~ ~ 1 0.6",
        *title("@s", "", "tu te réveilles, un bracelet au poignet", RED, 40),
    )

    # ------------------------------------------------------------------ 16. the dark room
    F(
        "clinique_ok",
        gone("@e[type=item_display,tag=mj_km_pat]"),
        "tag @a remove mj_km_proie",
        put("pa", 3),
        put("porte", 2),
        unbar("ouest"),
        unbar("est"),
        unbar("noire"),
        call("acte_16"),
    )
    F(
        "acte_16",
        put("e", 16),
        put("c", 0),
        put("passe", 0),
        "kill @e[type=interaction,tag=mj_km_rideau]",
        *[
            line
            for j, c in enumerate(P["photos"])
            for line in (
                thing(c, f"photo_{2 + (3 * j) % 4}", 0.8, 0, light=6),
                touch((c[0], c[1] - 0.3, c[2]), 1.2, 1.4, "mj_km_cliche"),
            )
        ],
        sound(here, "block.iron_door.open", 1, 0.5),
        notice(
            here,
            "but",
            white("Les trois morceaux n'en font qu'un. "),
            gold("Au fond du hall, la chambre noire est ouverte."),
        ),
    )
    F(
        "scene_16",
        when("rid", "1..", add("rid", -1)),
        when("rid", 1, call("rideaux_tirent")),
        when("clt", "1..", add("clt", -1)),
        # what nobody touches shows itself in the end
        f"execute {if_('cl16', '..4')} {if_('c', '3600..')} {if_('clt', 0)} run {call('cliche_suite')}",
        *[
            f"execute {if_('cl16', '5..')} run {line}"
            for line in k.wait(level(34, -72, 103, 30), level(-90, -112, 33, 56), "acte_17")
        ],
    )
    F(
        "cliche",  # as a picture on the wire: they are read in order, whichever one is touched
        *click,
        done,
        f"execute if score {n('clt')} matches 1.. run return 0",
        "kill @s",
        call("cliche_suite"),
    )
    F(
        "cliche_suite",
        put("clt", 50),
        add("cl16"),
        page,
        *[when("cl16", j, call(f"cliche_{j}")) for j in range(1, 6)],
    )
    note = lambda *parts, **more: paper("Une photo", *parts, **more)
    told = lambda text_: {"text": text_, "color": "white", "italic": True}
    F(
        "cliche_1",
        note(
            told(
                "1926. L'école, vingt élèves. Le médecin a entouré un visage : « Personne ne la connaît. "
                "Personne ne s'en étonne. » La plus petite, au premier rang, c'est Kiyo."
            )
        ),
    )
    years = [m[:2] for m in MISSING[:-1]]
    within = lambda name: name[0].lower() + name[1:] if name.startswith(("Les ", "Un", "Deux ")) else name
    dated = lambda found: ", ".join(f"{year} {within(name.split(',')[0])}" for name, year in found)
    F(
        "cliche_2",
        note(
            told(
                "Un fil entier de photos. Une par disparition : "
                + dated(years[:4])
                + ". La même petite fille sur chacune. Elle n'a pas grandi."
            )
        ),
    )
    F(
        "cliche_3",
        note(told(dated(years[4:]) + ". Elle regarde toujours l'objectif. Les autres, jamais.")),
        sound(alive, ours("rire1"), 0.6, 0.8, "^ ^ ^-9"),
    )
    F(
        "cliche_4",
        note(
            told(
                "Le journal du médecin : « J'ai compté le village cette nuit. Le registre dit 211. J'en compte 212, "
                "et je connais chaque visage. Elle n'est pas méchante. Elle n'a pas de nom, alors personne ne peut "
                "l'appeler, et elle ne peut pas rentrer. Elle en cherche un parmi les nôtres. »"
            )
        ),
    )
    F(
        "cliche_5",
        note(
            told("La dernière est encore mouillée. C'est un wagon, ce soir. On reconnaît "),
            {"selector": alive, "color": RED},
            told(". Et, assise au milieu de vous, une petite fille."),
            short=[
                told(
                    "La dernière est encore mouillée. C'est un wagon, ce soir. On vous reconnaît tous. Et, assise au milieu de vous, une petite fille."
                )
            ],
        ),
        at(alive, "eclair"),
        call("trace_3"),
        unbar("arriere"),
        f"execute positioned {pos(P['noire'])} run " + near("block.iron_door.open", 2, 0.5),
        notice(
            here,
            "but",
            gold("La porte de derrière donne sur les bois. "),
            white("Au bout du chemin, quelque chose brille."),
        ),
    )

    # ------------------------------------------------------------------ 17. the tree
    refuge = "@e[type=marker,tag=mj_km_refuge{}]".format
    tx, _, tz = P["arbre"]
    F(
        "acte_17",
        *k.gather(level(34, -72, 103, 30), level(-90, -112, 33, 56)),
        bars("arriere"),
        put("e", 17),
        put("c", 0),
        put("passe", 0),
        put("aide", 0),
        put("suite5", 0),
        put("vent", 1100),
        put("panne", 0),
        put("feu", 0),
        f"scoreboard players set {alive} mj_km_charge {CHARGE}",
        f"scoreboard players set {alive} mj_km_nuit 0",
        marker(P["feu_pied"], "mj_km_refuge"),
        *[marker(c, "mj_km_socle") for c in P["lampions"]],
        *[
            f"execute as @e[type=marker,tag=mj_km_socle,sort=random,limit=1] at @s run {call(f'lampion_{m}')}"
            for m in range(1, len(years) + 1)
        ],
        *[
            marker(
                (tx + 6.6 * math.cos(a), P["arbre"][1] + 1.5 + 0.7 * (j % 3), tz + 6.6 * math.sin(a)),
                "mj_km_ecorce",
            )
            for j in range(8)
            for a in (0.5 + 0.28 * j,)
        ],
        at(alive, "nom_pose"),
        *title(here, "l'arbre", "chapitre 5", PALE, 70),
    )
    for m, (name, _) in enumerate(years, 1):
        F(
            f"lampion_{m}",  # as the stone where it stands
            "summon item_display ~ ~ ~ " + figure(["mj_km_haut", "mj_km_papier"], "lampion_eteint", 1, 0),
            f'summon text_display ~ ~1.3 ~ {{Tags:[{tags()}],billboard:"vertical",view_range:0.35f,background:0,'
            f"brightness:{{sky:0,block:8}},text:{SNBT(white(name))}}}",
            f"summon interaction ~ ~-.4 ~ {{Tags:[{tags('mj_km_lampion', 'mj_km_nee')}],width:1.3f,height:1.6f,response:1b}}",
            named("@e[type=interaction,tag=mj_km_nee]", m),
            "tag @e[type=interaction,tag=mj_km_nee] remove mj_km_nee",
            "kill @s",
        )
    F(
        "nom_pose",  # each of you already has a place on the trunk
        "tag @s add mj_km_moi",
        "execute as @e[type=marker,tag=mj_km_ecorce,sort=random,limit=1] at @s run " + call("nom_grave"),
        "tag @s remove mj_km_moi",
    )
    F(
        "nom_grave",
        f'summon text_display ~ ~ ~ {{Tags:[{tags()}],billboard:"vertical",view_range:0.3f,background:0,'
        f'brightness:{{sky:0,block:5}},text:{{selector:"{moi}",color:"#c8a090"}}}}',
        "kill @s",
    )
    top = f"x={tx - 14:g},y={P['cime'][1] - 1.5:g},z={tz - 14:g},dx=28,dy=20,dz=28"
    under = level(TREE[0] - WIDE - 40, -112, 103, 56, 160, P["cime"][1] - 162)
    F(
        "scene_17",
        *age(
            60,
            paper(
                "Sur une pierre, au pied de l'arbre",
                {
                    "text": "« Ici, c'est la nuit qui prend. Restez dans la lumière.\n",
                    "color": RED,
                    "italic": True,
                },
                told("Rendez-leur la leur, dans l'ordre où ils sont partis : le premier d'abord. »\n"),
                grey("   Votre lampe s'épuise. Elle se recharge près d'une lanterne allumée."),
            ),
            page,
        ),
        *age(
            200,
            tell(
                here,
                white("Des noms sont gravés dans l'écorce. "),
                {"text": "Les vôtres y sont déjà.", "color": RED},
            ),
        ),
        when("esc", 0, call("aide_lanternes")),
        call("vent"),
        call("nuits"),
        call("captifs"),
        *[f"execute {if_('esc', 1)} run {line}" for line in k.wait(top, under, "acte_18")],
    )
    F(
        "nuits",
        f"execute if score {n('panne')} matches 1.. run {call('panne')}",
        at("@e[type=item_display,tag=mj_km_devant]", "devant_part"),
        f"scoreboard players operation #q mj_n = {n('c')}",
        "scoreboard players operation #q mj_n %= #20 mj_n",
        f"execute if score #q mj_n matches 0 as {free} at @s run {call('nuit')}",
        f"execute if score #q mj_n matches 10 {if_('feu', 1)} as @e[type=interaction,tag=mj_km_lampion] at @s run {call('lampion_montre')}",
    )
    F(
        "nuit",  # as each player, once a second
        f"execute if entity {refuge(',distance=..7')} run return run {call('nuit_refuge')}",
        f"execute if score {n('panne')} matches ..0 if score @s mj_km_lampe matches 1 if score @s mj_km_charge matches 1.. run return run {call('nuit_lampe')}",
        "scoreboard players add @s mj_km_nuit 1",
        "execute if score @s mj_km_nuit matches 2 run " + k.alone("foule", 0.8),
        *[
            f"execute if score @s mj_km_nuit matches 2 run {line}"
            for line in title("@s", "", "de la lumière, vite", RED, 25)
        ],
        "execute if score @s mj_km_nuit matches 4 run " + k.alone("haleine", 1, 0.6),
        f"execute if score @s mj_km_nuit matches {NIGHT}.. run {call('nuit_prend')}",
    )
    F(
        "nuit_refuge",
        "scoreboard players set @s mj_km_nuit 0",
        "scoreboard players add @s mj_km_charge 25",
        f"execute if score @s mj_km_charge matches {CHARGE + 1}.. run scoreboard players set @s mj_km_charge {CHARGE}",
    )
    F(
        "nuit_lampe",
        "scoreboard players set @s mj_km_nuit 0",
        "scoreboard players remove @s mj_km_charge 2",
        "execute if score @s mj_km_charge matches 20 run playsound block.copper_bulb.turn_off master @s ~ ~ ~ 1 1.4",
        "execute if score @s mj_km_charge matches ..0 run playsound block.copper_bulb.turn_off master @s ~ ~ ~ 1 0.5",
    )
    F("nuit_prend", "scoreboard players set @s mj_km_nuit 0", call("attrape"))
    F(
        "vent",  # it blows out what one holds, never what hangs in the tree
        add("vent", -1),
        *[
            when("vent", 80, line)
            for line in (
                sound(alive, "entity.breeze.inhale", 1, 0.5),
                *title(alive, "", "le vent se lève : près d'une lanterne !", BLUE, 40),
            )
        ],
        *[
            when("vent", 0, line)
            for line in (
                put("panne", 110),
                sound(alive, "entity.breeze.wind_burst", 1, 0.5),
                sound(alive, "block.copper_bulb.turn_off", 1, 0.5),
            )
        ],
        when("vent", "..-120", draw("vent", 800, 1300)),
    )
    F(
        "lampion",  # as what surrounds a lantern
        *click,
        f"scoreboard players operation #q mj_n = {n('suite5')}",
        "scoreboard players add #q mj_n 1",
        f"execute if score @s mj_km_id = #q mj_n run return run {call('lampion_juste')}",
        call("lampion_faux"),
    )
    F(
        "lampion_juste",
        add("suite5"),
        put("aide", 0),
        put("feu", 0),
        "kill @e[type=item_display,tag=mj_km_papier,distance=..1]",
        "execute positioned ~ ~.4 ~ run summon item_display ~ ~ ~ "
        + figure(["mj_km_haut"], "lampion_allume", 1, 0, "brightness:{sky:0,block:15},"),
        "execute positioned ~ ~.4 ~ align xyz run setblock ~ ~2 ~ light[level=13] keep",
        f"summon marker ~ ~ ~ {{Tags:[{tags('mj_km_refuge')}]}}",
        *[
            f"execute if score @s mj_km_id matches {m} run "
            + tell(here, gold(f"{year}. "), white(f"{name}. "), grey(f"{m}/{len(years)}"))
            for m, (name, year) in enumerate(years, 1)
        ],
        "particle flame ~ ~1 ~ 0.3 0.3 0.3 0.02 30",
        near("block.bell.use", 1.2, 0.8),
        done,
        when("suite5", f"{len(years)}..", call("escalier")),
        "kill @s",
    )
    F(
        "lampion_faux",
        tell(here, who, grey(" a allumé trop tôt. "), white("Le vent souffle la flamme.")),
        f"execute as {moi} at @s run {call('eclair_ombre')}",
        near(ours("pleurs1"), 1.5, 0.8),
        f"scoreboard players remove {alive} mj_km_charge 20",
        f"execute {if_('vent', '91..')} run {put('vent', 90)}",
        done,
    )
    F(
        "lampion_montre",
        f"scoreboard players operation #vue mj_n = {n('suite5')}",
        "scoreboard players add #vue mj_n 1",
        "execute if score @s mj_km_id = #vue mj_n run particle soul_fire_flame ~ ~1.9 ~ 0.3 0.2 0.3 0.01 60 force",
    )
    F(
        "escalier",
        put("esc", 1),
        fill(R_, "air replace " + roots),
        *[
            line
            for c in P["marches"]
            for line in (
                thing(c, "lampion_allume", 1, 0, light=15),
                marker(c, "mj_km_refuge"),
                f"setblock {pos(glow(c))} light[level=13] keep",
            )
        ],
        sound(here, "block.mangrove_roots.break", 1, 0.5),
        notice(
            here,
            "but",
            white("Les sept lanternes brûlent. "),
            gold("Au pied du tronc, à l'ouest, les racines s'écartent : montez."),
        ),
    )
    help_(
        "lanternes",
        [hint(white("allumez-les dans l'ordre où ils ont disparu. Leurs années étaient sur les photos."))],
        [
            notice(
                here,
                "foret",
                *[grey(f"{year} ") if x else white(f"{name}.  ") for name, year in years for x in (1, 0)],
            ),
        ],
        [hint(white("une flamme bleue brûle sur la prochaine.")), put("feu", 1)],
    )

    # ------------------------------------------------------------------ 18. the lantern without a name
    F(
        "acte_18",
        *k.gather(top, under),
        put("e", 18),
        put("c", 0),
        put("aide", 0),
        put("panne", 0),
        put("vt", 0),
        put("vise", 0),
        f"execute if entity {also(alive, 'tag=mj_km_prise')} run {call('libere')}",
        f"execute as {alive} unless entity @s[{top}] run tp @s {pos(P['cime'])}",
        marker(P["cime"], "mj_km_refuge"),
        thing(P["sans_nom"], "lampion_eteint", 1.7, 0, "mj_km_papier"),
        *[
            line
            for m, ((x, y, z, yaw), (name, means, _)) in enumerate(zip(P["plaques"], NAMES), 1)
            for line in (
                text((x, y, z), yaw, [gold(name + "\n"), grey(means)], 1.1, light=11),
                *summon_id(touch((x, y - 0.5, z), 1.3, 1.5, "mj_km_plaque"), "mj_km_plaque", m),
            )
        ],
        *title(here, "", "une lanterne sans nom", PALE, 50),
        notice(
            here,
            "but",
            white("Quatre noms sont suspendus à côté. Un seul est le sien. "),
            gold("Dites-le bien : elle n'entendra que le premier. "),
            grey("Ce que vous savez d'elle est dans vos carnets."),
        ),
        call("ce_que_l_on_sait"),
    )
    F(
        "ce_que_l_on_sait",
        *[
            f"execute {if_(f'tr{j}', 1)} {if_(f'el{j}', m)} run " + tell(here, told(why))
            for j in (1, 2, 3)
            for m, (_, _, why) in enumerate(NAMES, 1)
        ],
    )
    F(
        "scene_18",
        f"execute {if_('vt', '1..')} run {add('vt', -1)}",
        call("aide_plaques"),
        *age(400, sound(alive, ours("pleurs2"), 0.7, 0.9, "^ ^ ^-6")),
        *age(1200, put("c", 300)),
    )
    F(
        "plaque",
        *click,
        "scoreboard players operation #lieu mj_n = @s mj_km_id",
        f"execute if score {n('choix')} = #lieu mj_n {if_('vt', '1..')} run return run {call('plaque_dite')}",
        f"scoreboard players operation {n('choix')} = #lieu mj_n",
        put("vt", 200),
        call("plaque_vise"),
    )
    F(
        "plaque_vise",
        *[
            f"execute if score #lieu mj_n matches {m} run "
            + notice(
                here,
                "voix",
                who,
                grey(" va l'appeler "),
                gold(name),
                grey(". "),
                white("Touche encore cette plaque pour le dire."),
                short=[
                    grey("Elle s'appellerait "),
                    gold(name),
                    grey(" ? "),
                    white("Touche encore cette plaque pour le dire."),
                ],
            )
            for m, (name, _, _) in enumerate(NAMES, 1)
        ],
        done,
        near("block.wood.hit", 0.8, 0.6),
    )
    F(
        "plaque_dite",
        done,
        "kill @e[type=interaction,tag=mj_km_plaque]",
        f"execute if score {n('choix')} = {n('nom')} run {put('fin_nom', 1)}",
        f"execute unless score {n('choix')} = {n('nom')} run {put('fin_nom', 2)}",
        *[
            f"execute if score {n('choix')} matches {m} run " + title(alive, name, "", GOLD, 30)[j]
            for m, (name, _, _) in enumerate(NAMES, 1)
            for j in range(3)
        ],
        call("acte_19"),
    )
    help_(
        "plaques",
        [hint(white("trois indices parlent d'elle, et chacun écarte un nom."))],
        [*[call(f"trace_{j}") for j in (1, 2, 3)], call("ce_que_l_on_sait")],
        [when("nom", m, hint(white(f"elle s'appelle {name}."))) for m, (name, _, _) in enumerate(NAMES, 1)],
    )

    # ------------------------------------------------------------------ 19. the way back
    stages = g["retour"]  # where one starts again, where it comes from
    she = "@e[type=item_display,tag=mj_km_elle,limit=1]"
    F(
        "acte_19",
        put("e", 19),
        put("c", 0),
        put("h", 0),
        put("ht", 70),
        put("etape", 0),
        put("rac", 0),
        put("mus", 0),
        put("panne", 0),
        f"effect give {alive} blindness 3 0 true",
        sound(here, ours("choc"), 1, 0.7),
        gone("@e[tag=mj_km_haut]"),
        *k.reopen,
        *[fill(c, "mangrove_roots replace air") for c in g["rideaux_foret"]],
        *[fill(c, "spruce_log[axis=x] replace air") for c in g["troncs"]],
        f"tp {alive} {pos(stages[0][0])} 0 0",
        *title(here, "courez", "vers le train !", RED, 50),
        when(
            "fin_nom",
            1,
            says(here, "Une voix d'enfant", "C'est moi. Partez, vite : elle a entendu, elle aussi.", GOLD),
        ),
        when("fin_nom", 2, says(here, "Une voix d'enfant", "Ce n'est pas mon nom.", RED)),
        sound(here, ours("cri2")),
    )
    ways = lambda c, wide: f"x={c[0]},y=60,z={c[2] - wide},dx={c[3] - c[0]},dy=60,dz={2 * wide}"
    boxes = g["rideaux_foret"]
    aboard = f"x={cx + 10},y={FL + 0.5},z={TZ - 3},dx=61,dy=4,dz=6"
    F(
        "scene_19",
        f"execute if score {n('mus')} matches 0 run " + sound(alive, ours("poursuite"), 0.9),
        add("mus"),
        when("mus", "160..", put("mus", 0)),
        when("h", 0, add("ht", -1)),
        f"execute {if_('h', 0)} {if_('ht', '..0')} run {call('surgit_retour')}",
        f"execute {if_('h', 1)} as {she} at @s run {call('poursuit')}",
        *[
            f"execute {if_('etape', j)} if entity {also(free, ways(c, 4))} run {call('racines_cedent')}"
            for j, c in enumerate(boxes)
        ],
        *age(200, sound(alive, "block.wood.break", 1, 0.5, "^4 ^ ^3")),
        *age(420, at(also(free, "sort=random", "limit=1"), "eclair_ombre")),
        f"execute if entity {also(free, aboard)} run {call('acte_20')}",
    )
    F(
        "surgit_retour",
        put("h", 1),
        *[
            when(
                "etape",
                j,
                f"execute positioned {pos(back)} run summon item_display ~ ~ ~ "
                + creature(["mj_km_elle", "mj_km_chasseur"], "compteuse", 1.25),
            )
            for j, (_, back) in enumerate(stages)
        ],
        f"execute at {she} run " + near(ours("cri2"), 3, 0.9),
    )
    F(
        "racines_cedent",  # they give way under several hands; faster if she wants you to leave
        add("rac"),
        f"scoreboard players operation #q mj_n = {n('rac')}",
        "scoreboard players operation #q mj_n %= #10 mj_n",
        "execute if score #q mj_n matches 1 run " + sound(alive, "block.mangrove_roots.break", 1, 0.6),
        f"title {alive} actionbar " + SNBT(gold("Les racines cèdent...")),
        f"execute {if_('fin_nom', 1)} {if_('rac', '24..')} run return run {call('racines_ouvrent')}",
        when("rac", "44..", call("racines_ouvrent")),
    )
    F(
        "racines_ouvrent",
        put("rac", 0),
        *[when("etape", j, fill(c, "air replace mangrove_roots")) for j, c in enumerate(boxes)],
        add("etape"),
        sound(alive, "block.wood.break", 1, 0.5),
    )
    F(
        "rattrape",  # caught on the way: a few steps back, and it starts again from behind
        *[when("etape", j, f"tp @s {pos(front)} 0 0") for j, (front, _) in enumerate(stages)],
        "effect give @s blindness 2 0 true",
        gone("@e[type=item_display,tag=mj_km_elle]"),
        "tag @a remove mj_km_proie",
        put("h", 0),
        put("ht", 50),
        *title("@s", "", "relève-toi", RED, 20),
    )

    # ------------------------------------------------------------------ 20. three doors, and a desk
    F(
        "acte_20",
        put("e", 20),
        put("c", 0),
        put("h", 0),
        put("t20", HOLD),
        put("pf", 0),
        gone("@e[type=item_display,tag=mj_km_elle]"),
        "tag @a remove mj_km_proie",
        f"stopsound {here} master {ours('poursuite')}",
        "kill @e[type=interaction,tag=mj_km_pupitre]",
        *[
            line
            for j, (x, y, z) in enumerate(g["exits"], 1)
            for line in (
                f'summon interaction {x + 0.5} {y} {z + 1.2} {{Tags:["mj_km_ent","mj_km_porte"],width:1.4f,height:2f,response:1b}}',
                named("@e[type=interaction,tag=mj_km_porte,tag=!mj_km_su]", j),
                "tag @e[type=interaction,tag=mj_km_porte] add mj_km_su",
            )
        ],
        *title(here, "", "fermez les trois portes", RED, 50),
        tell(
            here,
            white("Une porte par wagon, puis le pupitre du conducteur. "),
            red("Elle est juste derrière."),
        ),
    )
    F(
        "scene_20",
        add("t20", -1),
        f"scoreboard players operation #q mj_n = {n('c')}",
        "scoreboard players operation #q mj_n %= #120 mj_n",
        f"execute if score #q mj_n matches 60 as {also(alive, aboard, 'sort=random', 'limit=1')} at @s run {call('fenetre')}",
        f"execute if score #q mj_n matches 0 as {also(alive, 'sort=random', 'limit=1')} at @s run "
        + near(ours("frappe"), 1.6, 0.8, "~ ~ ~-4"),
        when("t20", 300, sound(alive, ours("montee"), 0.7)),
        when("t20", "..0", call("elle_monte")),
    )
    F(
        "elle_monte",  # too slow: she was among you for a moment
        put("t20", HOLD // 2),
        at(alive, "eclair"),
        call("nuit_arret"),
        tell(here, red("Elle est montée. "), white("Le temps d'un cri, vous étiez un de trop.")),
    )
    F("nuit_arret", sound(alive, ours("cri1"), 0.8, 0.9), f"effect give {alive} darkness 4 0 true")
    F(
        "porte",  # as the door of a car
        *click,
        *[
            f"execute if score @s mj_km_id matches {j} run {line}"
            for j, c in enumerate(g["exits"], 1)
            for line in k.iron(c, "south", False)
        ],
        add("pf"),
        near("block.iron_door.close", 1.2, 0.6),
        tell(here, who, grey(" a fermé une porte. "), score("pf"), grey("/3")),
        done,
        "kill @s",
        when("pf", "3..", call("portes_closes")),
    )
    F(
        "portes_closes",
        put("t20", HOLD // 2),
        f"execute as {alive} unless entity @s[{aboard}] at @s run {call('dedans')}",
        f'summon interaction {pos(g["desk"])} {{Tags:["mj_km_ent","mj_km_manette"],width:1.3f,height:1.6f,response:1b}}',
        *title(here, "", "le pupitre !", GOLD, 40),
        sound(alive, ours("frappe"), 1, 0.7),
    )
    F(
        "dedans",  # nobody stays outside
        "tag @s remove mj_km_prise",
        "effect give @s blindness 1 0 true",
        f"tp @s {cx + 33.5} {FL + 1} {TZ + 0.5}",
    )
    F("manette", *click, done, "kill @s", call("depart_train"))
    F("depart_train", near("entity.minecart.riding", 1, 0.6), call("acte_21"))

    # ------------------------------------------------------------------ 21. the last ride
    up = FL + 1 + RIDE
    end = (cx + 46.5, up, TZ + 0.5)
    F(
        "acte_21",
        put("e", 21),
        put("c", 0),
        call("tait"),
        f"stopsound {here} master",
        "kill @e[tag=mj_km_pendue]",
        f"effect give {alive} blindness 3 0 true",
        *[marker((x, y, z), "mj_km_siege") for x, y, z, _ in g["starts"][:8]],
        at(alive, "monte_a_bord"),
        "kill @e[type=marker,tag=mj_km_siege]",
        *k.paysage,
        f"execute store result score {n('bord')} if entity {alive}",
    )
    F(
        "monte_a_bord",
        "tag @s remove mj_km_prise",
        "tp @s @e[type=marker,tag=mj_km_siege,sort=random,limit=1]",
        "execute at @s run kill @e[type=marker,tag=mj_km_siege,sort=nearest,limit=1,distance=..1]",
        "scoreboard players set @s mj_km_lampe 0",
    )
    F(
        "scene_21",
        at("@e[type=block_display,tag=mj_km_poteau]", "defile"),
        when("fin_nom", 1, call("fin_bonne")),
        when("fin_nom", 2, call("fin_autre")),
    )
    all_out = lambda c: age(c, f"execute as {alive} at @s run {call('sauve')}")
    child = lambda c, yaw: (
        f"execute positioned {pos(c)} run summon item_display ~ ~ ~ "
        + creature(["mj_km_seule"], "fille", 0.9, yaw)
    )
    voice = lambda c, text_, col="white": age(
        c, says(here, "Une voix d'enfant", text_, col), sound(here, ours("murmure1"), 0.4, 1.2)
    )
    aboard_ = [  # the seven others, one to a seat
        (m, x, y + RIDE, z, yaw) for m, (x, y, z, yaw) in enumerate(g["people"], 1)
    ]
    F(
        "fin_bonne",
        *age(
            2,
            child(end, 90),
            *[
                f"execute positioned {x} {y} {z} run summon item_display ~ ~ ~ "
                + figure(
                    ["mj_km_gens", f"mj_km_p{m}"], "femme_assise" if m in (4, 7) else "homme_assis", 1, yaw
                )
                for m, x, y, z, yaw in aboard_
            ],
        ),
        *age(70, *k.speaker("Ce train est direct jusqu'au matin.")),
        *voice(150, "Tu t'en es souvenu."),
        *[
            line
            for m, (name, _, _) in enumerate(NAMES, 1)
            for line in age(
                230,
                *[when("nom", m, x) for x in title(alive, name, "elle a un nom", GOLD, 50)],
            )
        ],
        *age(230, sound(alive, ours("boite"), 0.6)),
        *[
            line
            for m, (name, year) in enumerate(years, 1)
            for line in age(
                300 + 34 * m,
                gone(f"@e[tag=mj_km_p{m}]"),
                f"title {alive} times 0 24 8",
                f"title {alive} subtitle " + SNBT(white(f"{name}, {year}. {HOME[m - 1]}")),
                f'title {alive} title ""',
                sound(alive, "block.bell.use", 0.5, round(0.7 + 0.05 * m, 2)),
            )
        ],
        *voice(590, "C'est mon arrêt.", GOLD),
        *age(640, call("nuit_train")),
        *age(
            646,
            gone("@e[tag=mj_km_seule]"),
            f"execute positioned {pos(end)} positioned ~ ~.45 ~ run {display(['mj_km_laisse'], 'kokeshi', 0.75, 9)}",
        ),
        *age(660, call("jour_train")),
        *age(700, tell(here, grey("Voyageurs montés ce soir : "), score("bord"))),
        *age(750, tell(here, grey("Voyageurs à l'arrivée : "), score("bord"), grey(". Le compte est bon."))),
        *age(800, *title(here, "fin", "il ne manque personne", GOLD, 90)),
        *all_out(810),
        *age(960, call("nuit_train"), call("tait")),
        *age(1000, *k.speaker("Prochain arrêt dans onze minutes.", 0.8)),
        *age(1050, sound(alive, ours("rire1"), 0.5, 0.9, "^ ^ ^-10")),
        *age(1090, call("fin")),
    )
    victim = "@a[tag=mj_km_victime]"
    others = also(alive, "tag=!mj_km_victime")
    F("fin_autre_choisit", f"tag {also(alive, 'sort=random', 'limit=1')} add mj_km_victime")
    F(
        "fin_autre",
        *age(2, child(end, -90)),
        *age(70, *k.speaker("Merci de votre patience.")),
        *age(170, *k.speaker("Il y a un voyageur de trop.", 0.8)),
        *age(230, call("nuit_train"), sound(alive, ours("haleine"), 0.6, 0.7)),
        *age(236, gone("@e[tag=mj_km_seule]"), *k.inspects(33.2)),
        *age(246, call("jour_train"), sound(here, ours("friture"), 0.5)),
        *age(270, says(here, "Contrôleur", "Billets, s'il vous plaît.")),
        *age(340, call("fin_autre_choisit")),
        *age(
            342,
            tell(
                here,
                grey("Contrôleur : "),
                {"selector": victim, "color": RED},
                told(" ? Je n'ai personne à ce nom."),
            ),
        ),
        *age(420, call("nuit_train"), sound(alive, ours("choc"))),
        *age(
            424,
            gone("@e[tag=mj_km_ctrl]"),
            f"effect give {victim} blindness 3 0 true",
            f"execute as {victim} at @s run {call('oubliee')}",
        ),
        *age(450, call("jour_train")),
        *age(480, tell(others, grey("Voyageurs montés ce soir : "), score("bord")), add("bord", -1)),
        *age(530, tell(others, grey("Voyageurs à l'arrivée : "), score("bord", RED))),
        *age(560, tell(others, told("Tu essaies de te rappeler qui était assis là."))),
        *age(
            520,
            says(victim, "Une voix d'enfant", "Ils ne t'ont pas entendu crier.", RED),
            sound(victim, ours("rire3"), 0.8),
        ),
        *age(
            600,
            says(victim, "Une voix d'enfant", "À ton tour de compter.", RED),
            sound(victim, ours("montee"), 0.8),
        ),
        *age(670, *title(others, "fin", "une place est vide", PALE, 90)),
        *age(670, *title(victim, "fin", "ils t'ont déjà oublié", RED, 90)),
        *all_out(680),
        *age(700, at(victim, "eclair")),
        *age(840, call("fin")),
    )
    F(
        "oubliee",  # the same seat, in the train that never left
        f"tp @s ~ ~-{RIDE} ~",
        "tag @s remove mj_km_prise",
        "playsound entity.minecart.riding master @s ~ ~ ~ 0.6 0.5",
        f"execute at @s rotated ~ 0 positioned ^ ^ ^2.2 if block ~ ~ ~ #{NS}:km_vide run summon item_display ~ ~ ~ "
        + creature(["mj_km_seule"], "fille", 0.9),
        at("@e[type=item_display,tag=mj_km_seule]", "retourne"),
    )

    # ------------------------------------------------------------------ what one hears, what one has to do
    dreams = dict(
        bourg=[
            (ours("murmure1"), "~ ~ ~", 0.7, 1),
            (ours("murmure3"), "~ ~ ~", 0.8, 1),
            (ours("rire1"), "^ ^ ^-11", 0.8, 1),
            (ours("frappe"), "^7 ^1 ^4", 0.8, 0.9),
            ("block.wooden_door.open", "^-8 ^ ^5", 0.9, 0.6),
            ("block.wooden_door.close", "^8 ^ ^-5", 0.9, 0.6),
            ("block.decorated_pot.place", "^-6 ^ ^3", 0.8, 0.7),
            ("block.gravel.step", "^ ^ ^-4", 1, 0.7),
            (ours("pleurs2"), "^9 ^ ^-6", 0.6, 0.8),
            ("entity.cat.hiss", "^-7 ^ ^-7", 0.6, 0.6),
        ],
        clinique=[
            (ours("haleine"), "^ ^1.5 ^-1", 0.9, 0.9),
            (ours("os"), "^-4 ^2 ^-4", 0.8, 0.9),
            (ours("murmure2"), "~ ~ ~", 0.8, 0.9),
            ("block.iron_door.close", "^ ^ ^-10", 0.7, 0.6),
            ("block.wool.step", "^ ^ ^-3", 1, 0.6),
            ("block.wool.step", "^2 ^ ^-3", 1, 0.5),
            (ours("cri_loin"), "^8 ^ ^8", 0.5, 1.1),
            ("block.glass.break", "^-9 ^ ^4", 0.5, 0.6),
        ],
        arbre=[
            (ours("murmure1"), "~ ~ ~", 0.8, 0.9),
            (ours("murmure3"), "~ ~ ~", 0.8, 0.9),
            (ours("foule"), "~ ~ ~", 0.5, 0.8),
            (ours("rire3"), "^9 ^6 ^", 0.6, 0.8),
            (ours("pleurs1"), "^-8 ^4 ^-4", 0.6, 0.8),
            ("block.creaking_heart.idle", "^4 ^1 ^4", 1, 0.5),
            ("block.wood.break", "^ ^5 ^-5", 0.9, 0.5),
            ("block.chain.step", "^3 ^6 ^3", 1, 0.5),
        ],
    )
    for name, found in dreams.items():
        F(
            f"songe_{name}",
            f"execute store result score #alea mj_n run random value 1..{len(found) + 1}",
            *k.play(found),
            "scoreboard players set @s mj_km_suivi 100",
        )
    bar = k.bar
    at_scene = lambda scene, extra, *parts: (
        f"execute if score {n('e')} matches {scene} {extra}run return run " + bar(*parts)
    )
    goals = [
        at_scene("13..14", f"{if_('cg', 1)} ", red("À l'abri dans une maison, lampe éteinte")),
        at_scene(
            "13..14",
            f"{if_('cg', 0)} {if_('noirv', 0)} {if_('cgt', f'..{WARNED}')} ",
            red("Ils arrivent : une maison, sans lumière"),
        ),
        at_scene(13, "", white("Trouvez la maison où elle n'est jamais entrée")),
        at_scene(14, f"{if_('noirv', 1)} ", gold("Au bout de la rue, au nord : chez le médecin")),
        at_scene(14, f"{if_('tel', '0..1')} ", white("Un téléphone sonne dans une maison : décrochez")),
        at_scene(
            14,
            "",
            white("Éteignez la maison que la voix a désignée : "),
            score("faits"),
            white("/"),
            score("appels"),
        ),
        at_scene(15, f"{if_('pa', '1..2')} ", red("Ne la regarde pas")),
        at_scene(15, f"{if_('porte', 0)} ", white("Séparez-vous : une aile chacun")),
        at_scene(
            15,
            f"{if_('ecr', 1)} ",
            white("L'écran, les dossiers de l'autre aile, puis le bon rideau : "),
            score("tour4"),
            white(f"/{ROUNDS}"),
        ),
        at_scene(15, "", white("Attendez le prochain écran")),
        at_scene(16, f"{if_('cl16', '5..')} ", gold("Par la porte de derrière, suivez le chemin")),
        at_scene(16, "", white("Dans la chambre noire, regardez les photos")),
        *[
            f"execute if score {n('e')} matches 17 if entity @s[scores={{mj_km_nuit=1..}}] run return run "
            + bar(red("De la lumière, vite !"))
        ],
        at_scene(17, f"{if_('esc', 1)} ", gold("Montez, autour du tronc")),
        at_scene(
            17,
            "",
            white("Les lanternes, du premier disparu au dernier : "),
            score("suite5"),
            white(f"/{len(years)}   lampe "),
            {"score": {"name": "@s", "objective": "mj_km_charge"}, "color": GOLD},
            white(" %"),
        ),
        at_scene(18, "", white("Donnez-lui son nom")),
        at_scene(19, "", red("Cours vers le train !")),
        at_scene(20, f"{if_('pf', '3..')} ", gold("Le pupitre du conducteur, à l'avant !")),
        at_scene(20, "", red("Fermez les portes : "), score("pf"), white("/3")),
    ]
    return SimpleNamespace(
        closes=closes,
        goals=goals,
        load=[f"scoreboard players set #{v} mj_n {v}" for v in (2, 6, 10, 120)],
        prisons={"13..14": P["kura"], "17..18": P["cage"]},
        again={"13..14": (P["place"], 180), "17..18": (P["pied"], -45)},
        clicks=(
            "trace",
            "photo",
            "combine",
            "inter",
            "rideau",
            "cliche",
            "lampion",
            "plaque",
            "porte",
            "manette",
        ),
    )


assert BACK < SPLIT < FRONT < FENCE and UP > RIDE and Y < FL
