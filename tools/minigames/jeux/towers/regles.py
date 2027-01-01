"""The Towers: the rules, as functions of the data pack. The map is drawn by pagodes.py.

As on the map of the same name: two bases over the void, a pool at the far end of each. Whoever jumps into the pool
of the others scores, and the first team with ten points wins. Nothing is bought: the chests of the store hold a
little gear, the three pagodas between the bases give iron, lapis, gold and diamonds, and one crafts and enchants
the rest at home. There is more of everything for larger teams. A death takes everything but a leather tunic and some glass.
"""

from outils.regles import bassins
from outils.regles.bassins import dives
from outils.regles.boutique import bow
from outils.regles.duels import (
    DIM,
    GUARD,
    HARM,
    MARGIN,
    MARK,
    TEAMS,
    Points,
    item,
    score_pills,
    strikes,
    tunic,
)
from outils.regles.metal import rare, signs, spoils

GOAL = 10
MOST = 25 * 60  # seconds; then the next point wins if nobody leads
BACK = 3  # seconds before coming back from a death
CLOSED = 5  # seconds during which a pool takes nobody after a point
GLASS = 32  # blocks in hand after each death: enough for a bridge to a pagoda (pagodes.py)
REFILL = 180  # seconds between two fillings of the chests
# metal, where the map gives it, seconds between two, how many can lie there, seconds before the first one
FALLS = (
    ("fer", "iron", 4, 32, 4),
    ("lapis", "lapis", 8, 16, 8),
    ("xp", "wisdom", 6, 16, 6),
    ("or", "gold", 10, 16, 10),
    ("diamant", "diamonds", 40, 4, 60),
)
SHOWN = MARK.replace(",enchantments]", "]")  # what gets enchanted here says so
gear = lambda kind: item(kind, mark=SHOWN)
CHESTS = (  # what each chest of a store holds for two players: slot, item, how many
    ((10, gear("stone_sword"), 1), (12, gear("stone_sword"), 1), (14, gear("wooden_sword"), 1), (16, gear("wooden_sword"), 1)),
    ((10, gear("stone_pickaxe"), 1), (12, gear("stone_pickaxe"), 1), (14, item("sandstone"), 32), (15, item("sandstone"), 32), (16, item("ladder"), 16)),
    ((10, item("stick"), 16), (12, item("string"), 6), (14, item("apple"), 3), (16, item("iron_ingot"), 6)),
    ((11, bow().replace(",enchantments]", "]"), 1), (13, item("arrow"), 16), (15, item("golden_apple"), 1)),
)  # fmt: skip
ROWS = (0, 9, -9)  # the same again for the next two players, then for more: a row of the chest for each
SHAPES = {  # no axe: without a pause between two blows, it would beat the sword
    "sword": ("X", "X", "#"),
    "pickaxe": ("XXX", " # ", " # "),
    "helmet": ("XXX", "X X"),
    "chestplate": ("X X", "XXX", "XXX"),
    "leggings": ("XXX", "X X", "X X"),
    "boots": ("X X", "X X"),
}
METALS = {"iron": "iron_ingot", "diamond": "diamond"}


def recipes():
    """The only recipes known there, over the game's own: what comes out can break blocks, as everything one holds
    in a duel does in adventure mode."""
    hidden = ["can_break", "can_place_on", "attribute_modifiers"]
    marks = {
        "minecraft:can_break": [{"blocks": "#minijeux:posable"}],
        "minecraft:can_place_on": [{}],
        "minecraft:tooltip_display": {"hidden_components": [f"minecraft:{k}" for k in hidden]},
    }
    same = marks | {  # stacks with the apples of the chests
        "minecraft:tooltip_display": {
            "hidden_components": [
                f"minecraft:{k}"
                for k in (*hidden, "unbreakable", "dyed_color", "potion_contents", "enchantments")
            ]
        }
    }
    recipe = lambda pattern, key, result, components: {
        "type": "minecraft:crafting_shaped",
        "category": "equipment",
        "show_notification": False,
        "pattern": list(pattern),
        "key": {k: f"minecraft:{v}" for k, v in key.items()},
        "result": {"id": f"minecraft:{result}", "count": 1, "components": components},
    }
    out = {}
    for metal, ingot in METALS.items():
        for kind, shape in SHAPES.items():
            key = {"X": ingot} | ({"#": "stick"} if any("#" in line for line in shape) else {})
            aim = (
                {
                    "minecraft:attack_range": {"max_reach": 3.0, "hitbox_margin": MARGIN},
                    "minecraft:attribute_modifiers": strikes(HARM[metal]),
                    "minecraft:blocks_attacks": GUARD,
                }
                if kind == "sword"
                else {}
            )
            out[f"{metal}_{kind}"] = recipe(shape, key, f"{metal}_{kind}", marks | aim)
    out["golden_apple"] = recipe(
        ("###", "#X#", "###"), {"#": "gold_ingot", "X": "apple"}, "golden_apple", same
    )
    out["bow"] = recipe((" #X", "# X", " #X"), {"#": "stick", "X": "string"}, "bow", marks)
    return out


def shared(kit):
    """Once for all the rooms: the recipes, and swords that can be enchanted although nothing calls them swords any
    more (duels.py takes the sweeping edge away with that tag)."""
    for name, recipe in recipes().items():
        kit.data(f"../minecraft/recipe/{name}.json", recipe)
    for tag in ("melee_weapon", "durability"):
        kit.data(f"../minecraft/tags/item/enchantable/{tag}.json", {"values": ["#minijeux:epees"]})


