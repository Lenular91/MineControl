"""What a duel gives to pick up: the forges of the bases, what falls far from them, what a victim leaves.

And the calendar of a game with beds, which makes the rare stones fall faster and ends by taking the beds away.
Everything here takes the ``Duel`` it writes functions for (duels.py); metals are named as in boutique.py.
"""

from types import SimpleNamespace

from boutique import COINS
from duels import CLOCK, DIM, GREY, MARK_NBT, RED, item

NEAR = 1.5  # blocks around a spot where its pile is looked for
LEVELS = ("", "I", "II", "III")


def shared(kit):
    """Written once for all the duels: a pile that grows. Here: #k more of what this place gives, #cap at most."""
    grow = f"function {kit.NS}:duel/pile_monte"
    there = f"@e[type=item,tag=$(tag),distance=..{NEAR},limit=1]"
    kit.W(
        kit.fn / "duel/pile.mcfunction",  # macro: the tag of the pile and the item
        "\n".join(
            (
                f"$execute as {there} run return run {grow}",
                '$summon item ~ ~ ~ {Tags:[$(tag),mj_pile],Item:{id:"minecraft:$(quoi)",count:1,components:'
                + MARK_NBT.replace("cassable", "$(casse)")
                + "},Age:-32768s,PickupDelay:0s,Motion:[0d,0d,0d]}",
                "scoreboard players remove #k mj_n 1",
                f"$execute if score #k mj_n matches 1.. as {there} run {grow}",
            )
        )
        + "\n",
    )
    kit.W(
        kit.fn / "duel/pile_monte.mcfunction",
        "\n".join(
            (
                "execute store result score #c mj_n run data get entity @s Item.count",
                "scoreboard players operation #c mj_n += #k mj_n",
                "scoreboard players operation #c mj_n < #cap mj_n",
                "execute store result entity @s Item.count int 1 run scoreboard players get #c mj_n",
            )
        )
        + "\n",
    )


def pile(d, spot, coin):
    """The line that adds #k of a metal to the pile of a spot."""
    x, y, z = spot
    return (
        f"in {DIM} positioned {x + 0.5} {y + 0.1} {z + 0.5} run function {d.NS}:duel/pile"
        f' {{tag:"mj_pile_{coin}",quoi:"{COINS[coin].item}",casse:"{d.reach}"}}'
    )


def spoils(d, *coins):
    """« butin », as the victim: the metals they held go to who beat them."""
    d.F(
        "butin",
        *[f"execute store result storage {CLOCK} b.{k} int 1 run clear @s {COINS[k].item}" for k in coins],
        *[f"execute store result score #{k} mj_n run data get storage {CLOCK} b.{k}" for k in coins],
        *[
            f"execute if score #{k} mj_n matches 1.. run {d.call(f'butin_{k}')} with storage {CLOCK} b"
            for k in coins
        ],
    )
    for k in coins:
        d.F(f"butin_{k}", f"$give @a[tag=mj_pv_tueur,limit=1] {item(COINS[k].item)} $({k})")


def spots_of(own):
    """For each spot of a forge, the numbers of players it is there for."""
    found = {}
    for players, spots in enumerate(own, 1):
        for spot in spots:
            found.setdefault(spot, []).append(players)
    return found


def floor(d, t, own):
    """The lines that show on the ground where the piles of a team are: a golden stone under each."""
    middle = own[0][0]
    for (x, y, z), sizes in spots_of(own).items():
        away = abs(x - middle[0]), abs(z - middle[2])
        plain = (
            "chiseled_polished_blackstone"
            if away == (0, 0)
            else f"{t.dye}_concrete"
            if away[0] == away[1]
            else "polished_blackstone_bricks"
        )
        yield f"execute in {DIM} run setblock {x} {y - 1} {z} {plain}"
        for k in sizes:
            yield (
                f"execute if score {d.n(f'tas_{t.n}')} matches {k} in {DIM}"
                f" run setblock {x} {y - 1} {z} raw_gold_block"
            )


def pour(d, t, own, coin):
    """The lines that add #k of a metal to each of the piles a team has."""
    yield "scoreboard players operation #g mj_n = #k mj_n"  # a pile uses #k up
    for spot, sizes in spots_of(own).items():
        for k in sizes:
            here = f"execute if score {d.n(f'tas_{t.n}')} matches {k}"
            yield f"{here} run scoreboard players operation #k mj_n = #g mj_n"
            yield f"{here} {pile(d, spot, coin)}"


