"""BedWars: the rules, as functions of the data pack. The map is drawn by iles.py, the shop by boutique.py.

Four isles, a bed to defend on each. As long as it stands one comes back after a few seconds; without it, the
next death is the last. Iron and gold come out of the forge of the isle, a pile for each player of a full team;
diamonds fall on the islets, emeralds in the middle, more and more often. Alone or with friends of the same team,
it is a race: the three beds of the others.
"""

from outils.regles.boutique import Gear, Shop, bow, dyed, fireball, give, potion, tnt, tower
from outils.regles.duels import DIM, RED, TEAMS, Beds, item
from outils.regles.metal import bar, clock, forges, keepers, pile, rare, signs, spoils

BACK = 5  # seconds before coming back
AROUND = 19  # radius of an isle, for the traps and the healing spring
# seconds, name for the bar, what happens
EVENTS = (
    (180, "Diamants II", "diamant"),
    (360, "Émeraudes II", "emeraude"),
    (540, "Diamants III", "diamant"),
    (720, "Émeraudes III", "emeraude"),
    (1080, "Fin des lits", "lits"),
    (1380, "Fin", "fin"),
)
FORGE = (("fer", 100, 48), ("or", 600, 16))  # hundredths of a second for one, how many can wait there
SPEED = (100, 150, 200, 200, 300)  # of the forge, in hundredths, by level
EMERALD = 45  # seconds for one, at a forge of the third level
TRAPS = ("Piège aveuglant", "Contre-attaque", "Alarme", "Piège de fatigue")


def eff(*levels, base):
    return [(f"{m}_{base}", p) for m, p in levels]


TOOLS = (
    ("pic", "Pioche", eff(("wooden", 1), ("stone", 1), ("iron", 2), ("diamond", 3), base="pickaxe")),
    ("hac", "Hache", eff(("wooden", 1), ("stone", 1), ("iron", 2), ("diamond", 3), base="axe")),
    ("cis", "Cisailles", [("shears", 0)]),
)