def rules(g, kit):
    d = Points(g, kit, goal=GOAL, wait=BACK)
    F, n, call = d.F, d.n, d.call
    d.zero += ["sec", "coffres"]
    d.fresh += [f"recipe give @s minecraft:{name}" for name in recipes()]
    d.gone += [f"recipe take @s minecraft:{name}" for name in recipes()] + [
        "experience set @s 0 levels",
        "experience set @s 0 points",
    ]
    for coin, where, wait, most, first in FALLS:
        rare(
            d,
            coin,
            g[where],
            (wait,),
            most,
            first=first,
            told_by_sign=coin in ("or", "diamant"),
            share="doses",
        )
    spoils(d, *(coin for coin, *_ in FALLS))
    into = dives(d, "towers", "retourne là-bas !", CLOSED)
    boxes = [(spot, things) for b in g["bases"] for spot, things in zip(b["chests"], CHESTS)]
    # everything once for each two players of a team: both teams have as much, whoever plays there
    F(
        "doses",
        "scoreboard players operation #q mj_n = #n mj_n",  # a training: who is there
        f"execute {d.game} run scoreboard players operation #q mj_n = {n('taille')}",
        "scoreboard players add #q mj_n 1",
        "scoreboard players operation #q mj_n /= #2 mj_n",
        f"execute if score #q mj_n matches {len(ROWS) + 1}.. run scoreboard players set #q mj_n {len(ROWS)}",
        f"scoreboard players operation {n('doses')} = #q mj_n",
    )
    F(
        "coffres",  # only what is missing
        f"scoreboard players set {n('coffres')} {REFILL}",
        *[
            f"execute {f'if score {n("doses")} matches {dose}.. ' if dose > 1 else ''}in {DIM}"
            f" unless items block {x} {y} {z} container.{slot + row} * run"
            f" item replace block {x} {y} {z} container.{slot + row} with {thing} {count}"
            for dose, row in enumerate(ROWS, 1)
            for (x, y, z), things in boxes
            for slot, thing, count in things
        ],
    )
    F(
        "ouverture",
        *[f"execute in {DIM} run data remove block {x} {y} {z} Items" for (x, y, z), _ in boxes],
        call("doses"),
        call("coffres"),
        *[call(f"rouvre_{t.n}") for t in d.teams],
        *[call(f"rare_{coin}_debut") for coin in d.rares],
        f"execute {d.alone} run {call('defi_debut')}",
        f"execute {d.game} run "
        + d.tell(
            d.here,
            d.text(
                "Équipe-toi aux coffres de ta réserve : on y fabrique aussi. Fer, lapis, or et diamants sont dans les trois pagodes du milieu."
            ),
        ),
        f"execute {d.game} run "
        + d.tell(
            d.here,
            d.text(
                f"Construis ton pont, puis saute dans le bassin au fond de la base d'en face. Première équipe à {GOAL} points !"
            ),
        ),
    )
    F(
        "dote",  # after each death: the rest has to be found again
        "clear @s",
        "experience set @s 0 levels",
        "experience set @s 0 points",
        *[line for t in d.teams for line in tunic(t, "head", "chest", "legs", "feet")],
        *[
            f"execute if score @s mj_eq matches {t.n} run item replace entity @s hotbar.0 with "
            f"{item(f'{t.dye}_stained_glass')} {GLASS}"
            for t in d.teams
        ],
        call("lit_sortie"),
    )
    F("perd", "# all of it: « dote » clears the rest")
    F("jeu", f"execute {d.alone} run {call('defi')}", *into)  # each tick
    F(
        "horloge",  # each second
        f"scoreboard players add {n('sec')} 1",
        call("presence"),
        f"execute unless score {n('p')} matches 2 run return 0",
        call("bassins"),
        *[call(f"rare_{coin}") for coin in d.rares],
        f"scoreboard players remove {n('coffres')} 1",
        f"execute if score {n('coffres')} matches ..0 run {call('coffres')}",
        *d.time_left(MOST),
    )
    d.second.insert(0, f"execute {d.on} run {call('horloge')}")
    return d.lines()


def pills(h, i):
    alone = h.pill("pagode", h.seg("Plongeons à faire ", h.col), h.raw("$(c)", "white"))
    return score_pills(h, i, alone, h.put(f"#{i}_reste", "c"))


def decor(g, h):
    """What stands on the map besides its blocks: whose pool it is, what each floor of the pagodas gives."""
    label = lambda spot, y, name, what, col: h.text(
        spot[0] + 0.5,
        spot[1] + y,
        spot[2] + 0.5,
        1,
        [
            {"text": h.small(name) + "\n", "color": col, "bold": True},
            {"text": what, "color": "white", "bold": False},
        ],
    )
    out = bassins.names(g, h, TEAMS[:2], g["bases"][0]["pool"][1] + 4.2)
    for spots, name, what, col in (
        (g["iron"], "fer", "Épées, armures, pioches", "#e6e6e6"),
        (g["lapis"], "lapis", "Pour enchanter", "#7f9bff"),
        (g["wisdom"], "expérience", "Pour enchanter", "#9be37a"),
    ):
        out += [label(spot, 1.9, name, what, col) for spot in spots]
    for coin, spots, icon in (("or", g["gold"], "gold_block"), ("diamant", g["diamonds"], "diamond_block")):
        out += signs(g, h, coin, spots, icon, low=True)
    for b in g["bases"]:
        x, y, z = b["store"]
        out.append(label((x, y, z), 2.6, "réserve", "Coffres et établis", "#ffd65c"))
        x, y, z = b["study"]
        out.append(label((x, y, z), 2.2, "étude", "Lapis et expérience", "#c9a6ff"))
    return out


def profile(g, kit):
    """What the profile of a player keeps of a game that ends (lobby/profil.py)."""
    return kit.fights
