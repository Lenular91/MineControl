"""What the data pack does at each tick and each second, and when it is loaded."""

from jeux.liste import ALL, GAMES
from lobby import profil
from lobby.panneaux import TURN
from moteur import numeros, veille
from moteur.arenes import AREA, BASE_OF, HALLS, LATE_JOIN, LOOK_FROM, RACES
from moteur.commun import BED, DIM, GR, NS, OUT, SNBT, SPAWN, J, W
from moteur.regles import offer
from moteur.sortie import WATCH, WATCHING


def debut(site):
    """The lobby: who falls, the icons that turn."""
    tick = site.tick
    tick += [
        "# Hub: bring back who falls, turn the icons, open the game window",
        f"execute in minecraft:overworld as @a[x=-150,y=-64,z=-150,dx=300,dy=140,dz=300] run tp @s {SPAWN} 180 0",
        *(
            f"execute if score #t mj_n matches {k} in minecraft:overworld if entity @a[distance=0..]"
            f" as @e[type=item_display,tag=mj_tourne_hub] at @s run tp @s ~ ~ ~ ~{3 * TURN} ~"
            for k in range(2, 20, TURN)
        ),
    ]


def arenes(site):
    """Who is where: the way out, the spectators, in and out of an arena."""
    arena_tick, charge, fn, tick = site.arena_tick, site.charge, site.fn, site.tick
    tick += ["# Arenas: a way out in the last slot, and respawn on the balcony"]
    tick += [
        # in a duel it can be moved, or thrown away: an inventory is short there
        f"execute in {DIM} as @a[distance=0..,tag=!mj_pv] unless items entity @s hotbar.8 {OUT} run item replace entity @s hotbar.8 with {BED}"
    ]
    tick += [
        "# Spectators stay around their arena: the game itself can take them to the lobby, through a player's eyes",
        f"execute in minecraft:overworld as @a[distance=0..,{WATCH}] in {DIM} run function {NS}:spectre/rappel",
        # the plugin of the lobby takes back an operator's right to fly a tick after they left: they would fall
        f"execute in {DIM} as @a[distance=0..,{WATCH}] unless predicate {NS}:vole run function {NS}:spectre/vole",
        f"execute in {DIM} as @a[distance=0..,{WATCHING}] at @s run function {NS}:spectre/tick",
    ]
    # « mj_hub » marks who is in no arena: one tag to read, whatever the number of the arenas
    ZONE = lambda g: f"@s[x={g['x'] - AREA(g)},y=-64,z={-AREA(g)},dx={2 * AREA(g)},dy=380,dz={2 * AREA(g)}]"
    tick += [
        f"execute in minecraft:overworld as @a[distance=0..,tag=!mj_hub] run function {NS}:sort",
        f"execute in {DIM} as @a[distance=0..,tag=mj_hub] run function {NS}:arene/arrivee",
    ]
    W(fn / "arene/aucune.mcfunction", "".join(f"tag @s remove mj_{g['id']}\n" for g in ALL))
    W(
        fn / "arene/arrivee.mcfunction",
        "".join(f"execute if entity {ZONE(g)} run return run function {NS}:entre/{g['id']}\n" for g in ALL),
    )
    for g in ALL:
        arena_tick[g["id"]].append(  # straight from an arena to another: taken in at the next tick
            f"execute in {DIM} as @a[distance=0..,tag=mj_{g['id']},tag=!mj_hub] unless entity {ZONE(g)}"
            " run tag @s add mj_hub"
        )
        W(
            fn / f"entre/{g['id']}.mcfunction",
            "\n".join(
                [f"execute if entity @s[tag=mj_{g['id']}] run return run tag @s remove mj_hub"]
                + ["scoreboard players set @s mj_sol 5"]
                + [f"function {NS}:arene/aucune", "tag @s remove mj_hub"]
                + ["scoreboard players reset @s mj_va", "scoreboard players reset @s mj_va_t"]
                + [veille.wake(NS, g["id"])]  # who came by the command of the arena
                + [
                    f"tag @s add mj_{g['id']}",
                    "spawnpoint @s {} {} {} {} {}".format(*g["wait"], *LOOK_FROM(g)),
                ]
            )
            + "\n",
        )
    W(
        fn
        / "arene/panne.mcfunction",  # back after a crash: what the plugin of the arenas does when somebody leaves
        "scoreboard players set @s mj_lieu 0\nattribute @s attack_damage base set 1\n"
        + "".join(f"tag @s remove mj_vivant_{g['id']}\n" for g in ALL),
    )
    W(
        fn / "sort.mcfunction",
        "\n".join(
            [
                f"execute if entity @s[tag=mj_{g['id']}] run function {NS}:{g['id']}/sort"
                for g in LATE_JOIN + [o for o in RACES if offer(o, "FOLDS")]
            ]
            + [f"function {NS}:arene/aucune", "tag @s add mj_hub"]
            + [f"execute unless score @s mj_lieu matches 0.. run function {NS}:arene/panne"]
            + ["tag @s remove mj_arrive", "execute if entity @s[team=mj_course] run team leave @s"]
            + ["spawnpoint @s 0 101 9 180 0", f"clear @s {OUT}", "scoreboard players reset @s mj_retour"]
        )
        + "\n",
    )
    tick += [
        "# Going back to the hub",
        f"execute as @a[scores={{mj_retour=1..}}] at @s run function {NS}:retour/tick",
    ]
    tick += [
        "# Bars and player counts, once a second",
        "scoreboard players add #t mj_n 1",
        f"execute if score #t mj_n matches 20.. run function {NS}:seconde",
        *(
            f"execute if score #t mj_n matches {k} in minecraft:overworld if entity @a[distance=0..]"
            f" as @e[type=mannequin,tag=mj_pnj] at @s run function {NS}:pnj/regarde"
            for k in (1, 5, 9, 13, 17)
        ),
        "# The arenas that are awake",
        f"execute if score #eveillees mj_n matches 1.. run function {NS}:arene/tic",
    ]
    charge += [
        "scoreboard objectives add mj_depart dummy",
        "scoreboard objectives add mj_secret dummy",
        "scoreboard objectives add mj_sol dummy",
        "scoreboard objectives add mj_clic dummy",
        "scoreboard objectives add mj_retour dummy",
        "scoreboard objectives add mj_tenu dummy",
        "scoreboard objectives add mj_n dummy",
        "scoreboard objectives add mj_rang dummy",
        "scoreboard objectives add mj_yaw dummy",
        "scoreboard objectives add mj_lieu dummy",
        "execute unless entity @a run scoreboard players reset * mj_lieu",  # who was in an arena when the server died
        "scoreboard objectives add mj_tab dummy",
        "scoreboard objectives setdisplay list mj_tab",
        # Operators would read every order MineControl gives; the console still shows them
        *(f"execute in {d} run gamerule send_command_feedback false" for d in ("minecraft:overworld", DIM)),
    ]


