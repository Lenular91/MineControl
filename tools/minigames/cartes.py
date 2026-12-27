"""The maps of a game: Dropper, Jump and Hide and Seek are played on several, chosen at the gate.

A map is an arena of its own, with its own times. A player asks for one with the trigger ``mj_carte``: its value
is the number of the arena to play there, 100 more to watch it. 200 and the number of a game open its window,
300 watch its busiest map, 400 draw one. An evening led from MineControl draws a map for everybody: never the
last one again, nor one where others play.
"""

from duels import GREY, PINK_LINK, ROSE

WATCH, WINDOW, BUSIEST, ANY = 100, 200, 300, 400
CLOSING = 7  # seconds


def maps(base, halls, kit, *, number, race):
    """The functions of one game. halls: its maps, the game itself first; race: nobody enters once it has started."""
    B, NS, SNBT = base["id"], kit.NS, kit.SNBT
    ST = f"{NS}:cartes"
    F = lambda name, *lines: kit.W(kit.fn / f"carte/{B}/{name}.mcfunction", "\n".join(lines) + "\n")
    call = lambda name: f"function {NS}:carte/{B}/{name}"
    say = lambda who, *parts: f"tellraw {who} " + SNBT(["", {"text": "◆ ", "color": ROSE}, *parts])
    grey = lambda text: {"text": text, "color": GREY}
    title = {"text": base["name"], "color": base["hexa"], "bold": True}
    here = lambda g: f"@a[scores={{mj_lieu={kit.where(g)}}}]"  # who plays or waits there
    link = lambda text, order, hint: {
        "text": f"[{text}]",
        "color": PINK_LINK,
        "bold": True,
        "click_event": {"action": "run_command", "command": f"trigger mj_carte set {order}"},
        "hover_event": {"action": "show_text", "value": hint},
    }
    outside = f"execute unless entity @s[{kit.nowhere}] run return run " + say(
        "@s", grey("Quitte d'abord ta partie : "), {"text": "/hub", "color": "white"}
    )
    no = "playsound entity.villager.no master @s ~ ~ ~ 0.7 1"

    for g in halls:
        i, where = g["id"], kit.where(g)
        name = {"text": g["map"], "color": "white", "bold": True}
        F(
            f"va_{i}",  # as a player
            outside,
            f"execute if score #{i}_p mj_n matches {'2' if race else '3'}..3 run return run {call(f'pris_{i}')}",
            f"execute unless score #{i}_p mj_n matches 2..3 if score #{i}_fin mj_n matches 1.. run return run "
            + say(
                "@s", grey("La carte "), name, grey(" se remet en place : réessaie dans quelques secondes.")
            ),
            f"execute unless entity {here(g)} run "
            + say(
                f"@a[{kit.nowhere}]",
                {"selector": "@s"},
                grey(" attend des joueurs : "),
                title,
                grey(", carte "),
                name,
                {"text": "  "},
                link("Rejoindre", where, "Clique pour jouer avec eux"),
            ),
            f'function {NS}:menu {{menu:"mj_entrer_{i}"}}',
        )
        F(
            f"pris_{i}",
            say(
                "@s",
                grey("Une partie est en cours sur la carte "),
                name,
                grey(" : "),
                link("Regarder", WATCH + where, "Clique pour suivre la partie"),
                grey(" ou choisis-en une autre."),
            ),
            no,
        )
        F(
            f"voir_{i}",
            outside,
            f"execute if entity {here(g)} if score #{i}_p mj_n matches 1..2 run return run"
            f' function {NS}:menu {{menu:"mj_voir_{i}"}}',
            say("@s", grey("Personne ne joue sur la carte "), name, grey(" pour l'instant.")),
        )
    F(
        "regarde",  # the map with the most players among those where a game goes on
        outside,
        "scoreboard players set #a mj_n 0",
        *[
            line
            for g in halls
            for line in (
                f"execute store result score #{g['id']}_ici mj_n if entity {here(g)}",
                f"execute if score #{g['id']}_p mj_n matches 1..2"
                f" run scoreboard players operation #a mj_n > #{g['id']}_ici mj_n",
            )
        ],
        *[
            f"execute if score #a mj_n matches 1.. if score #{g['id']}_p mj_n matches 1..2"
            f" if score #{g['id']}_ici mj_n = #a mj_n run return run {call('voir_' + g['id'])}"
            for g in halls
        ],
        say("@s", grey("Personne ne joue à ce jeu pour l'instant.")),
    )

    # ------------------------------------------------------------------ one at random
    count = len(halls)
    F("avance", "scoreboard players add #tire mj_n 1", call("boucle"))
    F("boucle", f"execute if score #tire mj_n matches {count + 1}.. run scoreboard players set #tire mj_n 1")
    F(
        "libre",  # the map drawn: does nobody play there?
        *[
            f"execute if score #tire mj_n matches {k} unless score #{g['id']}_p mj_n matches 2..3"
            f" unless score #{g['id']}_fin mj_n matches 1.. run return 1"
            for k, g in enumerate(halls, 1)
        ],
        "return 0",
    )
    F(
        "tire",
        f"execute store result score #tire mj_n run random value 1..{count}",
        f"execute if score #tire mj_n = #{B}_derniere mj_n run {call('avance')}",
        *[f"execute unless {call('libre')} run {call('avance')}"] * (count - 1),
        f"scoreboard players operation #{B}_derniere mj_n = #tire mj_n",
    )
    F(
        "hasard",
        outside,
        call("tire"),
        *[
            f"execute if score #tire mj_n matches {k} run return run {call('va_' + g['id'])}"
            for k, g in enumerate(halls, 1)
        ],
    )

    # ------------------------------------------------------------------ the window
    told = ["n", "e", *("rb" if race else "")]
    L = []
    for k, g in enumerate(halls, 1):
        i = g["id"]
        L += [  # n: how many are there; e: 0 nobody, 1 they wait, 2 they play
            f"execute store result score #w mj_n if entity {here(g)}",
            f"execute store result storage {ST} a.n{k} int 1 run scoreboard players get #w mj_n",
            f"data modify storage {ST} a.e{k} set value 0",
            f"execute if score #w mj_n matches 1.. run data modify storage {ST} a.e{k} set value 1",
            f"execute if score #w mj_n matches 1.. if score #{i}_p mj_n matches 2.."
            f" run data modify storage {ST} a.e{k} set value 2",
        ]
        if race:  # r: the record of the server; b: the best time of who opens the window
            for what, score in (
                ("r", f"#{i}_record mj_n"),
                ("b", f"@s {g.get('best', 'mj_record')}"),
            ):
                L += [
                    f'data modify storage {ST} a.{what}{k} set value "aucun"',
                    f"execute if score {score} matches 0.. run scoreboard players operation #u mj_n = {score}",
                    f'execute if score {score} matches 0.. run function {NS}:carte/duree {{vers:"{what}{k}"}}',
                ]
    F("fenetre", *L, f"{call('fenetre_ouvre')} with storage {ST} a")
    F(
        "fenetre_ouvre",
        f"$zmenu open mj_{B} @s false "
        + " ".join(f"{a}{k}:$({a}{k})" for k in range(1, count + 1) for a in told),
    )
    return [
        *((kit.where(g), call("va_" + g["id"])) for g in halls),
        *((WATCH + kit.where(g), call("voir_" + g["id"])) for g in halls),
        (WINDOW + number, call("fenetre")),
        (BUSIEST + number, call("regarde")),
        (ANY + number, call("hasard")),
    ]


