"""Playing the same map again at once: a click at the end of a game, or /rejouer (ADR 0094).

A player who wishes to play again keeps the number of the arena in ``mj_encore`` (tag ``mj_encore`` too). When all
the players of a finished game wish it, the arena empties without waiting for the usual eight seconds. Back in the
lobby, each of them is sent in as soon as the arena is open. ``mj_derniere`` is the last arena
where somebody finished a game: the command works from the lobby as well.

One table (storage ``minijeux:rejouer``, ``a``) says what is needed of each arena, by its number: the functions exist
once, whatever the number of arenas.

Scores: mj_enc_t ticks since the wish (outside the arena), mj_enc_e ticks before the next try.
Tags: mj_ensemble left together with everybody else, mj_rejoue came back that way to a race.
"""

from moteur import numeros, veille
from outils.regles.duels import GREY, PINK_LINK, ROSE

ORDER = numeros.AGAIN  # of the trigger mj_carte
PATIENCE = 15  # seconds before giving up
READ = 2  # seconds to see who won, even when everybody already wished to play again


def table(arenas):
    """What each arena needs, at the index of its number. arenas: see « write »."""
    rows = ["{}"]
    for k, a in enumerate(arenas, 1):
        assert a.number == k
        rows.append(
            f'{{i:"{a.id}",n:{k},plein:{9 if a.late else 2},va:"{a.enter}",compte:"{a.count or "rejouer/oui"}",'
            f'ouvert:"{a.open or "rejouer/oui"}",sort:"rejouer/{"sort" if a.timed else "oui"}",course:{int(a.race)}b}}'
        )
    return "[" + ",".join(rows) + "]"


def finished(NS, a):
    """Once at the end of a game: the arena tells it a second time when everybody has left."""
    return f"execute unless score #{a.id}_p mj_n matches 3 run function {NS}:rejouer/fini {{n:{a.number}}}\n"


def left(a):
    """Everybody has left a game: the arena stays closed for one more second (« closed »)."""
    return f"execute if score #{a.id}_p mj_n matches 2..3 store result score #{a.id}_fin mj_n run time query gametime\n"


def closed(NS, i):
    """#ferme: 1 during that second. A condition cannot give an argument to a function."""
    return f'function {NS}:rejouer/ferme {{i:"{i}"}}'


def waits(NS, number):
    """As a player at a gate that opens in a moment: they are sent in by themselves."""
    return f"function {NS}:rejouer/file {{n:{number}}}"


def forget(who="@a"):
    """Somebody else decides where they go now."""
    return [f"scoreboard players set {who} mj_encore 0", f"tag {who} remove mj_encore"]


def command(NS):
    return {
        "command": "rejouer",
        "aliases": ["encore"],
        "actions": [
            {
                "type": "console_command",
                "commands": [f"execute as %player% at @s run function {NS}:rejouer/demande"],
            }
        ],
    }


