"""Rush: the rules, as functions of the data pack. The map is drawn by rivages.py, the shops by boutique.py.

As on the French servers where it was born: two isles, a bed each, and only TNT takes a bed. It is placed like any
block, then lit with a flint and steel; an explosion lights the TNT around it. Bronze pours out of the forge, iron
and gold much less often, diamonds fall on two islets. Four shopkeepers, and nothing bought outlives its owner.
Alone or with friends of the same team, it is a race: blow up the bed on the other side.
"""

from outils.regles.boutique import QUIET, Shop, bow, dyed, give, potion
from outils.regles.duels import DIM, PUSHES, SLOTS, TEAMS, Beds, item, tunic
from outils.regles.metal import bar, clock, forges, keepers, rare, signs, spoils

BACK = 5  # seconds before coming back
# seconds, name for the bar, what happens
EVENTS = (
    (300, "Or II", "or"),
    (600, "Or III", "or"),
    (1200, "Fin des lits", "lits"),
    (1800, "Fin", "fin"),
)
FORGE = (("bronze", 100, 64), ("fer", 1000, 32), ("or", 6000, 8))  # hundredths of a second for one, most
GOLD = (20, 14, 8)  # seconds between two in the middle, at each level
DIAMOND, FIRST = 120, 180  # seconds between two on each islet, and before the first ones
WORN = "unbreakable={}"
KEEPERS = (  # window, name, what they sell, their clothes, what they wear on the head, what they hold
    ("batisseur", "Bâtisseur", "Blocs et pioches", "marchand", "kasa", "smooth_sandstone"),
    ("artificier", "Artificier", "TNT et briquet", "forgeron", "queue", "tnt"),
    ("tavernier", "Tavernier", "Pommes et potions", "marchand", "kasa_nuit", "golden_apple"),
    ("armurier", "Armurier", "Épées, arcs, armures", "forgeron", "barbe", "marteau"),
)


def pick(kind, power):
    return item(f"{kind}_pickaxe", more=f'{WORN},enchantments={{"minecraft:efficiency":{power}}},{QUIET}')


def shop(d):
    """Four shopkeepers, a small window each."""
    s = Shop(d, ("bronze", "fer", "or", "diamant"), tuple(page for page, *_ in KEEPERS), high=5)
    page = "batisseur"
    for col, icon, name, count, price, coin, lines, lore in (
        (2, "SMOOTH_SANDSTONE", "Grès", 16, 8, "bronze", give(item("smooth_sandstone"), 16), "Pour les ponts"),
        (3, "END_STONE", "Pierre de l'End", 8, 16, "bronze", give(item("end_stone"), 8), "Autour du lit"),
        (4, "%zmenu_argument_c%_STAINED_GLASS", "Verre renforcé", 4, 3, "fer", dyed("stained_glass", 4), "Résiste à la TNT"),
        (5, "LADDER", "Échelle", 8, 6, "bronze", give(item("ladder"), 8), "Pour monter, ou se rattraper"),
    ):  # fmt: skip
        s.good((1, col), icon, name, price, coin, lines, lore=[lore], count=count, page=page)
    for col, kind, name, power, price in (
        (2, "stone", "Pioche en pierre", 2, (10, "bronze")),
        (3, "iron", "Pioche en fer", 2, (4, "fer")),
        (4, "diamond", "Pioche en diamant", 3, (3, "or")),
    ):
        s.good((2, col), f"{kind.upper()}_PICKAXE", name, *price, give(pick(kind, power)),
               lore=["Perdue à ta mort"], page=page)  # fmt: skip

    page = "artificier"
    s.good((1, 3), "TNT", "TNT", 2, "fer", give(item("tnt")),
           lore=["Pose-la, puis allume-la au briquet", "Elle allume ses voisines"], page=page)  # fmt: skip
    s.good((1, 5), "TNT", "Caisse de TNT", 9, "fer", give(item("tnt"), 5), lore=["La cinquième à moitié prix"],
           count=5, page=page)  # fmt: skip
    s.good((2, 3), "FLINT_AND_STEEL", "Briquet", 3, "fer", give(LIGHTER), lore=["N'allume que la TNT", "Perdu à ta mort"],
           page=page)  # fmt: skip

    page = "tavernier"
    s.good((1, 2), "GOLDEN_APPLE", "Pomme dorée", 1, "or", give(item("golden_apple")), lore=["Rend de la vie"],
           page=page)  # fmt: skip
    s.good((1, 4), "ENDER_PEARL", "Perle de l'End", 1, "diamant", give(item("ender_pearl")),
           lore=["Le plus court chemin vers le lit"], page=page)  # fmt: skip
    for col, icon, name, effect, power, rgb, text, price, lore in (
        (2, "SUGAR", "Potion de vitesse", "speed", 1, 0x7CD6FF, "#7cd6ff", (1, "or"), "Vitesse II"),
        (3, "RABBIT_FOOT", "Potion de saut", "jump_boost", 4, 0x8FE36B, "#8fe36b", (1, "or"), "Saut V"),
        (4, "BLAZE_POWDER", "Potion de force", "strength", 0, 0xFF8A5C, "#ff8a5c", (1, "diamant"), "Force I"),
    ):  # fmt: skip
        s.good((2, col), icon, name, *price, give(potion(name, effect, power, 30, rgb, text)),
               lore=[f"{lore}, 30 secondes"], page=page)  # fmt: skip

    page = "armurier"
    for col, kind, name, price in (
        (2, "wooden", "Épée en bois", (6, "bronze")),
        (3, "stone", "Épée en pierre", (20, "bronze")),
        (4, "iron", "Épée en fer", (5, "fer")),
        (5, "diamond", "Épée en diamant", (2, "diamant")),
    ):
        s.good((1, col), f"{kind.upper()}_SWORD", name, *price, give(item(f"{kind}_sword", more=WORN)),
               lore=["Perdue à ta mort"], page=page)  # fmt: skip
    s.good((1, 6), "STICK", "Bâton repousseur", 2, "or",
           give(item("stick", "Bâton repousseur", "#ffd65c", more=PUSHES)),
           lore=["Pour jeter les autres dans le vide"], glow=True, page=page)  # fmt: skip
    s.good((2, 2), "BOW", "Arc", 2, "or", give(bow()), lore=["Pense aux flèches"], page=page)
    s.good((2, 3), "BOW", "Arc puissant", 2, "diamant", give(bow("power", "punch")), lore=["Puissance I, recul I"],
           glow=True, page=page)  # fmt: skip
    s.good((2, 4), "ARROW", "Flèches", 2, "fer", give(item("arrow"), 8), count=8, page=page)
    s.good((3, 2), "LEATHER_CHESTPLATE", "Tunique en cuir", 12, "bronze",
           [line for t in TEAMS[:2] for line in tunic(t, "chest")],
           lore=["Celle qui manque à ta tenue"], page=page,
           need=[("if items entity @s armor.chest *", "Tu portes déjà un plastron")])  # fmt: skip
    sets = ("chainmail", "iron", "diamond")
    for k, (name, price) in enumerate(
        (
            ("Armure de mailles", (6, "fer")),
            ("Armure de fer", (3, "or")),
            ("Armure de diamant", (4, "diamant")),
        )
    ):
        s.good(
            (3, k + 3), f"{sets[k].upper()}_CHESTPLATE", name, *price,
            [f"item replace entity @s armor.{slot} with {item(f'{sets[k]}_{part}', more=WORN)}" for slot, part in SLOTS],
            lore=["Les quatre pièces", "Perdue à ta mort"], page=page,
            need=[
                (f"if items entity @s armor.chest {kind}_chestplate", "Tu portes déjà cette armure, ou mieux")
                for kind in sets[k:]
            ],
        )  # fmt: skip
    s.close()
    return s