def closing(i):
    """Once a second: the arena still closes for five seconds after a game everybody has left."""
    return [
        f"execute if score #{i}_fin mj_n matches 1.. run scoreboard players remove #{i}_fin mj_n 1",
        f"execute if score #{i}_p mj_n matches 2..3 run scoreboard players set #{i}_fin mj_n {CLOSING}",
    ]


def shared(kit, orders):
    """Once for all the games. orders: (what is asked, what is run)."""
    NS, ST = kit.NS, f"{kit.NS}:cartes"
    W = lambda name, *lines: kit.W(kit.fn / f"carte/{name}.mcfunction", "\n".join(lines) + "\n")
    W(
        "demande",  # as who sent an order
        "scoreboard players operation #q mj_n = @s mj_carte",
        "scoreboard players set @s mj_carte 0",
        "scoreboard players enable @s mj_carte",
        *[f"execute if score #q mj_n matches {order} run return run {run}" for order, run in orders],
    )
    W(
        "duree",  # #u ticks, as 1m03.25s: a space or a colon would end the argument of the window
        *[
            line
            for k, one, turn in (("m", 1200, 0), ("s", 20, 60), ("c", 1, 20))
            for line in (
                f"scoreboard players operation #{k} mj_n = #u mj_n",
                *([f"scoreboard players operation #{k} mj_n /= #{one} mj_n"] if one > 1 else []),
                *([f"scoreboard players operation #{k} mj_n %= #{turn} mj_n"] if turn else []),
            )
        ],
        "scoreboard players operation #c mj_n *= #5 mj_n",
        f'data modify storage {ST} b set value {{y:"",z:""}}',
        *[
            f"execute store result storage {ST} b.{k} int 1 run scoreboard players get #{k} mj_n"
            for k in "msc"
        ],
        f'execute if score #s mj_n matches ..9 run data modify storage {ST} b.y set value "0"',
        f'execute if score #c mj_n matches ..9 run data modify storage {ST} b.z set value "0"',
        f'$data modify storage {ST} b.vers set value "$(vers)"',
        f"function {NS}:carte/duree_ecrit with storage {ST} b",
    )
    W("duree_ecrit", f'$data modify storage {ST} a.$(vers) set value "$(m)m$(y)$(s).$(z)$(c)s"')
    return dict(
        tick=[f"execute as @a[scores={{mj_carte=1..}}] at @s run function {NS}:carte/demande"],
        second=["scoreboard players enable @a mj_carte"],
        load=["scoreboard objectives add mj_carte trigger"],
    )
