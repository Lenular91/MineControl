"""The Towers: the rules, as functions of the data pack. The map is drawn by donjons.py, the shop by boutique.py.

Two castles face each other across a river. In each one, at the top of the keep, a well of glass goes down to a
pool: whoever jumps into the pool of the others scores for their team and is back home with all they carry. Iron
and gold come out of the forge of each castle, gold falls on the bridge, diamonds on the islets of the river.
Alone or with friends of the same team, it is a race: three dives into the pool across the river.
"""

from boutique import Gear, Shop, bow, dyed, fireball, give, potion, tnt, tower
from duels import DIM, GREEN, SHIELD, TEAMS, Points, item, score_pills
from metal import forges, keepers, rare, signs, spoils

GOAL = 10
MOST = 20 * 60  # seconds; then the next point wins if nobody leads
BACK = 3  # seconds before coming back from a death
DIVES = 3  # for the challenge
FORGE = (("fer", 200, 48), ("or", 1500, 12))  # hundredths of a second for one, how many can wait there
GOLD, DIAMOND = 8, 30  # seconds between two, on the bridge and on the islets
TOOLS = (
    (
        "pic",
        "Pioche",
        [("wooden_pickaxe", 2), ("stone_pickaxe", 2), ("iron_pickaxe", 2), ("diamond_pickaxe", 3)],
    ),
)


def shop(d, gear):
    """One page, one row for each need."""
    s = Shop(d, ("fer", "or", "diamant"), "boutique")
    team = "%zmenu_argument_c%"
    for k in ("arm", "pic"):
        s.tell("boutique", k, f"scoreboard players get @s mj_bt_{k}")
    # to build, and to blow up
    for col, icon, name, count, price, coin, lines, lore in (
        (1, "SANDSTONE", "Grès", 16, 6, "fer", give(item("sandstone"), 16), "Pour les ponts et les barrages"),
        (2, f"{team}_TERRACOTTA", "Terre cuite", 16, 14, "fer", dyed("terracotta", 16), "Plus longue à casser"),
        (3, "LADDER", "Échelle", 8, 4, "fer", give(item("ladder"), 8), "Pour grimper aux murailles"),
        (5, "TNT", "TNT", 1, 12, "fer", give(tnt()), "S'allume dès qu'on la pose"),
        (6, "FIRE_CHARGE", "Boule de feu", 1, 2, "or", give(fireball()), "Casse les barrages, pousse les joueurs"),
        (7, "TRIAL_SPAWNER", "Tour-minute", 1, 3, "or", give(tower()), "Bâtit une tour et son échelle"),
    ):  # fmt: skip
        s.good((1, col), icon, name, price, coin, lines, lore=[lore], count=count)
    s.fight(((10, "fer"), (5, "or"), (4, "diamant")), (4, "or"), ((24, "fer"), (8, "or"), (5, "diamant")))
    # tools and bows
    s.steps(
        (3, 1),
        "pic",
        (
            ("STONE_PICKAXE", "Pioche en pierre", 10, "fer"),
            ("IRON_PICKAXE", "Pioche en fer", 3, "or"),
            ("DIAMOND_PICKAXE", "Pioche en diamant", 2, "diamant"),
        ),
        first=2,
    )
    s.good((3, 3), "ARROW", "Flèches", 10, "fer", give(item("arrow"), 8), count=8)
    s.good((3, 4), "BOW", "Arc", 4, "or", give(bow()), lore=["Pense aux flèches"])
    s.good(
        (3, 5), "BOW", "Arc puissant", 8, "or", give(bow("power", "punch")),
        lore=["Puissance I, recul I"], glow=True,
    )  # fmt: skip
    # everything else
    s.good(
        (4, 1), "GOLDEN_APPLE", "Pomme dorée", 2, "or", give(item("golden_apple")), lore=["Rend de la vie"]
    )
    s.good(
        (4, 2), "ENDER_PEARL", "Perle de l'End", 2, "diamant", give(item("ender_pearl")),
        lore=["Le plus court chemin vers leur tour"],
    )  # fmt: skip
    for col, icon, name, effect, power, rgb, col_text, price, lore in (
        (3, "SUGAR", "Potion de vitesse", "speed", 1, 0x7CD6FF, "#7cd6ff", (2, "or"), "Vitesse II"),
        (4, "RABBIT_FOOT", "Potion de saut", "jump_boost", 4, 0x8FE36B, "#8fe36b", (2, "or"), "Saut V"),
        (5, "BLAZE_POWDER", "Potion de force", "strength", 0, 0xFF8A5C, "#ff8a5c", (2, "diamant"), "Force I"),
    ):  # fmt: skip
        s.good(
            (4, col), icon, name, *price, give(potion(name, effect, power, 30, rgb, col_text)),
            lore=[f"{lore}, 30 secondes"],
        )  # fmt: skip
    s.close()
    return s


