"""TNT Run: the block under the feet lights up, then goes."""

from moteur.commun import DIM, NS, W, say


def simple(site, tnt):
    """The light under the feet, then the hole."""
    arena_tick, fn = site.arena_tick, site.fn
    X, H2 = tnt["x"], tnt["half"]
    BOX = f"x={X - H2 - 1},y=77,z={-H2 - 1},dx={2 * H2 + 2},dy=40,dz={2 * H2 + 2}"
    arena_tick[tnt["id"]] += [
        "# TNT Run: the block under the feet lights up, then goes",
        f"execute in {DIM} as @a[{BOX},gamemode=survival] at @s run function {NS}:tnt/joueur",
        "scoreboard players reset @a[gamemode=!survival] mj_depart",
        "execute as @e[type=marker,tag=mj_tnt] at @s run function minijeux:tnt/bloc",
    ]
    L = ["scoreboard players add @s mj_depart 1"]
    for n, (t, c, p) in {
        1: ("3", "red", "0.8"),
        20: ("2", "gold", "0.8"),
        40: ("1", "yellow", "0.8"),
        60: ("COURS !", "green", "1.6"),
    }.items():
        L += [f"execute if score @s mj_depart matches {n} run {x}" for x in say(t, c, p)]
    L += [f"execute if score @s mj_depart matches 60.. positioned ~ ~-0.3 ~ run function {NS}:tnt/sol"]
    W(fn / "tnt/joueur.mcfunction", "\n".join(L) + "\n")
    near = [
        (0, 0),
        (0.3, 0),
        (-0.3, 0),
        (0, 0.3),
        (0, -0.3),
        (0.3, 0.3),
        (0.3, -0.3),
        (-0.3, 0.3),
        (-0.3, -0.3),
    ]
    p = lambda a, b: f"~{a or ''} ~ ~{b or ''}"
    W(
        fn / "tnt/sol.mcfunction",
        "# The block under the middle of the player; at an edge, the one holding them\n"
        + "\n".join(
            [
                f"execute positioned {p(a, b)} unless block ~ ~ ~ air run return run function {NS}:tnt/touche"
                for a, b in near
            ]
        )
        + "\n",
    )
    W(
        fn / "tnt/touche.mcfunction",
        f"execute if block ~ ~ ~ tnt align xyz positioned ~.5 ~.5 ~.5 run function {NS}:tnt/allume\n",
    )
    W(
        fn / "tnt/allume.mcfunction",
        "setblock ~ ~ ~ shroomlight\nsummon marker ~ ~ ~ {Tags:[mj_tnt]}\nplaysound block.note_block.hat block @a[distance=..12] ~ ~ ~ 0.4 1.6\n",
    )
    W(
        fn / "tnt/bloc.mcfunction",
        "scoreboard players add @s mj_depart 1\nexecute if score @s mj_depart matches 7.. if block ~ ~ ~ shroomlight run particle flame ~ ~ ~ 0.3 0.3 0.3 0.02 6\nexecute if score @s mj_depart matches 7.. if block ~ ~ ~ shroomlight run setblock ~ ~ ~ air\nexecute if score @s mj_depart matches 7.. run kill @s\n",
    )


def profile(g, kit):
    """What the profile of a player keeps of a game that ends (lobby/profil.py)."""
    return [
        kit.most("mj_pr_t"),
        kit.feast,
        f"execute if score @s mj_pr_t matches 120.. run {kit.give('volcan')}",
    ]