def write(kit, arenas):
    """arenas: number, id, late (one may enter once it has started), enter (the function that sends a player in),
    count and open (those that say whether there is room, or None), timed (its own exit, some seconds after the
    end), race."""
    NS, SNBT = kit.NS, kit.SNBT
    ST = f"{NS}:rejouer"
    F = lambda name, *lines: kit.W(kit.fn / f"rejouer/{name}.mcfunction", "\n".join(lines) + "\n")
    call = lambda name: f"function {NS}:rejouer/{name}"
    say = lambda who, *parts: f"tellraw {who} " + SNBT(["", {"text": "◆ ", "color": ROSE}, *parts])
    grey = lambda text: {"text": text, "color": GREY}
    me = {"selector": "@s", "color": "white"}
    no = "playsound entity.villager.no master @s ~ ~ ~ 0.7 1"
    here = "@a[scores={mj_lieu=$(n)}]"
    wish = ["tag @s add mj_encore", "scoreboard players set @s mj_enc_t 0"]
    look = lambda score, what: [  # what the table says of an arena
        f"execute store result storage {ST} q.n int 1 run scoreboard players get @s {score}",
        f'data modify storage {ST} q.f set value "{what}"',
        f"{call('ou')} with storage {ST} q",
    ]
    F("ou", f"$function {NS}:rejouer/$(f) with storage {ST} a[$(n)]")
    F("oui", "return 1")
    F(
        "ferme",
        "execute store result score #a mj_n run time query gametime",
        "$scoreboard players operation #a mj_n -= #$(i)_fin mj_n",
        "execute store success score #ferme mj_n if score #a mj_n matches 0..21",
    )
    F(
        "fini",
        f"$scoreboard players set {here} mj_derniere $(n)",
        "$"
        + say(
            here,
            {
                "text": "[Rejouer]",
                "color": PINK_LINK,
                "bold": True,
                "click_event": {"action": "run_command", "command": f"trigger mj_carte set {ORDER}"},
                "hover_event": {"action": "show_text", "value": "Clique pour refaire une partie ici"},
            },
            grey(" la même carte tout de suite, ou tape "),
            {"text": "/rejouer", "color": "white"},
        ),
    )

    # ------------------------------------------------------------------ the wish
    F(
        "demande",  # as a player, wherever they are
        "execute if score @s mj_encore matches 1.. run return run "
        + say("@s", grey("C'est déjà noté : tu rejoues dans un instant.")),
        "scoreboard players set @s mj_enc_e 5",
        f"execute if score @s mj_lieu matches {numeros.PLAYING} run return run {call('ici')}",
        "execute unless score @s mj_derniere matches 1.. run return run "
        + say("@s", grey("Tu n'as encore rien à rejouer : choisis un jeu avec la boussole.")),
        "scoreboard players operation @s mj_encore = @s mj_derniere",
        *wish,
        f"execute if score @s mj_lieu matches {numeros.WATCHING} run {kit.leave}",  # from a balcony
        say("@s", grey("On y retourne !")),
    )
    F("ici", *look("mj_lieu", "note"))
    F(
        "note",  # in an arena
        "$execute if score #$(i)_p mj_n matches 0..1 run return run "
        + say("@s", grey("Tu y es déjà : la partie va commencer.")),
        "scoreboard players operation @s mj_encore = @s mj_lieu",
        *wish,
        "$execute if score #$(i)_p mj_n matches 2 run return run "
        + say("@s", grey("C'est noté : tu rejoues dès la fin de cette partie.")),
        "$" + say(here, me, grey(" veut rejouer.")),
        f"$execute as {here} at @s run playsound block.note_block.chime master @s ~ ~ ~ 0.7 1.6",
    )
    F(
        "file",  # at a gate
        "$scoreboard players set @s mj_encore $(n)",
        *wish,
        "scoreboard players set @s mj_enc_e 5",
        say("@s", grey("La carte ouvre dans un instant : tu y entres tout seul.")),
    )
    F(
        "oublie",
        "scoreboard players set @s mj_encore 0",
        "scoreboard players set @s mj_enc_t 0",
        *[f"tag @s remove {tag}" for tag in ("mj_encore", "mj_ensemble", "mj_rejoue")],
    )
    F(
        "quitte",  # /hub: whoever leaves before the end no longer wants to come back there
        f"execute if score @s mj_lieu matches {numeros.PLAYING} run return run {call('part')}",
        call("oublie"),
    )
    F("part", *look("mj_lieu", "change"))
    F("change", f"$execute if score #$(i)_p mj_n matches 0..2 run {call('oublie')}")
    F("laisse", call("oublie"), say("@s", grey("La carte n'est pas libre : choisis un autre jeu.")), no)
    F("prise", call("oublie"), say("@s", grey("Une autre partie s'y joue déjà : choisis un autre jeu.")), no)

    # ------------------------------------------------------------------ until they are in
    F(
        "attend",  # each tick, as who wishes
        # gone somewhere else
        f"execute if score @s mj_lieu matches {numeros.PLAYING} unless score @s mj_lieu = @s mj_encore run return run {call('oublie')}",
        f"execute unless score @s mj_lieu matches {numeros.PLAYING} run scoreboard players add @s mj_enc_t 1",
        f"execute if score @s mj_lieu matches {numeros.WATCHING} if score @s mj_enc_t matches 40.. run return run {call('oublie')}",
        f"execute if score @s mj_enc_t matches {20 * PATIENCE}.. run return run {call('laisse')}",
        "scoreboard players remove @s mj_enc_e 1",
        "execute if score @s mj_enc_e matches 1.. run return 0",
        "scoreboard players set @s mj_enc_e 5",
        f"execute if score @s mj_lieu matches {numeros.WATCHING} run return 0",
        f"execute store result storage {ST} q.n int 1 run scoreboard players get @s mj_encore",
        f'data modify storage {ST} q.f set value "va"',
        f'execute if score @s mj_lieu matches 1.. run data modify storage {ST} q.f set value "dedans"',
        f"{call('ou')} with storage {ST} q",
    )
    F(
        "dedans",  # still in the arena, or already back
        f"$execute if score #$(i)_p mj_n matches 0..1 run return run {call('arrive')} {{course:$(course)}}",
        "$execute unless score #$(i)_p mj_n matches 3 run return 0",
        f"$execute if score #$(i)_s mj_n matches {10 - READ}.. run return 0",
        "$execute if entity @a[scores={mj_lieu=$(n)},tag=!mj_encore] run return 0",
        f'$function {NS}:$(sort) {{i:"$(i)",n:$(n)}}',
    )
    F(
        "sort",  # all of them want to play again: nobody waits
        # the exit planned some seconds after the end would throw them out of the next game
        f"$schedule clear {NS}:$(i)/sortie",
        f"$scoreboard players set {here} mj_enc_e 10",
        f"$tag {here} add mj_ensemble",
        f"$function {NS}:$(i)/sortie",
    )
    F(
        "arrive",
        "scoreboard players set #a mj_n 0",
        "$execute if entity @s[tag=mj_ensemble] run scoreboard players set #a mj_n $(course)",
        call("oublie"),
        "execute if score #a mj_n matches 1 run tag @s add mj_rejoue",
    )
    F(
        "va",  # from the lobby
        "$execute if score #$(i)_p mj_n matches 3 run return 0",
        "$" + closed(NS, "$(i)"),
        "execute if score #ferme mj_n matches 1 run return 0",
        f"$execute if score #$(i)_p mj_n matches $(plein) run return run {call('prise')}",
        f"$function {NS}:$(compte)",
        f"$execute unless function {NS}:$(ouvert) run return run {call('prise')}",
        "scoreboard players set @s mj_enc_e 40",  # the time to enter
        f'$function {NS}:$(va) {{i:"$(i)",n:$(n)}}',
    )
    F("entre", "$" + veille.enter(NS, "$(i)"))

    # ------------------------------------------------------------------ the founder starts a race without the countdown
    F(
        "pret",  # as them: a command for operators. The others wait for ten seconds
        "$execute unless score #$(i)_p mj_n matches 1 run return 0",
        "$execute if score #$(i)_s mj_n matches 9.. run return 0",  # the map comes back first
        "$execute if entity @a[scores={mj_lieu=$(n)},tag=!mj_rejoue] run return 0",
        "$execute if entity @a[scores={mj_encore=$(n)}] run return 0",  # somebody is on their way
        "$tag @a[scores={mj_lieu=$(n)}] remove mj_rejoue",
        f'$function {NS}:menu {{menu:"mj_lancer_$(i)"}}',
    )
    F("lance", *look("mj_lieu", "pret"))
    return dict(
        orders=[(ORDER, call("demande"))],
        tick=[f"execute as @a[scores={{mj_encore=1..}}] at @s run {call('attend')}"],
        second=[
            "tag @a[tag=mj_rejoue,scores={mj_lieu=0}] remove mj_rejoue",
            f"execute as @a[tag=mj_encore] unless score @s mj_encore matches 1.. run {call('oublie')}",
            f"execute as @a[scores={{mj_titre=1,mj_lieu={numeros.PLAYING}}},tag=mj_rejoue] at @s run {call('lance')}",
        ],
        load=[
            *(
                f"scoreboard objectives add {k} dummy"
                for k in ("mj_encore", "mj_derniere", "mj_enc_t", "mj_enc_e")
            ),
            # the numbers of the arenas may have changed with an update
            "scoreboard players reset * mj_encore",
            "scoreboard players reset * mj_derniere",
            f"data modify storage {ST} a set value {table(arenas)}",
        ],
    )
