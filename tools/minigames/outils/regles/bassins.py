"""Diving into the pool of the others to score: what Shiro (tours.py) and The Towers (towers.py) share.

A dive is a point for the team, and the diver is back home with all they carry. Alone, or with friends of the same
team, it is a race: a few dives into the pool on the other side.
"""

from outils.regles.duels import DIM, GREEN, SHIELD

DIVES = 3  # for the challenge
LID = "pink_stained_glass"  # over a pool that is closed


def dives(d, short, again, closed=0):
    """Writes the functions of the pools and returns the lines to run each tick. short: for the records; again: told
    to a diver of the challenge; closed: seconds during which a pool takes nobody after a point."""
    F, n, call, i, g = d.F, d.n, d.call, d.i, d.g
    d.against_the_clock(
        short,
        (
            f"plonge {DIVES} fois dans le bassin d'en face, le plus vite possible !",
            f"à vous tous, {DIVES} plongeons dans le bassin d'en face, le plus vite possible !",
        ),
        [f"scoreboard players set {n('reste')} {DIVES}"],
        [],
        f"{DIVES} plongeons !",
        "Le chrono repart : encore une fois !",
    )
    F("marque", "# the game goes on: only the diver is back home")
    pools = ["x={},y={},z={},dx=4,dy=1,dz=4".format(*b["pool"]) for b in g["bases"]]
    diver = lambda t: f"@a[tag=mj_{i},tag=mj_pv,tag=!mj_pv_mort,tag=!mj_pv_tombe,scores={{mj_eq={t.n}}}"
    for t in d.teams:
        other = 3 - t.n
        F(
            f"plonge_{t.n}",  # as who fell into the pool of the others
            f"execute unless score {n('p')} matches 2 run return 0",  # somebody just won
            f"execute {d.alone} run return run {call('defi_plonge')}",
            *([f"execute if score {n(f'clos_{other}')} matches 1.. run return 0"] if closed else []),
            call(f"point_{t.n}"),
            f"execute if score {n('p')} matches 2 run {call('rentre')}",
            *([f"execute if score {n('p')} matches 2 run {call(f'ferme_{other}')}"] if closed else []),
        )
    if closed:
        d.zero += [f"clos_{t.n}" for t in d.teams]
        for t, b in zip(d.teams, g["bases"]):
            x, y, z = b["pool"]
            lid = f"execute in {DIM} run fill {x} {y + 2} {z} {x + 4} {y + 2} {z + 4}"
            F(f"ferme_{t.n}", f"scoreboard players set {n(f'clos_{t.n}')} {closed}", f"{lid} {LID} keep")
            F(f"rouvre_{t.n}", f"scoreboard players set {n(f'clos_{t.n}')} 0", f"{lid} air replace {LID}")
        F(
            "bassins",  # each second
            *[
                line
                for t in d.teams
                for line in (
                    f"execute if score {n(f'clos_{t.n}')} matches 1 run {call(f'rouvre_{t.n}')}",
                    f"execute if score {n(f'clos_{t.n}')} matches 2.. run scoreboard players remove {n(f'clos_{t.n}')} 1",
                )
            ],
        )
    F(
        "defi_plonge",
        f"execute if score {n('reste')} matches 1.. run {call('defi_compte')}",
        call("rentre"),
    )
    F(
        "defi_compte",
        f"scoreboard players remove {n('reste')} 1",
        *[
            f"execute if score {n('reste')} matches {DIVES - k} run {line}"
            for k in range(1, DIVES)
            for line in d.title(d.here, f"plongeon {k} sur {DIVES}", again, GREEN, 25, 0)
        ],
        d.sound(d.here, "entity.player.levelup", 0.8, 1.2),
        "particle firework ~ ~1 ~ 0.4 0.8 0.4 0.12 50",
    )
    F(
        "chez_soi",
        "title @s actionbar " + d.SNBT(d.text("C'est ton bassin : plonge dans celui d'en face !")),
        call("rentre"),
    )
    F(
        "rentre",  # home, with all they carry
        "scoreboard players set @s mj_pv_quand 0",
        "effect give @s instant_health 1 10 true",
        f"effect give @s resistance {SHIELD} 4 true",
        *d.home(),
        "execute at @s run playsound entity.illusioner.mirror_move master @s ~ ~ ~ 0.5 1.4",
    )
    return [
        f"execute in {DIM} as {diver(t)},{pools[k]}] at @s run {call(name)}"
        for t in d.teams
        for k, name in ((2 - t.n, f"plonge_{t.n}"), (t.n - 1, "chez_soi"))
    ]


def names(g, h, teams, high):
    """Over each pool: whose it is, and who dives there. high: how far above the water."""
    return [
        h.text(
            b["pool"][0] + 2.5,
            high,
            b["pool"][2] + 2.5,
            1.2,
            [
                {"text": h.small(f"bassin {t.name}") + "\n", "color": t.hexa, "bold": True},
                {"text": f"{other.name}s, plongez !", "color": "white", "bold": False},
            ],
        )
        for t, other, b in zip(teams, teams[::-1], g["bases"])
    ]
