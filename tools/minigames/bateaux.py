"""The boat race: what it adds to the rules of a race (« race » in build.py), on the ice of its six tracks.

Everybody drives a boat of their own, which nothing breaks. Who gets out of it, takes the one of somebody
else or falls in the lake comes back to the last gate, in a new one: it is also the way out of a corner.
A stage of the race is a gate; the first gate is the line, crossed at the end of each lap.
What does not depend on the track is written once, in the folder « bateau »: races on two tracks share it.
"""

MOUNT = 10  # tick of the countdown when the boats come: after the teleport of the arena
WOODS = "cherry oak spruce birch jungle acacia dark_oak mangrove pale_oak".split()
TYPE = "type=#minecraft:boat"
HOLD = "minijeux:ba"


def players(g):
    return f"@a[tag=mj_vivant_{g['id']},tag=!mj_arrive]"


def load(g):
    return [
        "scoreboard objectives add mj_ba dummy",
        *counters(g["id"], len(g["checks"])),
        f"scoreboard players set #bois mj_n {len(WOODS)}",
    ]


def counters(i, gates):
    """For laps_of: the gates of a lap, and how many players came by each of them, « #5 » for the fifth."""
    return [
        "scoreboard objectives add mj_ba_rang dummy",
        f"scoreboard objectives add mj_passe_{i} dummy",
        f"scoreboard players set #portes_{i} mj_n {gates}",
    ]


def cleared(g, dim):
    """The boats of this track only: others may be racing on another one."""
    w = g["half"]
    box = f"x={g['x'] - w},y=0,z={-w},dx={2 * w},dy=300,dz={2 * w}"
    return f"execute in {dim} run kill @e[{TYPE},tag=mj_ba,{box}]"


def ready(g):
    """At the start of a race: a number for each boat, and nobody at any gate yet."""
    return [
        "scoreboard players set #ba mj_n 0",
        f"execute as {players(g)} run function minijeux:bateau/numero",
        f"scoreboard players reset * mj_passe_{g['id']}",
    ]


def tick(g):
    """Each tick, for those who race: called instead of the « joueur » of the other races."""
    i, on = g["id"], players(g)
    return [
        f"execute if score #{i}_t mj_n matches {MOUNT} as {on} at @s run function minijeux:bateau/embarque",
        f"execute if score #{i}_t mj_n matches {MOUNT + 1}.. as {on} at @s run function minijeux:{i}/joueur",
        "function minijeux:bateau/vides",
    ]


def shared(F, dim):
    """The boats themselves, whatever the track."""
    F("numero", "scoreboard players add #ba mj_n 1", "scoreboard players operation @s mj_ba = #ba mj_n")
    F(
        "embarque",
        "ride @s dismount",
        "scoreboard players operation #b mj_n = @s mj_ba",
        "scoreboard players operation #b mj_n %= #bois mj_n",
        *(
            f"execute if score #b mj_n matches {k} run summon minecraft:{wood}_boat ~ ~ ~"
            " {Tags:[mj_ba,mj_ba_neuf],Invulnerable:1b}"
            for k, wood in enumerate(WOODS)
        ),
        "tp @e[tag=mj_ba_neuf,limit=1] ~ ~ ~ ~ 0",
        "scoreboard players operation @e[tag=mj_ba_neuf,limit=1] mj_ba = @s mj_ba",
        "ride @s mount @e[tag=mj_ba_neuf,limit=1]",
        "tag @e[tag=mj_ba_neuf] remove mj_ba_neuf",
    )
    F(
        "vides",
        f"execute in {dim} run tag @e[{TYPE},tag=mj_ba,distance=0..] add mj_ba_vide",
        "execute as @a[tag=!mj_arrive] on vehicle run tag @s remove mj_ba_vide",
        f"execute in {dim} run kill @e[{TYPE},tag=mj_ba_vide,distance=0..]",
    )


def rules(g, F, *, dim, SC, SNBT, bar, clock, miss):
    i, checks, boxes = g["id"], g["checks"], g["boxes"]
    n = len(checks)
    call = lambda name: f"function minijeux:{i}/{name}"
    ride = "function minijeux:bateau/embarque"
    low = checks[0][4]
    cross = []
    # the next gate, or the one after it: a hiccup of the connection may jump over a gate
    for further, name in ((1, "passe"), (2, "saute")):
        for k in range(n):
            x1, z1, x2, z2 = boxes[(k + further) % n]
            cross.append(
                f"execute if score #g mj_n matches {k} if entity"
                f" @s[x={x1},y={checks[0][1]},z={z1},dx={x2 - x1},dy=2,dz={z2 - z1}] run return run {call(name)}"
            )
    F("saute", call("passe"), f"execute if entity @s[tag=!mj_arrive] run {call('passe')}")
    F(
        "joueur",
        "scoreboard players operation #b mj_n = @s mj_ba",
        "scoreboard players set #ok mj_n 0",
        "execute on vehicle if score @s mj_ba = #b mj_n run scoreboard players set #ok mj_n 1",
        f"execute if score #ok mj_n matches 0 run return run {call('retour')}",
        f"execute if entity @s[y=-64,dy={low + 63}] run return run {call('retour')}",
        "scoreboard players operation #g mj_n = @s mj_etape",
        f"scoreboard players operation #g mj_n %= #portes_{i} mj_n",
        *cross,
    )
    F(
        "retour",
        f"execute if score #{i}_t mj_n matches ..59 at @s run return run {ride}",
        miss,
        "scoreboard players operation #g mj_n = @s mj_etape",
        f"scoreboard players operation #g mj_n %= #portes_{i} mj_n",
        *(
            f"execute if score #g mj_n matches {k} run tp @s {x + 0.5} {y} {z + 0.5} {yaw} 0"
            for k, (x, y, z, yaw, _) in enumerate(checks)
        ),
        f"execute at @s run {ride}",
        "execute at @s run playsound entity.player.splash master @s ~ ~ ~ 0.4 1.5",
    )
    laps_of(g, F, n, SC=SC, SNBT=SNBT, bar=bar, clock=clock)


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
