"""The shop of the duels (BedWars, Rush, The Towers): what is sold, the functions that sell it, its windows.

A window shows what its player could pay when it opened. A click is only a wish (« trigger mj_achat »): the data
pack looks at what the player holds, so nothing is given without being paid, then opens the window again.
"""

import json
from types import SimpleNamespace

from outils.regles.duels import GREY, PUSHES, RED, TEAMS, horn, item
from rendu import cadre, pieces

COINS = {
    key: SimpleNamespace(key=key, item=thing, name=name, many=many, hexa=hexa)
    for key, thing, name, many, hexa in (
        ("bronze", "copper_ingot", "bronze", "bronze", "#e8925a"),
        ("fer", "iron_ingot", "fer", "fer", "#e6e6e6"),
        ("or", "gold_ingot", "or", "or", "#ffd65c"),
        ("diamant", "diamond", "diamant", "diamants", "#7fe3ff"),
        ("emeraude", "emerald", "émeraude", "émeraudes", "#5fe08a"),
        ("lapis", "lapis_lazuli", "lapis", "lapis", "#7f9bff"),
        ("xp", "experience_bottle", "expérience", "expérience", "#9be37a"),
    )
}
REACH = 7  # blocks between a buyer and a shopkeeper
PAGES = {
    "boutique": 101,
    "ameliorations": 102,
    "batisseur": 103,
    "artificier": 104,
    "tavernier": 105,
    "armurier": 106,
}  # what a click on a tab asks for
TITLES = {"ameliorations": "améliorations", "batisseur": "bâtisseur"}  # else the page itself
HEADS = {"boutique": "emeraude", "ameliorations": "diamant", "batisseur": "pioche", "artificier": "tnt", "tavernier": "goutte", "armurier": "epees"}
STORE = "minijeux:boutique"
# The head of each row of a window: what it is for (picture of hud.py) and its colour
ROWS = {
    "boutique": {
        1: ("pont", (255, 164, 92)),
        2: ("epees", (255, 107, 126)),
        3: ("pioche", (127, 216, 255)),
        4: ("coeur", (255, 214, 92)),
    },
    "ameliorations": {
        1: ("etoile", (127, 227, 255)),
        3: ("cloche", (255, 214, 92)),
        4: ("sablier", (197, 139, 255)),
    },
    "batisseur": {1: ("pont", (255, 164, 92)), 2: ("pioche", (127, 216, 255))},
    "artificier": {1: ("tnt", (255, 107, 94)), 2: ("eclair", (255, 164, 92))},
    "tavernier": {1: ("coeur", (255, 214, 92)), 2: ("goutte", (127, 216, 255))},
    "armurier": {1: ("epees", (255, 107, 126)), 2: ("dague", (255, 164, 92)), 3: ("etoile", (127, 227, 255))},
}
SWORDS = ("wooden_sword", "stone_sword", "iron_sword", "diamond_sword")
AXES = {"wooden": 3, "stone": 4, "iron": 5, "diamond": 6}  # what they add to a bare hand; the swords: HARM
SWORD_NAMES = ("Épée en bois", "Épée en pierre", "Épée en fer", "Épée en diamant")
PARTS = (("head", "helmet"), ("chest", "chestplate"), ("legs", "leggings"), ("feet", "boots"))
SHARP = '{function:"minecraft:set_enchantments",enchantments:{"minecraft:sharpness":1},add:false}'
QUIET = "enchantment_glint_override=false"


def tnt(name="TNT"):
    """An egg that hatches a lit TNT: nothing is ever placed on the map."""
    return item(
        "creeper_spawn_egg",
        name,
        "#ff7a5c",
        more='item_model="minecraft:tnt",entity_data={id:"minecraft:tnt",fuse:50s,Tags:["mj_mine"]}',
    )


def fireball():
    return horn(
        "fire_charge", "Boule de feu", "#ffb35c", ["Clic droit : lancer"], "boule", stack=16, mark=True
    )


def tower():
    return horn(
        "trial_spawner",
        "Tour-minute",
        "#c9b8ff",
        ["Clic droit : bâtit une tour de laine", "avec son échelle, devant toi"],
        "tour",
        pause=1,
        stack=16,
        mark=True,
    )