def forges(d, metals, levels=(100,)):
    """« forge_N », each second: the metals of a base. metals: (coin, hundredths of a second for one alone, most in
    the pile); levels: the speed, in hundredths, at each level of the forge of the team (score fo_N).
    A base with « piles » has as many as a full team has players (score tas_N), each as fast as for one alone:
    all the bases give as much, whoever plays there. Else the team shares one, a little faster for each more
    player."""
    n = d.n
    for t, b in zip(d.teams, d.g["bases"]):
        own = b.get("piles")
        lines = [
            f"scoreboard players operation #q mj_n = {n(f'nb_{t.n}')}",
            # a training counts who is there: its best times do not depend on the size of the room
            *([f"execute {d.game} run scoreboard players operation #q mj_n = {n('taille')}"] if own else []),
            "execute if score #q mj_n matches 6.. run scoreboard players set #q mj_n 5",
        ]
        if own:
            lines += [
                # one more for who joins a training; who is out leaves theirs
                f"execute if score #q mj_n > {n(f'tas_{t.n}')} run {d.call(f'tas_{t.n}')}",
                "scoreboard players set #q mj_n 100",
            ]
            d.F(f"tas_{t.n}", f"scoreboard players operation {n(f'tas_{t.n}')} = #q mj_n", *floor(d, t, own))
            d.zero.append(f"tas_{t.n}")
        else:
            lines += [
                "scoreboard players remove #q mj_n 1",
                "scoreboard players operation #q mj_n *= #50 mj_n",
                "scoreboard players add #q mj_n 100",  # half as much again for each more player in the team
            ]
        if len(levels) > 1:
            lines += [
                "scoreboard players set #r mj_n 100",
                *[
                    f"execute if score {n(f'fo_{t.n}')} matches {k} run scoreboard players set #r mj_n {speed}"
                    for k, speed in enumerate(levels)
                    if k
                ],
                "scoreboard players operation #q mj_n *= #r mj_n",
                "scoreboard players operation #q mj_n /= #100 mj_n",
            ]
        for coin, every, most in metals:
            part = n(f"f_{coin}_{t.n}")
            lines += [
                f"scoreboard players operation {part} += #q mj_n",
                f"scoreboard players operation #k mj_n = {part}",
                f"scoreboard players operation #k mj_n /= #{every} mj_n",
                f"scoreboard players operation {part} %= #{every} mj_n",
                f"scoreboard players set #cap mj_n {most}",
                "execute if score #k mj_n matches 1.. "
                + (f"run {d.call(f'verse_{coin}_{t.n}')}" if own else pile(d, b["forge"], coin)),
            ]
            if own:
                d.F(f"verse_{coin}_{t.n}", *pour(d, t, own, coin))
        d.F(f"forge_{t.n}", *lines)
    d.zero += [f"f_{coin}_{t.n}" for t in d.teams for coin, _, _ in metals]
    d.load += [f"scoreboard players set #{k} mj_n {k}" for k in sorted({50, *(e for _, e, _ in metals)})]


def rare(d, coin, spots, waits, most, told="", fall="", first=None, told_by_sign=True):
    """What falls far from the bases: seconds between two at each level, how many can lie there; told and fall:
    how everybody hears that the level goes up; first: seconds before the first one. A sign over each spot counts
    the seconds, if told_by_sign."""
    F, n, call, c = d.F, d.n, d.call, COINS[coin]
    rises = len(waits) > 1  # else its sign shows no level
    d.rares = {**getattr(d, "rares", {}), coin: SimpleNamespace(told=told, fall=fall)}
    d.zero += [coin, f"g_{coin}"]
    shown = [call(f"panneaux_{coin}")] if told_by_sign else []
    F(
        f"rare_{coin}",  # each second
        f"scoreboard players remove {n(coin)} 1",
        f"execute if score {n(coin)} matches ..0 run {call(f'tombe_{coin}')}",
        *shown,
    )
    F(
        f"rare_{coin}_debut",
        f"scoreboard players set {n(f'g_{coin}')} 1",
        f"scoreboard players set {n(coin)} {first or waits[0]}",
        *shown,
    )
    F(
        f"tombe_{coin}",
        *[
            f"execute if score {n(f'g_{coin}')} matches {k} run scoreboard players set {n(coin)} {wait}"
            for k, wait in enumerate(waits, 1)
        ],
        f"scoreboard players set #cap mj_n {most}",
        *[
            line
            for spot in spots
            for line in ("scoreboard players set #k mj_n 1", f"execute {pile(d, spot, coin)}")
        ],
    )
    if not told_by_sign:
        return
    F(
        f"panneaux_{coin}",
        f"execute store result storage {CLOCK} p.s int 1 run scoreboard players get {n(coin)}",
        *[
            f"execute if score {n(f'g_{coin}')} matches {k} run"
            f' data modify storage {CLOCK} p.n set value "{LEVELS[k]}"'
            for k in range(1, len(waits) + 1)
            if rises
        ],
        f"{call(f'panneau_{coin}')} with storage {CLOCK} p",
    )
    F(
        f"panneau_{coin}",
        f"$execute as @e[type=text_display,tag=mj_{d.i}_{coin}] run data modify entity @s text set value "
        + d.SNBT(
            [
                {"text": d.SC(c.many) + (" $(n)" if rises else "") + "\n", "color": c.hexa, "bold": True},
                {"text": "dans ", "color": "gray", "bold": False},
                {"text": "$(s) s", "color": "white", "bold": True},
            ]
        ),
    )