def shop(d, gear):
    """Everything on one page, one row for each need; what the whole team shares on another one."""
    s = Shop(d, ("fer", "or", "diamant", "emeraude"), ("boutique", "ameliorations"), tabs=True)
    call, n = d.call, d.n
    team = "%zmenu_argument_c%"
    for k in ("arm", "pic", "hac", "cis"):
        s.tell("boutique", k, f"scoreboard players get @s mj_bt_{k}")
    # blocks
    for col, icon, name, count, price, coin, lines, lore in (
        (1, f"{team}_WOOL", "Laine", 16, 4, "fer", dyed("wool", 16), "Pour les ponts"),
        (2, f"{team}_TERRACOTTA", "Terre cuite", 16, 12, "fer", dyed("terracotta", 16), "Autour du lit"),
        (3, f"{team}_STAINED_GLASS", "Verre renforcé", 4, 12, "fer", dyed("stained_glass", 4), "Résiste aux explosions"),
        (4, "END_STONE", "Pierre de l'End", 12, 24, "fer", give(item("end_stone"), 12), "Longue à casser"),
        (5, "LADDER", "Échelle", 8, 4, "fer", give(item("ladder"), 8), "Pour monter, ou se rattraper"),
        (6, "OAK_PLANKS", "Planches", 16, 4, "or", give(item("oak_planks"), 16), "Solides, sauf à la hache"),
        (7, "OBSIDIAN", "Obsidienne", 4, 4, "emeraude", give(item("obsidian"), 4), "Il faut une pioche en diamant"),
    ):  # fmt: skip
        s.good((1, col), icon, name, price, coin, lines, lore=[lore], count=count)
    s.fight(((10, "fer"), (7, "or"), (4, "emeraude")), (5, "or"), ((24, "fer"), (12, "or"), (6, "emeraude")))
    # tools and bows
    s.good(
        (3, 1), "SHEARS", "Cisailles", 20, "fer", ["scoreboard players set @s mj_bt_cis 1", call("outil_cis_1")],
        lore=["Coupent la laine d'un coup", "Gardées après ta mort"], owned=("cis", 1),
        need=[("if score @s mj_bt_cis matches 1", "Tu as déjà des cisailles")],
    )  # fmt: skip
    metals = (("WOODEN", "bois", 10, "fer"), ("STONE", "pierre", 10, "fer"), ("IRON", "fer", 3, "or"), ("DIAMOND", "diamant", 6, "or"))  # fmt: skip
    for col, key, name, base in ((2, "pic", "Pioche", "PICKAXE"), (3, "hac", "Hache", "AXE")):
        tiers = [(f"{kind}_{base}", f"{name} en {french}", *price) for kind, french, *price in metals]
        s.steps((3, col), key, tiers)
    s.good((3, 4), "ARROW", "Flèches", 2, "or", give(item("arrow"), 6), count=6)
    for col, name, price, coin, extra, lore in (
        (5, "Arc", 12, "or", (), "Pense aux flèches"),
        (6, "Arc puissant", 20, "or", ("power",), "Puissance I"),
        (7, "Arc du maître", 6, "emeraude", ("power", "punch"), "Puissance I, recul I"),
    ):
        s.good((3, col), "BOW", name, price, coin, give(bow(*extra)), lore=[lore], glow=bool(extra))
    # everything else
    s.good(
        (4, 1), "GOLDEN_APPLE", "Pomme dorée", 3, "or", give(item("golden_apple")), lore=["Rend de la vie"]
    )
    s.good(
        (4, 2), "FIRE_CHARGE", "Boule de feu", 40, "fer", give(fireball()),
        lore=["Casse les ponts, pousse les joueurs", "Clic droit pour la lancer"],
    )  # fmt: skip
    s.good((4, 3), "TNT", "TNT", 4, "or", give(tnt()), lore=["S'allume dès qu'on la pose"])
    s.good(
        (4, 4), "ENDER_PEARL", "Perle de l'End", 4, "emeraude", give(item("ender_pearl")), lore=["Le plus court chemin vers un lit"]
    )  # fmt: skip
    s.good(
        (4, 5), "EGG", "Œuf-pont", 1, "emeraude",
        give(item("egg", "Œuf-pont", "#8fe08f", ["Laisse un pont de laine derrière lui"])),
        lore=["Lance-le : il laisse un pont", "de laine derrière lui"], glow=True,
    )  # fmt: skip
    s.good(
        (4, 6), "TRIAL_SPAWNER", "Tour-minute", 24, "fer", give(tower()),
        lore=["Bâtit une tour et son échelle", "devant toi"],
    )  # fmt: skip
    s.good(
        (4, 7), "SUGAR", "Potion de vitesse", 1, "emeraude",
        give(potion("Potion de vitesse", "speed", 1, 45, 0x7CD6FF, "#7cd6ff")), lore=["Vitesse II, 45 secondes"],
    )  # fmt: skip
    s.good(
        (4, 8), "RABBIT_FOOT", "Potion de saut", 1, "emeraude",
        give(potion("Potion de saut", "jump_boost", 4, 45, 0x8FE36B, "#8fe36b")), lore=["Saut V, 45 secondes"],
    )  # fmt: skip

    # ------------------------------------------------------------------ for the whole team
    mine = lambda key, value, then=(): [
        line
        for t in d.teams
        for line in (
            f"execute if score @s mj_eq matches {t.n} run scoreboard players set {n(f'{key}_{t.n}')} {value}",
            *(
                f"execute if score @s mj_eq matches {t.n} as {d.of(t, ',tag=!mj_pv_mort')} at @s run {x}"
                for x in then
            ),
        )
    ]
    for key in ("tr", "pr", "ha", "fo", "so", "np", "p1", "p2", "p3"):
        s.team_score("ameliorations", key, key)
    up = "ameliorations"

    def better_(at, icon, key, steps, name, lore, then=()):
        """One upgrade, step by step: steps are (price, what this one gives)."""
        roman = ("", " II", " III", " IV")
        for k, (price, what) in enumerate(steps, 1):
            full = name + (roman[k - 1] if len(steps) > 1 else "")
            s.good(
                at, icon, full, price, "diamant",
                [*mine(key, k, then), *told(full)],
                lore=[*lore, what], when=(key, k - 1), page=up, need=[(f"unless {check(key, k - 1)}", "Déjà acheté par ton équipe")],
            )  # fmt: skip
        s.extra[up][f"{key}_max"] = {
            "slot": at[0] * 9 + at[1],
            "view-requirement": {
                "requirements": [
                    {
                        "type": "placeholder",
                        "placeholder": f"%zmenu_argument_{key}%",
                        "value": str(len(steps)),
                        "action": "EQUAL_TO",
                    }
                ]
            },
            "item": {
                "material": icon,
                "name": f"<gray><b>{d.SC(name)}</b>",
                "lore": ["", "<#ff9ecf>Au maximum"],
                "flags": ["HIDE_ATTRIBUTES"],
                "glow": True,
            },
        }

    def check(key, value):
        return f"function {d.NS}:{d.i}/niveau/{key}_{value}"

    for key, top in (("tr", 0), ("pr", 3), ("ha", 1), ("fo", 3), ("so", 0)):
        for value in range(top + 1):
            d.F(
                f"niveau/{key}_{value}",  # is the team of this player exactly at this level?
                *[
                    f"execute if score @s mj_eq matches {t.n} if score {n(f'{key}_{t.n}')} matches {value} run return 1"
                    for t in d.teams
                ],
                "return fail",
            )

    def told(name):
        return [
            f"execute if score @s mj_eq matches {t.n} run "
            + d.tell(d.of(t), d.me, d.text(" achète pour l'équipe : "), d.text(name, "#7fe3ff"))
            for t in d.teams
        ] + [
            f"execute if score @s mj_eq matches {t.n} as {d.of(t)} at @s run playsound block.beacon.power_select master @s ~ ~ ~ 0.6 1.6"
            for t in d.teams
        ]

    better_(
        (1, 2),
        "IRON_SWORD",
        "tr",
        [(4, "Tranchant I sur toutes les épées")],
        "Lames affûtées",
        [],
        [call("affute")],
    )
    better_(
        (1, 3), "IRON_CHESTPLATE", "pr",
        [(2, "Protection I"), (4, "Protection II"), (8, "Protection III"), (16, "Protection IV")],
        "Armures renforcées", [], [call("habille")],
    )  # fmt: skip
    better_(
        (1, 4), "GOLDEN_PICKAXE", "ha", [(2, "Célérité I"), (4, "Célérité II")], "Mineurs acharnés", [], [call("celere")]
    )  # fmt: skip
    better_(
        (1, 5), "FURNACE", "fo",
        [(2, "Fer et or : moitié plus vite"), (4, "Fer et or : deux fois plus vite"), (6, "Des émeraudes à la forge"), (8, "Fer et or : trois fois plus vite")],
        "Forge", [],
    )  # fmt: skip
    better_((1, 6), "GHAST_TEAR", "so", [(1, "Ton île te soigne")], "Source de soin", [])
    # the traps wait in a row of three; each one costs more than the last
    for k, (icon, name, lore) in enumerate(
        (
            ("TRIPWIRE_HOOK", TRAPS[0], ["Aveugle et ralentit l'intrus", "pendant 8 secondes"]),
            ("FEATHER", TRAPS[1], ["Vitesse et saut pour ton équipe", "pendant 15 secondes"]),
            ("REDSTONE_TORCH", TRAPS[2], ["L'intrus brille à travers les murs", "pendant 15 secondes"]),
            ("PRISMARINE_SHARD", TRAPS[3], ["L'intrus ne casse presque plus rien", "pendant 10 secondes"]),
        ),
        1,
    ):
        for waiting, price in enumerate((1, 2, 4)):
            s.good(
                (3, 2 * k - 1), icon, name, price, "diamant",
                [
                    *[
                        f"execute if score @s mj_eq matches {t.n} run scoreboard players set {n(f'p{waiting + 1}_{t.n}')} {k}"
                        for t in d.teams
                    ],
                    *mine("np", waiting + 1),
                    *told(name),
                ],
                lore=[*lore, "Se déclenche une seule fois"], when=("np", waiting), page=up,
                need=[(f"unless {check_traps(d, waiting)}", "Cette place est déjà prise")],
            )  # fmt: skip
        s.extra[up][f"piege_{k}_max"] = {
            "slot": 27 + 2 * k - 1,
            "view-requirement": {
                "requirements": [
                    {"type": "placeholder", "placeholder": "%zmenu_argument_np%", "value": "3", "action": "EQUAL_TO"}
                ]
            },
            "item": {
                "material": icon,
                "name": f"<gray><b>{d.SC(name)}</b>",
                "lore": ["", "<#ff9ecf>Trois pièges attendent déjà"],
            },
        }  # fmt: skip
    for place in (1, 2, 3):  # the row itself
        for k, icon in enumerate(
            ("GRAY_STAINED_GLASS", "TRIPWIRE_HOOK", "FEATHER", "REDSTONE_TORCH", "PRISMARINE_SHARD")
        ):
            s.extra[up][f"attente_{place}_{k}"] = {
                "slot": 36 + 2 + place,
                "view-requirement": {
                    "requirements": [
                        {
                            "type": "placeholder",
                            "placeholder": f"%zmenu_argument_p{place}%",
                            "value": str(k),
                            "action": "EQUAL_TO",
                        }
                    ]
                },
                "item": {
                    "material": icon,
                    "amount": place,
                    "name": (
                        f"<gray>{d.SC(f'piège {place} : vide')}"
                        if not k
                        else f"<#ff9ecf><b>{d.SC(TRAPS[k - 1])}</b>"
                    ),
                    "lore": [f"<gray>{('Premier', 'Deuxième', 'Troisième')[place - 1]} à se déclencher"],
                    **({"glow": True} if k else {}),
                },
            }
    s.close()
    return s