def potion(name, effect, power, seconds, rgb, col):
    return item(
        "potion",
        name,
        col,
        [f"{seconds} secondes"],
        f'potion_contents={{custom_color:{rgb},custom_effects:[{{id:"minecraft:{effect}",amplifier:{power}b,'
        f'duration:{20 * seconds}}}]}},consumable={{consume_seconds:0.8f,animation:"drink",'
        'sound:"minecraft:entity.generic.drink"},!use_remainder',
    )


class Gear:
    """What a player wears and digs with: better pieces are bought once, and given again after each death."""

    def __init__(self, d, armour, tools=()):
        """armour: materials from the first set to the best; tools: (score, name, [(item, enchantments)…])."""
        self.d, self.armour, self.tools = d, armour, tools
        F, call = d.F, d.call
        d.load += [f"scoreboard objectives add mj_bt_{k} dummy" for k in ("arm", *(k for k, *_ in tools))]
        d.fresh += [f"scoreboard players set @s mj_bt_{k} 0" for k in ("arm", *(k for k, *_ in tools))]
        piece = lambda kind, more="": item(
            kind,
            more=more + 'unbreakable={},enchantments={"minecraft:binding_curse":1},' + QUIET,
        )
        F(
            "habille",  # the head and the chest keep the colour of the team
            *[
                f"execute if score @s mj_eq matches {t.n} run item replace entity @s armor.{slot} with "
                + piece(f"leather_{part}", f"dyed_color={t.rgb},")
                for t in d.teams
                for slot, part in PARTS
            ],
            *[
                f"execute if score @s mj_bt_arm matches {k} run item replace entity @s armor.{slot} with "
                + piece(f"{kind}_{part}")
                for k, kind in enumerate(armour)
                if k
                for slot, part in PARTS[2:]
            ],
            *[
                f"execute if score @s mj_eq matches {t.n} if score {d.n(f'pr_{t.n}')} matches {k} run {call(f'protege_{k}')}"
                for t in d.teams
                for k in range(1, 5)
            ],
        )
        for k in range(1, 5):
            F(
                f"protege_{k}",
                *[
                    f"item modify entity @s armor.{slot} "
                    f'{{function:"minecraft:set_enchantments",enchantments:{{"minecraft:protection":{k}}},add:true}}'
                    for slot, _ in PARTS
                ],
            )
        for k, (kind, name) in enumerate(zip(SWORDS, SWORD_NAMES)):
            new = item(kind, name, more="unbreakable={}")
            F(
                f"epee_{k}",  # takes the place of the one before, wherever it is
                "scoreboard players set #a mj_n -1",
                *[
                    f"execute if items entity @s hotbar.{s} #minijeux:epees run scoreboard players set #a mj_n {s}"
                    for s in range(8, -1, -1)
                ],
                "clear @s #minijeux:epees",
                *[
                    f"execute if score #a mj_n matches {s} run item replace entity @s hotbar.{s} with {new}"
                    for s in range(9)
                ],
                f"execute if score #a mj_n matches -1 run give @s {new}",
                call("affute"),
            )
        F(
            "affute",  # the swords of a team that sharpens them
            *[
                f"execute if score @s mj_eq matches {t.n} unless score {d.n(f'tr_{t.n}')} matches 1 run return 0"
                for t in d.teams
            ],
            *[
                f"execute if items entity @s {slot} #minijeux:epees run item modify entity @s {slot} {SHARP}"
                for slot in (*(f"hotbar.{s}" for s in range(9)), "weapon.offhand")
            ],
        )
        F(
            "arme",  # each second: never without a sword
            "execute unless items entity @s container.* #minijeux:epees unless items entity @s weapon.offhand"
            f" #minijeux:epees unless items entity @s player.cursor #minijeux:epees run {call('epee_0')}",
            call("affute"),
        )
        for key, name, tiers in tools:
            for k, (kind, more) in enumerate(tiers, 1):
                F(
                    f"outil_{key}_{k}",
                    "scoreboard players set #a mj_n -1",
                    *[
                        f'execute if items entity @s hotbar.{s} *[custom_data~{{mj:"{key}"}}] run scoreboard players set #a mj_n {s}'
                        for s in range(8, -1, -1)
                    ],
                    f'clear @s *[custom_data~{{mj:"{key}"}}]',
                    *[
                        f"execute if score #a mj_n matches {s} run item replace entity @s hotbar.{s} with "
                        + self.tool(key, k)
                        for s in range(9)
                    ],
                    f"execute if score #a mj_n matches -1 run give @s {self.tool(key, k)}",
                )

    def tool(self, key, k):
        kind, power = next(tiers for q, _, tiers in self.tools if q == key)[k - 1]
        more = f'unbreakable={{}},custom_data={{mj:"{key}"}}'
        if power:
            more += f',enchantments={{"minecraft:efficiency":{power}}},{QUIET}'
        metal, _, what = kind.partition("_")
        if what == "axe":  # without a pause between two blows, one point below the sword of the same metal
            more += (
                ',attribute_modifiers=[{type:"minecraft:attack_damage",id:"minecraft:base_attack_damage",'
                f'amount:{AXES[metal]},operation:"add_value",slot:"mainhand"}}]'
            )
        return item(kind, more=more)

    def again(self):
        """After a death: what was bought for good."""
        call = self.d.call
        return [
            call("epee_0"),
            call("habille"),
            *[
                f"execute if score @s mj_bt_{key} matches {k} run {call(f'outil_{key}_{k}')}"
                for key, _, tiers in self.tools
                for k in range(1, len(tiers) + 1)
            ],
        ]