# It only works on TNT, so nothing burns
LIGHTER = item("flint_and_steel", "Briquet", "#ffb35c", ["Clic droit sur une TNT"], WORN).replace(
    "can_place_on=[{}]", 'can_place_on=[{blocks:"minecraft:tnt"}]'
)


def rules(g, kit):
    d = Beds(g, kit, wait=BACK, late=0, short="rush", shell="end_stone", blast=True)
    F, call = d.F, d.call
    d.fresh += [f"item replace entity @s enderchest.{k} with air" for k in range(27)]
    windows = shop(d)
    rare(d, "or", [g["gold"]], GOLD, 12, "L'or", "tombe plus vite entre les deux camps")
    rare(d, "diamant", g["diamonds"], (DIAMOND,), 4, first=FIRST)
    forges(d, FORGE)
    spoils(d, "bronze", "fer", "or", "diamant")
    F(
        "ouverture",
        call("lits_places"),
        f"execute {d.alone} run {call('defi_debut')}",
        *[
            f"execute in {DIM} run data remove block {' '.join(map(str, b['chest']))} Items"
            for b in g["bases"]
        ],
        *[call(f"rare_{coin}_debut") for coin in d.rares],
        d.tell(
            d.here,
            d.text("Seule la TNT vient à bout d'un lit : pose-la, puis allume-la au briquet (Artificier)."),
        ),
        f"execute {d.game} run "
        + d.tell(
            d.here,
            d.text(
                "Bronze, fer et or à ta forge, or sous le grand torii, diamants sur les îlots dès 3 minutes."
            ),
        ),
    )
    F(
        "dote",  # the same for everybody after each death: what was bought is lost
        "clear @s",
        *[line for t in d.teams for line in tunic(t, "head", "legs", "feet")],
        f"item replace entity @s hotbar.0 with {pick('stone', 2)}",
        f"item replace entity @s hotbar.1 with {item('smooth_sandstone')} 20",
        call("lit_sortie"),
    )
    F("perd", "# all of it: « dote » clears the rest")
    F("arme", "# a sword has to be bought")
    clock(d, EVENTS)
    F(
        "jeu",  # each tick
        f"execute {d.alone} run {call('defi')}",
        call("marchands"),
    )
    return d.lines() | {"windows": windows.windows}


def pills(h, i):
    return bar(h, i, TEAMS[:2], EVENTS, "Lit à faire sauter")


def decor(g, h):
    """What stands on the map besides its blocks: four shopkeepers in each hall, signs over gold and diamonds."""
    return [
        *keepers(g, h, TEAMS[:2], [(page, page, *look) for page, *look in KEEPERS]),
        *signs(g, h, "or", [g["gold"]], "gold_block"),
        *signs(g, h, "diamant", g["diamonds"], "diamond_block"),
    ]


def profile(g, kit):
    """What the profile of a player keeps of a game that ends (lobby/profil.py)."""
    return kit.fights
