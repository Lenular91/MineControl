"""Rush: the rules, as functions of the data pack. The map is drawn by rivages.py, the shop by boutique.py.

BedWars in a hurry: two teams a few strides apart, one shopkeeper, and TNT for a handful of iron. Bronze pours out
of the forge, gold falls fastest under the great gate between the two shrines. Alone or with friends of the same
team, it is a race: the bed on the other side, behind its wall of stone.
"""

from boutique import Gear, Shop, bow, dyed, fireball, give, potion, tnt
from duels import DIM, TEAMS, Beds, item
from metal import bar, clock, forges, keepers, rare, signs, spoils

BACK = 3  # seconds before coming back
# seconds, name for the bar, what happens
EVENTS = (
    (240, "Or II", "or"),
    (480, "Or III", "or"),
    (600, "Fin des lits", "lits"),
    (840, "Fin", "fin"),
)
FORGE = (("bronze", 50, 64), ("fer", 500, 32), ("or", 2000, 8))  # hundredths of a second for one, most
GOLD = (10, 7, 4)  # seconds between two in the middle, at each level
TOOLS = (
    (
        "pic",
        "Pioche",
        [("wooden_pickaxe", 2), ("stone_pickaxe", 2), ("iron_pickaxe", 2), ("diamond_pickaxe", 3)],
    ),
)


def shop(d, gear):
    """One page, one row for each need."""
    s = Shop(d, ("bronze", "fer", "or"), "boutique")
    team = "%zmenu_argument_c%"
    for k in ("arm", "pic"):
        s.tell("boutique", k, f"scoreboard players get @s mj_bt_{k}")
    # to build, and to blow up
    for col, icon, name, count, price, coin, lines, lore in (
        (1, "SANDSTONE", "Grès", 16, 8, "bronze", give(item("sandstone"), 16), "Pour les ponts"),
        (2, "END_STONE", "Pierre de l'End", 8, 16, "bronze", give(item("end_stone"), 8), "Autour du lit : longue à casser"),
        (3, f"{team}_STAINED_GLASS", "Verre renforcé", 4, 3, "fer", dyed("stained_glass", 4), "Résiste aux explosions"),
        (4, "LADDER", "Échelle", 8, 6, "bronze", give(item("ladder"), 8), "Pour monter, ou se rattraper"),
        (6, "TNT", "TNT", 1, 3, "fer", give(tnt()), "S'allume dès qu'on la pose"),
        (7, "FIRE_CHARGE", "Boule de feu", 1, 6, "fer", give(fireball()), "Casse les ponts, pousse les joueurs"),
    ):  # fmt: skip
        s.good((1, col), icon, name, price, coin, lines, lore=[lore], count=count)
    s.fight(((20, "bronze"), (8, "fer"), (5, "or")), (3, "or"), ((30, "bronze"), (10, "fer"), (6, "or")))
    # tools and bows
    s.steps(
        (3, 1),
        "pic",
        (
            ("STONE_PICKAXE", "Pioche en pierre", 20, "bronze"),
            ("IRON_PICKAXE", "Pioche en fer", 6, "fer"),
            ("DIAMOND_PICKAXE", "Pioche en diamant", 3, "or"),
        ),
        first=2,
    )
    s.good((3, 3), "ARROW", "Flèches", 2, "fer", give(item("arrow"), 8), count=8)
    s.good((3, 4), "BOW", "Arc", 4, "or", give(bow()), lore=["Pense aux flèches"])
    s.good(
        (3, 5), "BOW", "Arc puissant", 7, "or", give(bow("power", "punch")),
        lore=["Puissance I, recul I"], glow=True,
    )  # fmt: skip
    # everything else
    s.good(
        (4, 1), "GOLDEN_APPLE", "Pomme dorée", 2, "or", give(item("golden_apple")), lore=["Rend de la vie"]
    )
    s.good(
        (4, 2), "ENDER_PEARL", "Perle de l'End", 6, "or", give(item("ender_pearl")),
        lore=["Le plus court chemin vers le lit"],
    )  # fmt: skip
    s.good(
        (4, 3), "SUGAR", "Potion de vitesse", 2, "or",
        give(potion("Potion de vitesse", "speed", 1, 30, 0x7CD6FF, "#7cd6ff")), lore=["Vitesse II, 30 secondes"],
    )  # fmt: skip
    s.good(
        (4, 4), "RABBIT_FOOT", "Potion de saut", 2, "or",
        give(potion("Potion de saut", "jump_boost", 4, 30, 0x8FE36B, "#8fe36b")), lore=["Saut V, 30 secondes"],
    )  # fmt: skip
    s.close()
    return s


def rules(g, kit):
    d = Beds(g, kit, wait=BACK, late=0, short="rush", shell="end_stone")
    F, call, i = d.F, d.call, d.i
    gear = Gear(d, ("leather", "chainmail", "iron", "diamond"), TOOLS)
    d.fresh += ["scoreboard players set @s mj_bt_pic 1"]  # stone everywhere: nobody starts without a pickaxe
    d.fresh += [f"item replace entity @s enderchest.{k} with air" for k in range(27)]
    windows = shop(d, gear)
    rare(d, "or", [g["gold"]], GOLD, 12, "L'or", "tombe plus vite entre les deux camps")
    forges(d, FORGE)
    spoils(d, "bronze", "fer", "or")
    F(
        "ouverture",
        call("lits_places"),
        f"execute {d.alone} run {call('defi_debut')}",
        *[
            f"execute in {DIM} run data remove block {' '.join(map(str, b['chest']))} Items"
            for b in g["bases"]
        ],
        call("rare_or_debut"),
        f"execute {d.game} run "
        + d.tell(
            d.here, d.text("Bronze et fer à ta forge, or sous le grand torii. La TNT ne coûte presque rien !")
        ),
    )
    F("dote", "clear @s", *gear.again(), call("lit_sortie"))
    F("perd", "execute if score @s mj_bt_pic matches 2.. run scoreboard players remove @s mj_bt_pic 1")
    clock(d, EVENTS)
    F(
        "jeu",  # each tick
        call("lits"),
        f"execute {d.alone} run {call('defi')}",
        call("marchands"),
        f"execute as @a[tag=mj_{i},tag=mj_pv,tag=!mj_pv_mort,scores={{mj_tir=1..}}] at @s run function {d.NS}:duel/tire",
    )
    return d.lines() | {"windows": windows.windows}


def pills(h, i):
    return bar(h, i, TEAMS[:2], EVENTS, "Lit à casser")


def decor(g, h):
    """What stands on the map besides its blocks: a shopkeeper in each hall, the sign of the gold."""
    return [
        *keepers(
            g,
            h,
            TEAMS[:2],
            (("shop", "boutique", "Marchand", "Blocs, armes et TNT", "marchand", "kasa", "gold_ingot"),),
        ),
        *signs(g, h, "or", [g["gold"]], "gold_block"),
    ]
