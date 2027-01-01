"""Races: a gate that opens, stages, falls back to the last stage, a clock and records.

The arena only knows who is in; it ends when the last player has left.

A race may be led by the rules of its game (boats, wings), which then offer: ``ready``, ``tick`` and ``load``, lines of
commands; ``rules``, the functions of a player; ``shared``, what does not depend on the map; ``cleared``, what to remove
between two races; ``FOLDS``, when who stops racing has something to put away first (functions « range » and « sort »).
"""

from types import SimpleNamespace

from jeux.liste import GAMES
from lobby.panneaux import RECORD
from moteur.arenes import BALCONY, HALLS, RACES, WELLS
from moteur.commun import DIM, NS, SC, SNBT, J, W, bar, leave, say
from moteur.regles import RULES, offer

LAST, SHARE = 1200, 30  # ticks left to the others once this percentage of the players is at the top
CLOCK = f"{NS}:course"
clock = lambda path="txt", col="#ffd65c": {"storage": CLOCK, "nbt": path, "interpret": True, "color": col}


MISS = "scoreboard players add @s mj_pr_faute 1"  # for the achievements (profil.py)


def race(site, g):
    """The functions of one race; what its arena does at each tick."""
    fn = site.fn
    i, checks, best = g["id"], g["checks"], g.get("best", "mj_record")
    words = g.get("words") or dict(
        go="GRIMPE !",
        hurry="vite, jusqu'au sommet",
        minute="Plus qu'une minute pour atteindre le sommet !",
        stage="étape",
        done="au sommet !",
    )
    racers = f"@a[tag=mj_vivant_{i},tag=!mj_arrive]"
    gate = "execute in {} run fill {} {} {} {} {} {} %s".format(DIM, *g["shutter"])
    F = lambda name, *lines: W(fn / f"{i}/{name}.mcfunction", "\n".join(lines) + "\n")
    zero = [f"scoreboard players set #{i}_{k} mj_n 0" for k in "taf"]
    walls, led = [gate], RULES[g.get("of", i)] if offer(g, "rules") else None
    if "behind" in g:  # closed behind as well: nobody goes round the other way during the countdown
        walls.append("execute in {} run fill {} {} {} {} {} {} %s".format(DIM, *g["behind"]))
    closed = [w % "pink_stained_glass" for w in walls]
    left = [led.cleared(g, DIM)] if offer(g, "cleared") else []
    F("pret", *zero, *closed, *left, f"schedule clear {NS}:{i}/sortie")
    F(
        "depart",
        *zero,
        *closed,
        f"tag @a[tag=mj_vivant_{i}] remove mj_arrive",
        f"scoreboard players set @a[tag=mj_vivant_{i}] mj_etape 0",
        f"team join mj_course @a[tag=mj_vivant_{i}]",
        *(led.ready(g) if led else []),
    )
    L = [f"scoreboard players add #{i}_t mj_n 1"]
    for n, (t, col, pitch) in {
        1: ("3", "red", "0.8"),
        20: ("2", "gold", "0.8"),
        40: ("1", "yellow", "0.8"),
        60: (words["go"], "green", "1.6"),
    }.items():
        L += [
            f"execute if score #{i}_t mj_n matches {n} as {racers} at @s run {x}" for x in say(t, col, pitch)
        ]
    F(
        "course",
        *L,
        *(f"execute if score #{i}_t mj_n matches 60 run " + w % "air" for w in walls),
        *(led.tick(g) if led else [f"execute as {racers} at @s run function {NS}:{i}/joueur"]),
        f"execute if score #{i}_t mj_n matches 80.. unless entity {racers} run return run function {NS}:{i}/termine",
        f"execute if score #{i}_f mj_n matches 1.. run return run function {NS}:{i}/compte",
        f"execute if score #{i}_a mj_n matches 1.. run function {NS}:{i}/part",
        # the arena stops by itself after some minutes: the last one is announced as well
        f"execute if score #{i}_f mj_n matches 0 if score #{i}_t mj_n matches {1200 * g['minutes'] - LAST - 40}.."
        f" run function {NS}:{i}/derniere",
    )
    F(
        "part",  # share of the players in the race, those who left aside, who are at the top
        f"execute store result score #n mj_n if entity {racers}",
        f"scoreboard players operation #n mj_n += #{i}_a mj_n",
        f"scoreboard players operation #u mj_n = #{i}_a mj_n",
        "scoreboard players operation #u mj_n *= #100 mj_n",
        "scoreboard players operation #u mj_n /= #n mj_n",
        f"execute if score #u mj_n matches {SHARE}.. run function {NS}:{i}/derniere",
    )
    F(
        "derniere",
        f"scoreboard players set #{i}_f mj_n {LAST}",
        f"title {racers} times 5 50 10",
        f"title {racers} subtitle " + SNBT({"text": words["hurry"], "color": "white"}),
        f"title {racers} title " + SNBT({"text": SC("dernière minute !"), "color": "#ffd65c", "bold": True}),
        f"tellraw @a[tag=mj_{i}] "
        + SNBT(
            [
                "",
                {"text": "⛩ ", "color": "#ff9ecf"},
                {"text": words["minute"], "color": "#ffd65c"},
            ]
        ),
        f"execute as @a[tag=mj_{i}] at @s run playsound block.bell.use master @s ~ ~ ~ 0.8 1.2",
    )
    F(
        "compte",
        f"scoreboard players remove #{i}_f mj_n 1",
        *[  # no title: they are in the middle of a jump
            f"execute if score #{i}_f mj_n matches {20 * k} as {racers} at @s"
            f" run playsound block.note_block.hat master @s ~ ~ ~ 1 {1.8 if k < 4 else 1.2}"
            for k in (30, 10, 5, 4, 3, 2, 1)
        ],
        f"execute if score #{i}_f mj_n matches ..0 run function {NS}:{i}/termine",
    )
    F(
        "perdu",  # once, for who is still climbing at the end: nothing catches those who fall any more
        "scoreboard players reset @s mj_etape",
        f"tp @s {BALCONY(g)}",
        "title @s times 5 50 15",
        "title @s subtitle " + SNBT({"text": "le temps est écoulé", "color": "white"}),
        "title @s title " + SNBT({"text": SC("perdu !"), "color": "#ff7a7a", "bold": True}),
        "execute at @s run playsound block.note_block.bass master @s ~ ~ ~ 1 0.7",
    )
    last = len(checks) - 1
    at = lambda k: f"execute if score @s mj_etape matches {k} if entity"
    landed = 'predicate {condition:"entity_properties",entity:"this",predicate:{flags:{is_on_ground:true}}}'
    if led:
        led.rules(g, F, dim=DIM, SC=SC, SNBT=SNBT, bar=bar, clock=clock, miss=MISS)
    elif g in WELLS:  # in the water: the next well; on anything else, once below the edge: again
        touch = "scoreboard players set #eau mj_n"
        player = [
            f"{touch} 0",
            f"execute if block ~ ~ ~ water run {touch} 1",
            # on the edge with a foot in the water: it counts
            *[
                f"execute if {landed} if block ~{a} ~-.5 ~{b} water run {touch} 1"
                for a in (0.3, -0.3)
                for b in (0.3, -0.3)
            ],
        ]
        player += [
            f"execute if score @s mj_etape matches {k} if score #eau mj_n matches 1 run return run function {NS}:{i}/"
            + ("arrivee" if k == last else f"suite_{k + 1}")
            for k in range(last + 1)
        ] + [
            f"{at(k)} @s[y=-64,dy={low + 63}] if {landed} run return run function {NS}:{i}/rate_{k}"
            for k, (*_, low) in enumerate(checks)
        ]
    else:
        player = [
            f"{at(k)} @s[y=-64,dy={low + 63}] run return run function {NS}:{i}/retour_{k}"
            for k, (*_, low) in enumerate(checks)
        ]
    for k, (a, b, c, yaw, _) in enumerate([] if led else checks):
        F(
            f"retour_{k}",
            f"tp @s {a + 0.5} {b} {c + 0.5} {yaw} 0",
            "execute at @s run playsound entity.player.splash master @s ~ ~ ~ 0.4 1.5",
            *([] if g in WELLS else [MISS]),
        )
        if g in WELLS:  # without a word, the same well again looks like a bug
            F(
                f"rate_{k}",
                f"tp @s {a + 0.5} {b} {c + 0.5} {yaw} 0",
                "title @s times 0 22 6",
                "title @s subtitle "
                + SNBT({"text": f"tu recommences le puits {k + 1} sur {last + 1}", "color": "white"}),
                "title @s title " + SNBT({"text": SC("raté !"), "color": "#ff7a7a", "bold": True}),
                "execute at @s run playsound block.note_block.bass master @s ~ ~ ~ 1 0.7",
                MISS,
            )
        if k and g in WELLS:
            F(
                f"suite_{k}",
                f"function {NS}:{i}/retour_{k}",
                "title @s times 3 30 8",
                "title @s subtitle " + SNBT({"text": g["names"][k], "color": "white"}),
                "title @s title "
                + SNBT({"text": SC(f"puits {k + 1} sur {last + 1}"), "color": g["hexa"], "bold": True}),
                f"execute at @s run function {NS}:{i}/etape_{k}",
            )
        elif k:
            # the whole landing, rim included: the body (0.6 wide) only has to touch the zone, which
            # starts at the height of the head of who sneaks, so not of who falls past it
            x, z, dx, dz = g["landings"][k]
            player.append(
                f"{at(k - 1)} @s[x={x + 0.3:.1f},y={b + 1.4:.1f},z={z + 0.3:.1f},dx={dx - 0.6:.1f},dy=0,dz={dz - 0.6:.1f}]"
                f" run return run function {NS}:{i}/etape_{k}"
            )
        if k:
            F(
                f"etape_{k}",
                f"scoreboard players set @s mj_etape {k}",
                f"function {NS}:{i}/temps",
                bar(
                    {"text": "⛩ ", "color": "#ff9ecf"},
                    {
                        "text": SC(words["stage"])
                        + (f" {k + 1} " if g in WELLS else f" {k} ")
                        + SC("sur")
                        + (f" {last + 1}" if g in WELLS else f" {last}"),
                        "color": "white",
                    },
                    {"text": "   ", "color": "gray"},
                    clock(),
                ),
                "playsound block.note_block.bell master @s ~ ~ ~ 1 1.4",
                "particle cherry_leaves ~ ~2 ~ 1 1 1 0 25",
            )
    if g not in WELLS and not led:
        x, y, z, r = g["finish"]
        player.append(  # standing anywhere on the summit
            f"execute if score @s mj_etape matches {last} positioned {x + 0.5} {y} {z + 0.5} if entity @s[distance=..{r}]"
            f" at @s unless entity @s[y=-64,dy={y + 63}] if {landed} run function {NS}:{i}/arrivee"
        )
    if not led:
        F("joueur", *player)
    F(
        "temps",  # ticks since the gate opened, as 1:03.25
        f"scoreboard players operation #u mj_n = #{i}_t mj_n",
        "scoreboard players remove #u mj_n 60",
        "scoreboard players operation #m mj_n = #u mj_n",
        "scoreboard players operation #m mj_n /= #1200 mj_n",
        "scoreboard players operation #s mj_n = #u mj_n",
        "scoreboard players operation #s mj_n /= #20 mj_n",
        "scoreboard players operation #s mj_n %= #60 mj_n",
        "scoreboard players operation #c mj_n = #u mj_n",
        "scoreboard players operation #c mj_n %= #20 mj_n",
        "scoreboard players operation #c mj_n *= #5 mj_n",
        f'data modify storage {CLOCK} a set value {{y:"",z:""}}',
        *[
            f"execute store result storage {CLOCK} a.{k} int 1 run scoreboard players get #{k} mj_n"
            for k in "msc"
        ],
        f'execute if score #s mj_n matches ..9 run data modify storage {CLOCK} a.y set value "0"',
        f'execute if score #c mj_n matches ..9 run data modify storage {CLOCK} a.z set value "0"',
        f"function {NS}:{i}/ecrit with storage {CLOCK} a",
    )
    F("ecrit", f'$data modify storage {CLOCK} txt set value "$(m):$(y)$(s).$(z)$(c)"')
    who = {"selector": "@s", "color": "white"}
    place = [
        {"score": {"name": "@s", "objective": "mj_place"}, "color": "#ffd65c", "bold": True},
        clock("rang"),
    ]
    F(
        "arrivee",
        "tag @s add mj_arrive",
        f"scoreboard players add #{i}_a mj_n 1",
        f"function {NS}:{i}/temps",
        # the same time as the one before: the same place
        f"execute if score #{i}_a mj_n matches 1 run scoreboard players set #{i}_du mj_n -1",
        f"execute unless score #{i}_du mj_n = #u mj_n run scoreboard players operation #{i}_ex mj_n = #{i}_a mj_n",
        f"scoreboard players operation #{i}_du mj_n = #u mj_n",
        f"scoreboard players operation @s mj_place = #{i}_ex mj_n",
        "scoreboard players operation @s mj_temps = #u mj_n",
        f'data modify storage {CLOCK} rang set value "e"',
        f'execute if score @s mj_place matches 1 run data modify storage {CLOCK} rang set value "er"',
        "title @s times 5 60 15",
        "title @s subtitle " + SNBT(["", *place, {"text": "  •  ", "color": "gray"}, clock()]),
        "title @s title " + SNBT({"text": SC(words["done"]), "color": g["hexa"], "bold": True}),
        f"tellraw @a[tag=mj_{i}] "
        + SNBT(
            ["", {"text": "⛩ ", "color": "#ff9ecf"}, who, {"text": " arrive ", "color": "gray"}, *place]
            + [{"text": " en ", "color": "gray"}, clock()]
        ),
        "playsound ui.toast.challenge_complete master @s ~ ~ ~ 0.7 1.2",
        "particle cherry_leaves ~ ~3 ~ 2 1 2 0 80",
        "particle end_rod ~ ~1 ~ 0.5 1 0.5 0.1 40",
        # unless: also true for whoever has no time yet
        f"execute unless score @s {best} <= @s mj_temps run function {NS}:{i}/perso",
        f"execute unless score #{i}_record mj_n <= @s mj_temps run function {NS}:{i}/record",
        # nothing to do at the bottom of a well: they watch the others
        *([f"function {NS}:{i}/regarde"] if g.get("flies") else []),
    )
    if g.get("flies"):
        F(
            "regarde",
            "gamemode spectator @s",
            *([f"function {NS}:{i}/range"] if offer(g, "FOLDS") else []),
            "scoreboard players set @s mj_tenu 0",
            f"execute if entity @s[tag=!mj_arrive] run tp @s {checks[0][0] + 0.5} {checks[0][1] + 2} {checks[0][2] + 0.5} 180 40",
            f"function {NS}:spectre/aide",
        )
    F(
        "perso",
        f"scoreboard players operation @s {best} = @s mj_temps",
        "tellraw @s " + SNBT({"text": "  Ton meilleur temps !", "color": g["hexa"]}),
    )
    F(
        "record",
        f"scoreboard players operation #{i}_record mj_n = @s mj_temps",
        f"data modify storage {CLOCK} {i} set from storage {CLOCK} txt",
        f'function {NS}:records/note {{jeu:"{i}"}}',
        f"tellraw @a[tag=mj_{i}] " + SNBT({"text": "  Nouveau record du serveur !", "color": "#ffd65c"}),
        "tag @s add mj_champion",
        # and in the lobby; who just came has no place yet
        f"execute as @a[tag=!mj_{i}] unless score @s mj_lieu matches 1.. run tellraw @s "
        + SNBT(
            [
                "",
                {"text": "⛩ ", "color": "#ff9ecf"},
                {"selector": "@a[tag=mj_champion,limit=1]", "color": "white"},
                {"text": " bat le record du serveur : ", "color": "gray"},
                {"text": f"{g['name']}, {g['map']} ", "color": g["hexa"]},
                clock(i),
            ]
        ),
        f"data modify entity @e[type=text_display,tag=mj_record_{i},limit=1] text set value "
        + SNBT(
            [RECORD, {"selector": "@a[tag=mj_champion,limit=1]", "color": "white"}, {"text": "  "}, clock(i)]
        ),
        "tag @s remove mj_champion",
    )
    F(
        "termine",
        f"function {NS}:phase/{i}_3",
        *left,
        f"tellraw @a[tag=mj_{i}] "
        + SNBT({"text": "Course finie, retour au hub dans 8 secondes.", "color": "gray"}),
        f"schedule function {NS}:{i}/sortie 160t",
    )
    F("sortie", f"execute as @a[tag=mj_{i},tag=mj_vivant_{i}] at @s run {leave}")
    return [f"execute if score #{i}_p mj_n matches 2 run function {NS}:{i}/course"]