def calendar(d, events):
    """The events of a game with beds: (seconds, name for the bar, what): a rare metal that falls faster, « lits »
    (nobody has a bed any more) or « fin ». Returns the lines each second runs, then those of the bar."""
    n, call = d.n, d.call
    for k, (_, _, what) in enumerate(events):
        lines = [f"scoreboard players set {n('ev')} {k + 1}"]
        if what in d.rares:
            level = sum(1 for *_, w in events[: k + 1] if w == what) + 1
            lines += [
                f"scoreboard players set {n(f'g_{what}')} {level}",
                d.tell(
                    d.here,
                    d.text(d.rares[what].told + " ", COINS[what].hexa),
                    d.text(f"{d.rares[what].fall} : niveau {LEVELS[level]}."),
                ),
                d.sound(d.here, "block.beacon.power_select", 0.7, 1.4),
            ]
        elif what == "lits":
            lines += [
                *[
                    f"execute if score {n(f'lit_{t.n}')} matches 1 run {call(f'perdu_{t.n}')}"
                    for t in d.teams
                ],
                *d.title(d.here, "fin des lits", "plus personne ne revient !", RED, 60),
            ]
        else:
            lines += [call("temps_ecoule")]
        d.F(f"evenement_{k}", *lines)
    d.zero += ["ev"]
    return [
        f"execute if score {n('sec')} matches {when}"
        + ("" if what in d.rares else " " + d.game)
        + f" run {call(f'evenement_{k}')}"
        for k, (when, _, what) in enumerate(events)
    ], [
        # m and s: the time before the next event, or since the start of the challenge
        "scoreboard players set #m mj_n 0",
        *[
            f"execute if score {n('ev')} matches {k} run scoreboard players set #m mj_n {when}"
            for k, (when, _, _) in enumerate(events)
        ],
        f"scoreboard players operation #m mj_n -= {n('sec')}",
        "execute if score #m mj_n matches ..0 run scoreboard players set #m mj_n 0",
        f"execute {d.alone} run {call('defi_montre')}",
        "scoreboard players operation #s mj_n = #m mj_n",
        "scoreboard players operation #m mj_n /= #60 mj_n",
        "scoreboard players operation #s mj_n %= #60 mj_n",
    ]


def clock(d, events, *more):
    """« horloge », each second of a game with beds. more: what else this game does."""
    now, shown = calendar(d, events)
    d.F(
        "horloge",
        f"scoreboard players add {d.n('sec')} 1",
        d.call("presence"),
        f"execute unless score {d.n('p')} matches 2 run return 0",
        d.call("lits_veille"),
        *[f"execute if score {d.n(f'en_{t.n}')} matches 1 run {d.call(f'forge_{t.n}')}" for t in d.teams],
        *[d.call(f"rare_{coin}") for coin in d.rares],
        *now,
        f"execute as {d.up} run {d.call('arme')}",
        *more,
        *shown,
    )
    d.second.insert(0, f"execute {d.on} run {d.call('horloge')}")


def bar(h, i, teams, events, target):
    """What the bar shows: a bed and a number for each team, then what comes next; alone: what is left to do."""
    lines, pills = h.teams(i, teams)
    picture = {"or": "lingot", "diamant": "diamant", "emeraude": "emeraude"}
    return [*lines, *h.put(f"#{i}_reste", "a")], [
        ("", h.row(pills)),
        *(
            (
                f"execute if score #{i}_ev mj_n matches {k} run ",
                h.row(pills, h.pill(picture.get(what, "horloge"), h.seg(name + " ", GREY), *h.time)),
            )
            for k, (_, name, what) in enumerate(events)
        ),
        (
            f"execute if score #{i}_seul mj_n matches 1 run ",
            h.row(h.pill("lit_rouge", h.seg(target + " ", h.col), h.raw("$(a)", "white")), h.live),
        ),
    ]


def keepers(g, h, teams, posts):
    """The shopkeepers of each base. posts: (key of the base, window, name, what they sell, their clothes, what
    they wear on the head, what they hold)."""
    out = []
    for t, b in zip(teams, g["bases"]):
        for key, page, name, sells, who, hat, hand in posts:
            x, y, z, yaw = b[key]
            out += [
                h.npc(x + 0.5, y, z + 0.5, yaw, name, sells, f"{who}_{t.key}", hat, hand),
                f"summon interaction {x + 0.5} {y} {z + 0.5} "
                f"{{Tags:[mj_deco,mj_marchand,mj_{g['id']}_{page}],width:1.6f,height:2.3f,response:1b}}",
            ]
    return out


def signs(g, h, coin, spots, icon, low=False):
    """Over each spot where something rare falls: what, when, and a block that turns; low: under a ceiling."""
    return [
        line
        for x, y, z in spots
        for line in (
            h.text(
                x + 0.5,
                y + (2.3 if low else 3.3),
                z + 0.5,
                1 if low else 1.1,
                [{"text": " "}],
                f"mj_deco,mj_{g['id']}_{coin}",
            ),
            h.spin(x + 0.5, y + (1.7 if low else 2.5), z + 0.5, icon, 0.5 if low else 0.9),
        )
    ]
