"""Races of several laps: the lap of each player, and what the bar says of it."""

HOLD = "minijeux:ba"


def counters(i, gates):
    """For laps_of: the gates of a lap, and how many players came by each of them, « #5 » for the fifth."""
    return [
        "scoreboard objectives add mj_ba_rang dummy",
        f"scoreboard objectives add mj_passe_{i} dummy",
        f"scoreboard players set #portes_{i} mj_n {gates}",
    ]


def laps_of(g, F, n, *, SC, SNBT, bar, clock):
    """The laps of a race, « n » gates each: what a gate brings, and who came by it before (« counters »)."""
    i, laps = g["id"], g["laps"]
    call = lambda name: f"function minijeux:{i}/{name}"
    told = lambda t, sub: [
        "title @s times 3 25 8",
        "title @s subtitle " + SNBT({"text": sub, "color": "white"}),
        "title @s title " + SNBT({"text": SC(t), "color": g["hexa"], "bold": True}),
    ]
    F(
        "passe",
        "scoreboard players add @s mj_etape 1",
        f"execute if score @s mj_etape matches {laps * n}.. run return run {call('arrivee')}",
        f"execute store result storage {HOLD} a.etape int 1 run scoreboard players get @s mj_etape",
        f"{call('rang')} with storage {HOLD} a",
        call("temps"),
        "scoreboard players operation #l mj_n = @s mj_etape",
        f"scoreboard players operation #l mj_n /= #portes_{i} mj_n",
        "scoreboard players add #l mj_n 1",
        f"execute if score @s mj_ba_rang matches 1 run {call('annonce_1')}",
        f"execute if score @s mj_ba_rang matches 2.. run {call('annonce_2')}",
        "playsound block.note_block.bell master @s ~ ~ ~ 1 1.4",
        *(
            f"execute if score @s mj_etape matches {lap * n} run {call(f'tour_{lap + 1}')}"
            for lap in range(1, laps)
        ),
    )
    F(  # how many came by here before, at this point of the race
        "rang",
        f"$scoreboard players add #$(etape) mj_passe_{i} 1",
        f"$scoreboard players operation @s mj_ba_rang = #$(etape) mj_passe_{i}",
    )
    for name, after in (("annonce_1", "er"), ("annonce_2", "e")):
        F(
            name,
            bar(
                {"text": "⛩ ", "color": "#ff9ecf"},
                {"score": {"name": "@s", "objective": "mj_ba_rang"}, "color": "#ffd65c", "bold": True},
                {"text": after, "color": "#ffd65c"},
                {"text": "   " + SC("tour") + " ", "color": "gray"},
                {"score": {"name": "#l", "objective": "mj_n"}, "color": "white"},
                {"text": f" {SC('sur')} {laps}   ", "color": "gray"},
                clock(),
            ),
        )
    for lap in range(2, laps + 1):
        F(
            f"tour_{lap}",
            *told("dernier tour !" if lap == laps else f"tour {lap}", f"tour {lap} sur {laps}"),
            "playsound entity.player.levelup master @s ~ ~ ~ 0.7 1.4",
            "particle cherry_leaves ~ ~2 ~ 2 1 2 0 40",
        )