def rules(g, kit):
    d = Points(g, kit, goal=GOAL, wait=BACK)
    F, n, call, i = d.F, d.n, d.call, d.i
    d.zero += ["sec"]
    gear = Gear(d, ("leather", "chainmail", "iron", "diamond"), TOOLS)
    d.fresh += ["scoreboard players set @s mj_bt_pic 1"]  # nobody starts without a pickaxe
    d.fresh += [f"item replace entity @s enderchest.{k} with air" for k in range(27)]
    windows = shop(d, gear)
    rare(d, "or", g["gold"], (GOLD,), 10)
    rare(d, "diamant", g["diamonds"], (DIAMOND,), 4)
    forges(d, FORGE)
    spoils(d, "fer", "or", "diamant")
    d.against_the_clock(
        "tours",
        (
            f"plonge {DIVES} fois dans le bassin d'en face, le plus vite possible !",
            f"à vous tous, {DIVES} plongeons dans le bassin d'en face, le plus vite possible !",
        ),
        [f"scoreboard players set {n('reste')} {DIVES}"],
        [],
        f"{DIVES} plongeons !",
        "Le chrono repart : encore une fois !",
    )
    F(
        "ouverture",
        *[
            f"execute in {DIM} run data remove block {' '.join(map(str, b['chest']))} Items"
            for b in g["bases"]
        ],
        *[call(f"rare_{coin}_debut") for coin in d.rares],
        f"execute {d.alone} run {call('defi_debut')}",
        f"execute {d.game} run "
        + d.tell(
            d.here,
            d.text("Fer et or à ta forge, or sur le pont, diamants sur les îlots. Achète chez le marchand !"),
        ),
        f"execute {d.game} run "
        + d.tell(
            d.here, d.text(f"Le puits est tout en haut de la tour. Première équipe à {GOAL} plongeons !")
        ),
    )
    F("dote", "clear @s", *gear.again(), call("lit_sortie"))
    F("perd", "execute if score @s mj_bt_pic matches 2.. run scoreboard players remove @s mj_bt_pic 1")
    F("marque", "# the game goes on: only the diver is back home")

    # ------------------------------------------------------------------ the pools
    pools = ["x={},y={},z={},dx=4,dy=1,dz=4".format(*b["pool"]) for b in g["bases"]]
    diver = lambda t: f"@a[tag=mj_{i},tag=mj_pv,tag=!mj_pv_mort,tag=!mj_pv_tombe,scores={{mj_eq={t.n}}}"
    F(
        "jeu",  # each tick
        f"execute {d.alone} run {call('defi')}",
        call("marchands"),
        f"execute as @a[tag=mj_{i},tag=mj_pv,tag=!mj_pv_mort,scores={{mj_tir=1..}}] at @s run function {d.NS}:duel/tire",
        *[
            f"execute in {DIM} as {diver(t)},{pools[k]}] at @s run {call(name)}"
            for t in d.teams
            for k, name in ((2 - t.n, f"plonge_{t.n}"), (t.n - 1, "chez_soi"))
        ],
    )
    for t in d.teams:
        F(
            f"plonge_{t.n}",  # as who fell into the pool of the others
            f"execute unless score {n('p')} matches 2 run return 0",  # somebody just won
            f"execute {d.alone} run return run {call('defi_plonge')}",
            call(f"point_{t.n}"),
            f"execute if score {n('p')} matches 2 run {call('rentre')}",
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
            for line in d.title(d.here, f"plongeon {k} sur {DIVES}", "retourne là-haut !", GREEN, 25, 0)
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
    F(
        "horloge",  # each second
        f"scoreboard players add {n('sec')} 1",
        call("presence"),
        f"execute unless score {n('p')} matches 2 run return 0",
        *[f"execute if score {n(f'en_{t.n}')} matches 1 run {call(f'forge_{t.n}')}" for t in d.teams],
        *[call(f"rare_{coin}") for coin in d.rares],
        f"execute as {d.up} run {call('arme')}",
        *d.time_left(MOST),
    )
    d.second.insert(0, f"execute {d.on} run {call('horloge')}")
    return d.lines() | {"windows": windows.windows}


def pills(h, i):
    alone = h.pill("donjon", h.seg("Plongeons à faire ", h.col), h.raw("$(c)", "white"))
    return score_pills(h, i, alone, h.put(f"#{i}_reste", "c"))


def decor(g, h):
    """What stands on the map besides its blocks: the shopkeepers, and signs over the gold, diamonds and wells."""
    out = [
        *keepers(
            g,
            h,
            TEAMS[:2],
            (("shop", "boutique", "Marchand", "Blocs, armes et outils", "marchand", "kasa", "iron_ingot"),),
        ),
        *signs(g, h, "or", g["gold"], "gold_block"),
        *signs(g, h, "diamant", g["diamonds"], "diamond_block"),
    ]
    for t, other, b in zip(TEAMS, (TEAMS[1], TEAMS[0]), g["bases"]):
        x, _, z = b["pool"]
        out.append(
            h.text(
                x + 2.5,
                g["rim"] + 2.4,
                z + 2.5,
                1.2,
                [
                    {"text": h.small(f"bassin {t.name}") + "\n", "color": t.hexa, "bold": True},
                    {"text": f"{other.name}s, plongez !", "color": "white", "bold": False},
                ],
            )
        )
    return out