def race_clock(site, i):
    """During a race, the bar counts the time up, then the last minute down, and those who arrived."""
    fn = site.fn
    L = [
        f"scoreboard players operation #{i}_vie mj_n = #{i}_a mj_n",
        f"scoreboard players operation #s mj_n = #{i}_t mj_n",
        "scoreboard players remove #s mj_n 60",
        "execute if score #s mj_n matches ..0 run scoreboard players set #s mj_n 0",
        f"execute if score #{i}_f mj_n matches 1.. run scoreboard players operation #s mj_n = #{i}_f mj_n",
        f"execute if score #{i}_f mj_n matches 1.. run scoreboard players add #s mj_n 19",  # rounded up
        "scoreboard players operation #s mj_n /= #20 mj_n",
        "scoreboard players operation #m mj_n = #s mj_n",
        "scoreboard players operation #m mj_n /= #60 mj_n",
        "scoreboard players operation #s mj_n %= #60 mj_n",
        f"effect give @a[tag=mj_vivant_{i}] saturation 2 0 true",  # hungry players cannot sprint
    ]
    W(fn / f"{i}/horloge.mcfunction", "\n".join(L) + "\n")
    return [f"execute if score #{i}_p mj_n matches 2 run function {NS}:{i}/horloge"]


def courses(site):
    """All the races, and what they need when the data pack is loaded."""
    arena_tick, charge, fn, pack = site.arena_tick, site.charge, site.fn, site.pack
    kit = SimpleNamespace(
        dim=DIM,
        data=lambda path, content: W(pack / f"data/{NS}/{path}", J(content)),
        write=lambda path, *lines: W(fn / f"{path}.mcfunction", "\n".join(lines) + "\n"),
    )
    led = [g for g in GAMES if g in RACES and offer(g, "rules")]
    for g in led:
        offer(g, "shared")(kit)
    for g in RACES:
        arena_tick[g["id"]] += race(site, g)
    charge += [
        *(f"scoreboard objectives add {k} dummy" for k in ("mj_etape", "mj_place", "mj_temps", "mj_record")),
        *(f"scoreboard objectives add {g['best']} dummy" for g in RACES if "best" in g),
        *(line for base in led for g in HALLS(base) for line in offer(g, "load")(g)),
        *(f"scoreboard players set #{n} mj_n {n}" for n in (2, 3, 4, 5, 20, 50, 100, 160, 1000, 1200)),
        "team add mj_course",
        "team modify mj_course collisionRule never",  # nobody pushes anybody off
    ]