def check_traps(d, waiting):
    d.F(
        f"niveau/np_{waiting}",
        *[
            f"execute if score @s mj_eq matches {t.n} if score {d.n(f'np_{t.n}')} matches {waiting} run return 1"
            for t in d.teams
        ],
        "return fail",
    )
    return f"function {d.NS}:{d.i}/niveau/np_{waiting}"


def rules(g, kit):
    d = Beds(g, kit, wait=BACK, late=180, short="bw", shell="@_wool")
    F, n, call, i = d.F, d.n, d.call, d.i
    gear = Gear(d, ("leather", "chainmail", "iron", "diamond"), TOOLS)
    windows = shop(d, gear)
    d.zero += [
        f"{k}_{t.n}"
        for t in d.teams
        for k in ("tr", "pr", "ha", "fo", "so", "np", "p1", "p2", "p3", "rp", "emeraude")
    ]
    d.fresh += [f"item replace entity @s enderchest.{k} with air" for k in range(27)]
    places = lambda xyz: " ".join(map(str, xyz))
    rare(d, "diamant", g["diamonds"], (30, 23, 12), 4, "Les diamants", "tombent plus vite")
    rare(d, "emeraude", g["emeralds"], (65, 50, 35), 2, "Les émeraudes", "tombent plus vite")
    forges(d, FORGE, SPEED)
    spoils(d, "fer", "or", "diamant", "emeraude")

    # ------------------------------------------------------------------ start, kit, deaths
    F(
        "ouverture",
        call("lits_places"),
        f"execute {d.alone} run {call('defi_debut')}",
        *[f"execute in {DIM} run data remove block {places(b['chest'])} Items" for b in g["bases"]],
        *[call(f"rare_{k}_debut") for k in d.rares],
        f"execute {d.game} run "
        + d.tell(
            d.here,
            d.text("Ramasse les tas de fer et d'or de ta forge, puis achète chez les deux marchands."),
        ),
        f"execute {d.game} run "
        + d.tell(d.here, d.text("Diamants sur les îlots, émeraudes sous le grand cerisier.")),
    )
    F("dote", "clear @s", *gear.again(), call("celere"), call("lit_sortie"))
    F(
        "celere",
        *[
            f"execute if score @s mj_eq matches {t.n} if score {n(f'ha_{t.n}')} matches {k} run effect give @s haste infinite {k - 1} true"
            for t in d.teams
            for k in (1, 2)
        ],
    )
    F(
        "perd",
        *[
            f"execute if score @s mj_bt_{k} matches 2.. run scoreboard players remove @s mj_bt_{k} 1"
            for k in ("pic", "hac")
        ],
    )

    # ------------------------------------------------------------------ each second
    for t, b in zip(d.teams, g["bases"]):
        F(
            f"emeraude_{t.n}",  # a forge of the third level gives some as well, in its middle, for the team
            f"scoreboard players add {n(f'emeraude_{t.n}')} 1",
            f"execute unless score {n(f'emeraude_{t.n}')} matches {EMERALD}.. run return 0",
            f"scoreboard players set {n(f'emeraude_{t.n}')} 0",
            "scoreboard players set #k mj_n 1",
            "scoreboard players set #cap mj_n 2",
            f"execute {pile(d, b['forge'], 'emeraude')}",
        )
    clock(
        d,
        EVENTS,
        *[
            f"execute if score {n(f'en_{t.n}')} matches 1 if score {n(f'fo_{t.n}')} matches 3.. run {call(f'emeraude_{t.n}')}"
            for t in d.teams
        ],
        call("sources"),
    )
    F(
        "sources",
        *[
            f"execute if score {n(f'so_{t.n}')} matches 1 in {DIM} positioned {b['heart'][0] + 0.5} {b['heart'][1]} {b['heart'][2] + 0.5}"
            f" as {d.of(t, f',tag=!mj_pv_mort,distance=..{AROUND}')} at @s unless predicate {d.NS}:regenere run function {d.NS}:{i}/soulage"
            for t, b in zip(d.teams, g["bases"])
        ],
    )
    F("soulage", "effect give @s regeneration 5 0 true", "particle happy_villager ~ ~1 ~ 0.4 0.6 0.4 0 6")
    eggs = "x={},y=60,z={},dx={},dy=120,dz={}".format(
        g["area"][0], g["area"][2], g["area"][3] - g["area"][0], g["area"][5] - g["area"][2]
    )
    F(
        "jeu",  # each tick
        call("lits"),
        f"execute {d.alone} run {call('defi')}",
        call("marchands"),
        f"execute as @a[tag=mj_{i},tag=mj_pv,tag=!mj_pv_mort,scores={{mj_tir=1..}}] at @s run function {d.NS}:duel/tire",
        f"execute in {DIM} as @e[type=egg,{eggs}] at @s run {call('pont')}",
        f"execute in {DIM} run kill @e[type=chicken,{eggs}]",
        *[
            f"execute if score {n(f'rp_{t.n}')} matches 1.. run scoreboard players remove {n(f'rp_{t.n}')} 1"
            for t in d.teams
        ],
        *[
            f"execute if score {n(f'np_{t.n}')} matches 1.. if score {n(f'rp_{t.n}')} matches 0 in {DIM}"
            f" positioned {b['heart'][0] + 0.5} {b['heart'][1]} {b['heart'][2] + 0.5}"
            f" if entity @a[tag=mj_{i},tag=mj_pv,tag=!mj_pv_mort,team=!mj_{t.key},distance=..{AROUND}] run {call(f'piege_{t.n}')}"
            for t, b in zip(d.teams, g["bases"])
        ],
    )
    F(
        "pont",  # as an egg in the air: a way of wool, two blocks below it
        "scoreboard players add @s mj_n 1",
        "execute if score @s mj_n matches ..2 run return 0",
        "execute if score @s mj_n matches 34.. run return run kill @s",
        "scoreboard players set #a mj_n 0",
        "execute on origin run scoreboard players operation #a mj_n = @s mj_eq",
        *[
            f"execute if score #a mj_n matches {t.n} positioned ~ ~-2.4 ~ run fill ~ ~ ~ ~1 ~ ~1 {t.dye}_wool keep"
            for t in d.teams
        ],
        "playsound entity.chicken.egg master @a[distance=..24] ~ ~ ~ 0.5 1.4",
    )
    for t, b in zip(d.teams, g["bases"]):
        near = "@a[tag=mj_bw_intrus]"
        F(
            f"piege_{t.n}",  # at the heart of an isle somebody just entered
            f"tag @a[tag=mj_{i},tag=mj_pv,tag=!mj_pv_mort,team=!mj_{t.key},distance=..{AROUND + 2}] add mj_bw_intrus",
            f"scoreboard players operation #q mj_n = {n(f'p1_{t.n}')}",
            f"scoreboard players operation {n(f'p1_{t.n}')} = {n(f'p2_{t.n}')}",
            f"scoreboard players operation {n(f'p2_{t.n}')} = {n(f'p3_{t.n}')}",
            f"scoreboard players set {n(f'p3_{t.n}')} 0",
            f"scoreboard players remove {n(f'np_{t.n}')} 1",
            f"scoreboard players set {n(f'rp_{t.n}')} 400",
            f"execute if score #q mj_n matches 1 run effect give {near} blindness 8 0",
            f"execute if score #q mj_n matches 1 run effect give {near} slowness 8 0",
            f"execute if score #q mj_n matches 2 run effect give {d.of(t, f',distance=..{AROUND + 6}')} speed 15 1",
            f"execute if score #q mj_n matches 2 run effect give {d.of(t, f',distance=..{AROUND + 6}')} jump_boost 15 1",
            f"execute if score #q mj_n matches 3 run effect give {near} glowing 15 0",
            f"execute if score #q mj_n matches 4 run effect give {near} mining_fatigue 10 0",
            *d.title(d.of(t), "intrus !", "un piège s'est déclenché sur ton île", RED, 40, 0),
            d.sound(d.of(t), "block.bell.use", 1, 1.3),
            d.tell(near, d.text("Tu as déclenché un piège !", RED)),
            f"tag {near} remove mj_bw_intrus",
        )

    return d.lines() | {"windows": windows.windows}


def pills(h, i):
    return bar(h, i, TEAMS, EVENTS, "Lits à casser")


def decor(g, h):
    """What stands on the map besides its blocks: the shopkeepers, the signs of the rare stones."""
    return [
        *keepers(
            g,
            h,
            TEAMS,
            (
                ("shop", "boutique", "Marchand", "Blocs, armes et outils", "marchand", "kasa", "emerald"),
                ("smith", "ameliorations", "Forgeron", "Améliorations d'équipe", "forgeron", None, "marteau"),
            ),
        ),
        *signs(g, h, "diamant", g["diamonds"], "diamond_block"),
        *signs(g, h, "emeraude", g["emeralds"], "emerald_block"),
    ]


def profile(g, kit):
    """What the profile of a player keeps of a game that ends (lobby/profil.py)."""
    return kit.fights + [
        f"{kit.won}if score @s mj_eq matches {t} if score #{g['id']}_lit_{t} mj_n matches 1 run {kit.give('lit')}"
        for t in (1, 2, 3, 4)
    ]