def reveillees(site):
    """The tick of the arenas that are awake."""
    arena_tick, fn = site.arena_tick, site.fn
    W(
        fn / "arene/tic.mcfunction",
        "\n".join(
            ["execute as @e[type=item_display,tag=mj_spin] at @s run tp @s ~ ~ ~ ~3 ~"]
            + [
                f"execute if score #{i}_veille mj_n matches 1.. run function {NS}:arene/{i}_tic"
                for i in arena_tick
            ]
            # The creatures of the horror games walk by themselves when a game moves them (sculpture.py)
            + [f"execute as @e[type=item_display,tag=mj_mo] at @s run function {NS}:modele/tic"]
        )
        + "\n",
    )
    for k, (i, own) in enumerate(arena_tick.items(), 1):  # each second, but not all in the same tick
        own.insert(0, f"execute if score #t mj_n matches {k % 20} run function {NS}:arene/{i}_sec")
        W(fn / f"arene/{i}_tic.mcfunction", "\n".join(own) + "\n")


MAY_FLY = "nbt={abilities:{mayfly:1b}}"


def seconde(site):
    """What is the same everywhere: the right to fly, the spectators, the arenas that are awake."""
    fn, sec = site.fn, site.sec
    W(fn / "sol.mcfunction", "gamemode survival @s\ngamemode adventure @s\n")
    sec += [
        "scoreboard players set #t mj_n 0",
        # The right to fly of the lobby: who flies loses it now. Reading it means reading all of a player, a fifth of a
        # millisecond: only those who have just come, then everybody from time to time.
        f"execute in {DIM} as @a[distance=0..,gamemode=adventure,predicate={NS}:vole]"
        f" unless items entity @s armor.chest elytra run function {NS}:sol",
        f"execute in {DIM} as @a[distance=0..,gamemode=adventure,scores={{mj_sol=1..}},{MAY_FLY}] run function {NS}:sol",
        "scoreboard players remove @a[scores={mj_sol=1..}] mj_sol 1",
        "scoreboard players add #sol mj_n 1",
        f"execute if score #sol mj_n matches 10.. in {DIM} as @a[distance=0..,gamemode=adventure,{MAY_FLY}]"
        f" run function {NS}:sol",
        "execute if score #sol mj_n matches 10.. run scoreboard players set #sol mj_n 0",
        f"execute in {DIM} as @a[distance=0..,{WATCHING}] unless score @s mj_tenu matches 1.."
        f" unless score @s mj_retour matches 1.. run function {NS}:spectre/aide",
        *[
            f"execute in minecraft:overworld run bossbar set {NS}:hub_{k} players @a[distance=0..]"
            for k in (1, 2)
        ],
        *site.duel_sec,
        # what a crash left: each arena once, then only those that are awake
        f"execute if score #reprise mj_n matches 1 run function {NS}:arene/reprise",
        f"execute if score #eveillees mj_n matches 1.. run function {NS}:arene/seconde",
    ]


