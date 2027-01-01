"""The games with fewer places than the server: a frightening one frightens nobody at twenty.

Every way in runs « va », which counts the places left: those already there, and those on their way (``mj_va``, as in
salles.py). The leader of a group
enters with all of it or not at all. Who comes too many watches, and comes first when an evening sends everybody there again. The arena has the
same limit, for who types its own command.

Tag ``mj_plein``: found it full; score ``mj_plein``: the seconds left to go and watch, once the countdown has started.
"""

from moteur import rejouer, veille
from outils.regles.duels import GREY, ROSE

WAIT = 10  # seconds


def limit(g, kit, most):
    """The functions of one game. Returns what the trigger of the maps runs for it (cartes.py)."""
    i, where, NS = g["id"], kit.where(g), kit.NS
    F = lambda name, *lines: kit.W(kit.fn / f"places/{i}/{name}.mcfunction", "\n".join(lines) + "\n")
    call = lambda name: f"function {NS}:places/{i}/{name}"
    say = lambda *parts: "tellraw @s " + kit.SNBT(["", {"text": "◆ ", "color": ROSE}, *parts])
    grey = lambda text: {"text": text, "color": GREY}
    no = "playsound entity.villager.no master @s ~ ~ ~ 0.7 1"
    F(
        "compte",
        f"execute store result score #{i}_ici mj_n if entity @a[scores={{mj_lieu={where}}}]",
        f"execute as @a[scores={{mj_va={where}}}] unless score @s mj_lieu matches {where}"
        f" run scoreboard players add #{i}_ici mj_n 1",
    )
    F(
        "va",  # as a player: the leader of a group needs a place for everybody, and keeps them all at once
        f"execute if score @s mj_va matches {where} run return 0",  # clicked twice: their place is kept
        f"execute unless entity @s[tag=mj_gr_chef,{kit.nowhere}] run return run {call('un')}",
        f"execute if score #{i}_p mj_n matches 3 run return run {call('un')}",
        call("compte"),
        f"execute if score #{i}_ici mj_n matches {most}.. run return run {call('un')}",
        f"function {NS}:groupe/combien",
        # those who hold their place already
        f"execute as @a[tag=mj_gr_moi,tag=!mj_gr_chef,{kit.nowhere},scores={{mj_va={where}}}]"
        " run scoreboard players remove #besoin mj_n 1",
        f"scoreboard players set #{i}_reste mj_n {most}",
        f"scoreboard players operation #{i}_reste mj_n -= #{i}_ici mj_n",
        f"execute if score #{i}_reste mj_n < #besoin mj_n run return run {call('serre')}",
        call("un"),
        f"scoreboard players set #lieu mj_n {where}",
        f"function {NS}:groupe/avec",
    )
    F(
        "serre",  # never a part of a group
        say(
            {"text": g["name"], "color": g["hexa"], "bold": True},
            grey(f" se joue à {most} joueurs au plus. Places libres : "),
            {"score": {"name": f"#{i}_reste", "objective": "mj_n"}, "color": "white"},
            grey(", et il en faut "),
            {"score": {"name": "#besoin", "objective": "mj_n"}, "color": "white"},
            grey(" pour tout ton groupe."),
        ),
        no,
        f"function {NS}:rejouer/oublie",
    )
    F(
        "un",  # one player: an evening sends them one by one, whatever their group
        f"execute unless entity @s[{kit.nowhere}] run return run "
        + say(grey("Quitte d'abord ta partie : "), {"text": "/hub", "color": "white"}),
        f"execute if score #{i}_p mj_n matches 3 run return run " + rejouer.waits(NS, where),
        call("compte"),
        f"execute if score #{i}_ici mj_n matches {most}.. run return run {call('complet')}",
        "tag @s remove mj_plein",
        "scoreboard players reset @s mj_plein",
        f"scoreboard players set @s mj_va {where}",
        "scoreboard players set @s mj_va_t 40",
        veille.enter(NS, i),
    )
    F(
        "complet",
        "tag @s add mj_plein",
        say(
            {"text": g["name"], "color": g["hexa"], "bold": True},
            grey(f" se joue à {most} joueurs au plus, et c'est complet. Tu regardes cette partie."),
        ),
        no,
        f"scoreboard players set @s mj_plein {WAIT}",
        f"scoreboard players set @s mj_plein_ou {where}",
        call("voir"),
    )
    F(
        "voir",  # as who found it full: at once, or as soon as the countdown starts
        f"execute unless score #{i}_p mj_n matches 1..2 run return 0",
        "scoreboard players reset @s mj_plein",
        f'function {NS}:menu {{menu:"mj_voir_{i}"}}',
    )
    F(
        "partage",  # an evening: everybody in the lobby, who only watched the last time first
        "tag @a remove mj_rep",
        f"tag @a[{kit.nowhere}] add mj_rep",
        f"execute as @a[tag=mj_rep,tag=mj_plein,sort=random] at @s run {call('partage_un')}",
        f"execute as @a[tag=mj_rep,sort=random] at @s run {call('partage_un')}",
        "tag @a remove mj_rep",
    )
    F("partage_un", "tag @s remove mj_rep", call("un"))
    return where, call("va")


def shared(kit, games):
    """Once for all of them. games: (number, id)."""
    lobby = f"@a[{kit.nowhere},scores={{mj_plein=1..}}]"
    kit.W(
        kit.fn / "places/seconde.mcfunction",
        "\n".join(
            (
                *(
                    f"execute as {lobby} at @s if score @s mj_plein_ou matches {number}"
                    f" run function {kit.NS}:places/{i}/voir"
                    for number, i in games
                ),
                "scoreboard players remove @a[scores={mj_plein=1..}] mj_plein 1",
            )
        )
        + "\n",
    )
    return dict(
        second=[f"function {kit.NS}:places/seconde"],
        load=["scoreboard objectives add mj_plein dummy", "scoreboard objectives add mj_plein_ou dummy"],
    )