class Shop:
    """The goods of one game: one window, a second one behind a tab, or one for each shopkeeper."""

    def __init__(self, d, coins, pages=("boutique",), tabs=False, high=6):
        """high: the rows of a window."""
        self.d, self.coins, self.pages, self.tabs, self.high = d, [COINS[c] for c in coins], pages, tabs, high
        self.goods = []
        self.known = {p: {} for p in pages}  # what each window is told: name -> line that stores it
        self.extra = {p: {} for p in pages}  # buttons that sell nothing
        d.load += ["scoreboard objectives add mj_achat trigger"]
        for p in pages:
            for c in self.coins:
                self.tell(p, c.key, f"clear @s {c.item} 0")

    def tell(self, page, name, line):
        """A window knows « name »: the result of a command run as the player."""
        store = f"execute store result storage {STORE} {self.d.i}.{name} int 1 run {line}"
        self.known[page].setdefault(name, []).append(store)

    def team_score(self, page, name, key):
        """The same for a number of the player's team."""
        d = self.d
        self.known[page][name] = [
            f"execute if score @s mj_eq matches {t.n} store result storage {STORE} {d.i}.{name} int 1"
            f" run scoreboard players get {d.n(f'{key}_{t.n}')}"
            for t in d.teams
        ]

    def good(
        self, at, icon, name, price, coin, lines, *, lore=(), count=1, need=(), when=None, owned=None, page="boutique",
        glow=False,
    ):  # fmt: skip
        """at: (row, column); need: (condition that refuses, what is told); when: shown if (name, value);
        owned: (name, value) from which it is no longer for sale."""
        self.goods.append(
            SimpleNamespace(
                n=len(self.goods) + 1,
                at=at,
                icon=icon,
                name=name,
                price=price,
                coin=COINS[coin],
                lines=lines,
                lore=lore,
                count=count,
                need=need,
                when=when,
                owned=owned,
                page=page,
                glow=glow,
            )  # fmt: skip
        )

    def fight(self, swords, stick, armours):
        """The row to fight, alike in every shop. Prices: (how many, coin), three swords and three armours."""
        call = self.d.call
        better = lambda k: [
            (f"if items entity @s container.* minecraft:{kind}", "Tu as déjà cette épée, ou mieux")
            for kind in SWORDS[k + 1 :]
        ]
        for k, price in enumerate(swords):
            self.good(
                (2, k + 1), SWORDS[k + 1].upper(), SWORD_NAMES[k + 1], *price, call(f"epee_{k + 1}"),
                lore=["Perdue à ta mort"], need=better(k),
            )  # fmt: skip
        self.good(
            (2, 4), "STICK", "Bâton repousseur", *stick,
            give(item("stick", "Bâton repousseur", "#ffd65c", more=PUSHES)),
            lore=["Pour jeter les autres dans le vide"], glow=True,
        )  # fmt: skip
        names = (("CHAINMAIL_BOOTS", "de mailles"), ("IRON_BOOTS", "de fer"), ("DIAMOND_BOOTS", "de diamant"))
        for k, ((icon, name), price) in enumerate(zip(names, armours), 1):
            self.good(
                (2, k + 4), icon, f"Armure {name}", *price,
                [f"scoreboard players set @s mj_bt_arm {k}", call("habille")],
                lore=["Jambières et bottes", "Gardée après ta mort"], owned=("arm", k),
                need=[(f"if score @s mj_bt_arm matches {k}..", "Tu portes déjà cette armure, ou mieux")],
            )  # fmt: skip

    def steps(self, at, key, tiers, first=1):
        """A tool that gets better, one tier at a time and always at the same place: (icon, name, price, coin).
        first: the number of the first tier for sale, for those a player starts with."""
        last = first + len(tiers) - 1
        for k, (icon, name, price, coin) in enumerate(tiers, first):
            self.good(
                at,
                icon,
                name,
                price,
                coin,
                [f"scoreboard players set @s mj_bt_{key} {k}", self.d.call(f"outil_{key}_{k}")],
                lore=[f"Niveau {k} sur {last}", "Une mort fait perdre un niveau"],
                when=(key, k - 1),
                need=[(f"unless score @s mj_bt_{key} matches {k - 1}", "Ce n'est pas le niveau suivant")],
            )
        icon, name, *_ = tiers[-1]
        self.extra["boutique"][f"{key}_max"] = {
            "slot": at[0] * 9 + at[1],
            "view-requirement": {
                "requirements": [
                    {
                        "type": "placeholder",
                        "placeholder": f"%zmenu_argument_{key}%",
                        "value": str(last),
                        "action": "EQUAL_TO",
                    }
                ]
            },
            "item": {
                "material": icon,
                "name": f"<gray><b>{self.d.SC(name)}</b>",
                "lore": ["", "<#ff9ecf>La meilleure"],
                "flags": ["HIDE_ATTRIBUTES"],
                "glow": True,
            },
        }

    # ------------------------------------------------------------------ the functions
    def close(self):
        d = self.d
        F, call, i, text = d.F, d.call, d.i, d.text
        F(
            "marchands",  # each tick: who hits a shopkeeper, a left click (« parle » for the others)
            *[
                line
                for p in self.pages
                for line in (
                    f"execute as @e[type=interaction,tag=mj_{i}_{p}] if data entity @s attack on attacker if entity @s[tag=mj_pv,tag=!mj_pv_mort] at @s run {call(f'etal_{p}')}",
                    f"execute as @e[type=interaction,tag=mj_{i}_{p}] if data entity @s attack run data remove entity @s attack",
                )
            ],
            f"execute as @a[tag=mj_{i},tag=mj_pv,scores={{mj_achat=1..}}] at @s run {call('achat')}",
        )
        for p in self.pages:
            names = list(self.known[p])
            # what is clicked only remembers its last player: friends may do it on the same tick
            click = {"type": "minecraft:interaction", "nbt": f'{{Tags:["mj_{i}_{p}"]}}'}
            d.kit.W(
                d.kit.fn.parent / f"advancement/etal_{p}_{i}.json",
                json.dumps(
                    {
                        "criteria": {
                            "clic": {
                                "trigger": "minecraft:player_interacted_with_entity",
                                "conditions": {"entity": click},
                            }
                        },
                        "rewards": {"function": f"{d.NS}:{i}/parle_{p}"},
                    }
                ),
            )
            F(
                f"parle_{p}",  # as who clicked
                f"advancement revoke @s only {d.NS}:etal_{p}_{i}",
                f"execute if entity @s[tag=mj_{i},tag=mj_pv,tag=!mj_pv_mort] run {call(f'etal_{p}')}",
            )
            F(
                f"etal_{p}",
                "scoreboard players set @s mj_achat 0",
                "scoreboard players enable @s mj_achat",
                *[
                    f"execute if score @s mj_eq matches {t.n} run data modify storage {STORE} {i}.c set value {t.dye.upper()}"
                    for t in d.teams
                ],
                *[line for lines in self.known[p].values() for line in lines],
                f"{call(f'ouvre_{p}')} with storage {STORE} {i}",
            )
            F(
                f"ouvre_{p}",
                f"$zmenu open mj_{p}_{d.base} @s false " + " ".join(f"{k}:$({k})" for k in ("c", *names)),
            )
        F(
            "achat",  # as who clicked
            f"execute store result storage {STORE} {i}.n int 1 run scoreboard players get @s mj_achat",
            "scoreboard players set @s mj_achat 0",
            "scoreboard players enable @s mj_achat",
            "execute if entity @s[tag=mj_pv_mort] run return 0",
            f"execute unless entity @e[type=interaction,tag=mj_marchand,distance=..{REACH}] run return 0",
            f"{call('achat_n')} with storage {STORE} {i}",
        )
        F("achat_n", f"$function {d.NS}:{i}/bien/$(n)")
        for p in self.pages:
            F(f"bien/{PAGES[p]}", call(f"etal_{p}"))
        for g in self.goods:
            # Opening the window again would lose a click already on its way: only if it looks different,
            # because the next tier takes the place of this one or because something is now too expensive
            hold, again = [], [call(f"etal_{g.page}")]
            if not (g.when or g.owned):
                hold = ["scoreboard players operation #avoir mj_n = #a mj_n"]
                prices = {h.price for h in self.goods if (h.page, h.coin) == (g.page, g.coin)}
                again = [
                    f"execute if score #avoir mj_n matches {low}..{high} run {again[0]}"
                    for low, high in turning(prices, g.price)
                ]
            F(
                f"bien/{g.n}",
                *[
                    f"execute {cond} run return run {call(f'refus_{g.n}_{k}')}"
                    for k, (cond, _) in enumerate(g.need)
                ],
                f"execute store result score #a mj_n run clear @s {g.coin.item} 0",
                f"execute if score #a mj_n matches ..{g.price - 1} run return run {call(f'bien/cher_{g.n}')}",
                f"clear @s {g.coin.item} {g.price}",
                *hold,
                *(g.lines if isinstance(g.lines, (list, tuple)) else [g.lines]),
                "playsound block.note_block.pling master @s ~ ~ ~ 0.6 1.8",
                *again,
            )
            F(
                f"bien/cher_{g.n}",
                f"scoreboard players set #b mj_n {g.price}",
                "scoreboard players operation #b mj_n -= #a mj_n",
                call(f"cher_{g.coin.key}"),
            )
            for k, (_, why) in enumerate(g.need):
                F(
                    f"refus_{g.n}_{k}",
                    "title @s actionbar " + d.SNBT(text(why, RED)),
                    "playsound entity.villager.no master @s ~ ~ ~ 0.7 1",
                )
        for c in self.coins:
            F(
                f"cher_{c.key}",
                *[
                    f"execute if score #b mj_n matches {how} run title @s actionbar "
                    + d.SNBT(
                        [
                            "",
                            text("Il te manque ", RED),
                            {"score": {"name": "#b", "objective": "mj_n"}, "color": "white", "bold": True},
                            text(f" {word}", c.hexa),
                        ]
                    )
                    for how, word in (("..1", c.name), ("2..", c.many))
                ],
                "playsound entity.villager.no master @s ~ ~ ~ 0.7 1",
            )

    # ------------------------------------------------------------------ the windows
    def windows(self, make):
        """{file: content}; make(name, title without the pack, rows): a new window."""
        return {f"mj_{p}_{self.d.base}": self.window(p, make) for p in self.pages}

    def window(self, page, make):
        small = self.d.SC
        rule = lambda name, value, how: {
            "type": "placeholder",
            "placeholder": f"%zmenu_argument_{name}%",
            "value": str(value),
            "action": how,
        }
        it = dict(self.extra[page])
        for g in self.goods:
            if g.page != page:
                continue
            word = g.coin.many if g.price > 1 else g.coin.name
            price = f"<white>{g.price} <{g.coin.hexa}>{word}"
            shown = [rule(*g.when, "EQUAL_TO")] if g.when else []
            free = [rule(*g.owned, "LOWER")] if g.owned else []
            lore = [f"<gray>{line}" for line in g.lore]
            forms = [
                ("a", "<green>", "SUPERIOR_OR_EQUAL", ["", "<green>Clique pour acheter"]),
                (
                    "b",
                    "<red>",
                    "LOWER",
                    [
                        "",
                        "<red>Pas assez " + ("d'" if g.coin.name[0] in "éo" else "de ") + g.coin.many,
                    ],
                ),
            ]
            for key, col, how, end in forms:
                it[f"bien_{g.n}{key}"] = {
                    "slot": g.at[0] * 9 + g.at[1],
                    "view-requirement": {"requirements": [*shown, *free, rule(g.coin.key, g.price, how)]},
                    "item": {
                        "material": g.icon,
                        "amount": g.count,
                        "name": f"{col}<b>{small(g.name)}</b>",
                        "lore": [*lore, "", price, *end],
                        "flags": ["HIDE_ATTRIBUTES", "HIDE_ADDITIONAL_TOOLTIP"],
                        **({"glow": True} if g.glow else {}),
                    },
                    "actions": [{"type": "player_command", "commands": [f"trigger mj_achat set {g.n}"]}],
                }
            if g.owned:
                it[f"bien_{g.n}c"] = {
                    "slot": g.at[0] * 9 + g.at[1],
                    "view-requirement": {"requirements": [*shown, rule(*g.owned, "SUPERIOR_OR_EQUAL")]},
                    "item": {
                        "material": g.icon,
                        "name": f"<gray><b>{small(g.name)}</b>",
                        "lore": [*lore, "", "<#ff9ecf>Déjà à toi"],
                        "flags": ["HIDE_ATTRIBUTES", "HIDE_ADDITIONAL_TOOLTIP"],
                        "glow": True,
                    },
                }
        squares = sorted({divmod(button["slot"], 9) for button in it.values()})
        rows = {row: look[0] for row, look in ROWS[page].items() if any(at[0] == row for at in squares)}
        name = TITLES.get(page, page)
        w = make(f"{page}_{self.d.base}", name.capitalize(), self.high)
        w.banner({"id": self.d.base}, name, (f"relief_{HEADS[page]}", lambda: pieces.relief(HEADS[page])), "Pour ton équipe" if page == "ameliorations" else "Clique pour acheter")
        w.heading(0, "Pour toute l'équipe" if page == "ameliorations" else "Ton équipement", "en diamants" if page == "ameliorations" else None)
        for row, art in rows.items():  # what a row is for
            x, y, wide, high = w.panel((row, 0))
            w.drawn(cadre.shared(art), x, y, wide, high)
        w.cells(squares)
        w.adopt(it)
        last = {at[0] for at in squares}
        if self.tabs:
            for p, at, icon, text, lore in (
                ("boutique", (5, 0, 4, 1), "coeur", "Boutique", "Blocs, armes, outils"),
                ("ameliorations", (5, 5, 4, 1), "diamant", "Améliorations", "Pour toute l'équipe, en diamants"),
            ):
                here = p == page
                tip = w.tip("#ff9ecf" if here else "white", text, [f"<gray>{lore}", "", "<#ff9ecf>Tu es ici" if here else "<green>Clique pour ouvrir"])
                w.button(f"onglet_{p}", at, icon, text, tip, None if here else [cadre.command(f"trigger mj_achat set {PAGES[p]}")], "attend" if here else "bas")
        elif self.high - 1 not in last:
            x, y, wide, high = w.rect((self.high - 1, 0, 9, 1))
            w.drawn(cadre.shared("fleurs"), x, y, wide, high)
        return w.content()


def turning(prices, paid):
    """How many coins one holds when paying makes one of these prices too high: [(from, to)], in order."""
    spans = []
    for price in sorted(prices):
        low, high = max(price, paid), price + paid - 1
        if spans and low <= spans[-1][1] + 1:
            spans[-1] = (spans[-1][0], high)
        else:
            spans.append((low, high))
    return spans


# ---------------------------------------------------------------------- what the games sell alike
def dyed(kind, count, name=""):
    """Blocks in the colour of the buyer's team."""
    return [
        f"execute if score @s mj_eq matches {t.n} run give @s {item(f'{t.dye}_{kind}')} {count}"
        for t in TEAMS
    ]


def give(thing, count=1):
    return f"give @s {thing} {count}"


def bow(*enchantments):
    more = ",".join(f'"minecraft:{k}":1' for k in enchantments)
    return item("bow", more="unbreakable={}" + (",enchantments={" + more + "}" if more else ""))


__all__ = ["COINS", "GREY", "Gear", "Shop", "bow", "dyed", "fireball", "give", "potion", "tnt", "tower"]