# The player list says what each one is doing, in place of a number
status = lambda *parts: (
    "scoreboard players display numberformat @s mj_tab fixed "
    + SNBT(["", *({"text": text, "color": color} for text, color in parts)])
)
named = lambda g: (
    ("● ", g["color"]),
    (next(o["name"] for o in GAMES if o["id"] == BASE_OF(g)), g["color"]),
)
STATES = (("0..1", " en attente", "#ffd65c"), ("2..3", " en jeu", "#9be37a"))


def statuts(site):
    """The player list says what each one is doing; then the seconds of the arenas."""
    arena_sec, fn, sec = site.arena_sec, site.fn, site.sec
    W(
        fn / "statut.mcfunction",
        "scoreboard players set @s mj_tab 0\n"
        f"execute unless score @s mj_lieu matches 1.. run return run {status(('au hub', GR))}\n"
        + "\n".join(veille.of(NS, "@s mj_lieu", f"function {NS}:arene/statut"))
        + "\n",
    )
    W(fn / "arene/statut.mcfunction", f"$function {NS}:arene/$(i)_statut\n")
    for g in ALL:
        W(
            fn / f"arene/{g['id']}_statut.mcfunction",
            f"execute if score @s mj_lieu matches {numeros.WATCHING} run return run {status(*named(g), (' regarde', GR))}\n"
            + "".join(
                f"execute if score #{g['id']}_p mj_n matches {when} run return run "
                + status(*named(g), (words, color))
                + "\n"
                for when, words, color in STATES
            ),
        )
    sec.append(f"execute as @a run function {NS}:statut")
    # In the lobby a game counts the players of all its rooms
    totals = [
        line
        for g in GAMES
        for line in (
            f"scoreboard players operation #{g['id']}_tout mj_n = #{g['id']} mj_n",
            *[f"scoreboard players operation #{g['id']}_tout mj_n += #{o['id']} mj_n" for o in HALLS(g)[1:]],
        )
    ]
    W(
        fn / "arene/seconde.mcfunction",
        "\n".join(
            ["scoreboard players set #eveillees mj_n 0"]
            + [
                f"execute if score #{i}_veille mj_n matches 1.. run scoreboard players add #eveillees mj_n 1"
                for i in arena_sec
            ]
            + totals
        )
        + "\n",
    )
    W(
        fn / "arene/reprise.mcfunction",
        "scoreboard players set #reprise mj_n 0\n"
        + "".join(
            f"execute unless score #{i}_veille mj_n matches 1.. run function {NS}:arene/{i}_sec\n"
            for i in arena_sec
        )
        + "scoreboard players set #eveillees mj_n 1\n",  # « arene/seconde » comes next, for the totals
    )
    for i, own in arena_sec.items():
        own.append(profil.second(NS, site.played[i]))
        W(fn / f"arene/{i}_sec.mcfunction", "\n".join(own) + "\n")


def fin(site):
    """The lists that every step completed."""
    charge, fn, pack, sec, tick = site.charge, site.fn, site.pack, site.sec, site.tick
    charge += site.sleep  # last: it needs the numbers and the places of the players
    W(fn / "charge.mcfunction", "\n".join(charge) + "\n")
    W(fn / "seconde.mcfunction", "\n".join(sec) + "\n")
    W(pack / "data/minecraft/tags/function/load.json", J({"values": [f"{NS}:charge"]}))
    W(fn / "tick.mcfunction", "\n".join(tick) + "\n")
    # MineControl reads the numbers of the arenas here: those of its own files may be other ones
    W(
        pack / "minecontrol.json",
        J({"revision": site.REVISION, "arenas": [[g["id"], BASE_OF(g)] for g in ALL]}),
    )
    W(pack / "data/minecraft/tags/function/tick.json", J({"values": [f"{NS}:tick"]}))
