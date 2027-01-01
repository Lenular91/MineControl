"""The arenas sleep: only those that somebody asks for are loaded (ADR 0099).

A loaded chunk costs memory, and time at each tick, whether somebody sees it or not. At rest only the lobby is loaded.
An arena wakes up when a player asks for it, by any way in (« entre »): they are sent in as soon as it is ready, in less
than a second. It falls asleep after a minute without a game, a player, nor anybody on their way.

« forceload » reads its chunks one after the other, and the game stands still meanwhile: 0.2 s for a map. But a loaded
chunk has its neighbours read in the background, two chunks around. So an arena first loads a sparse grid of chunks, a
few in each tick, then all the others, which are already there and cost nearly nothing. One arena at a time.

Storage ``minijeux:veille``: ``a.<id>`` what to know of an arena (i its id, n its number, s that of its balcony, g the
grid, r the strips), ``noms`` the ids by number, with what a spectator needs, ``file`` the arenas that wake up, the first
one is at work, ``debout`` those that are not asleep and ``reveils`` how long the last ones took to wake up: MineControl
reads both, with one question whatever the number of arenas (ADR 0104).
Scores (mj_n): #<id>_veille 0 asleep, 1 waking up, 2 awake; #<id>_veille_t the seconds before it sleeps; #<id>_veille_d
which signs it has. Not « _ev »: BedWars counts its events there. #eveillees: how many arenas are not asleep, counted
again each second; at 0, nothing runs for them (« arene/tic », « arene/seconde »). #reprise 1: those that sleep run once,
to tidy what a crash left. Of a player: mj_attend the number of the arena they wait for, mj_att_t the game time when they
stop waiting.
"""

import json

from moteur import numeros

DELAY = 60  # seconds alone before an arena sleeps
GRID, STRIPS = 3, 2  # orders in one tick
READ = 5  # ticks left to the game to read the neighbours of the grid
PATIENCE = 120  # ticks before a player is sent in anyway: the rest is then loaded at once (« vite »)
REACH = 2  # chunks around a loaded one that the game reads by itself
STORE = "minijeux:veille"
WAKES = 20  # the last ones that are kept


def chunks(area):
    x1, z1, x2, z2 = (v >> 4 for v in area)
    return x1, z1, x2, z2


def spots(low, high):
    """The fewest chunks of a line whose neighbours are the whole line."""
    if high - low < 2 * REACH:
        return [(low + high) // 2]
    found = [*range(low + REACH, high - REACH + 1, 2 * REACH + 1)]
    return found if found[-1] == high - REACH else [*found, high - REACH]


def row(number, name, area):
    x1, z1, x2, z2 = chunks(area)
    assert z2 - z1 < 256
    return {
        "i": name,
        "n": number,
        "s": numeros.BALCONY + number,  # who watches it from its balcony
        "g": [{"x": 16 * x, "z": 16 * z} for x in spots(x1, x2) for z in spots(z1, z2)],
        "r": [{"x": 16 * x, "z": 16 * z1, "u": 16 * x, "v": 16 * z2} for x in range(x1, x2 + 1)],
    }


def enter(NS, i):
    """As a player: sent into the arena as soon as it is awake."""
    return f'function {NS}:veille/entre {{i:"{i}"}}'


def wake(NS, i):
    return f'function {NS}:veille/reveille {{i:"{i}"}}'


def guard(NS, i):
    """The countdown starts: an arena entered by its own command may not be ready."""
    return f"execute unless score #{i}_veille mj_n matches 2 run function {NS}:veille/vite with storage {STORE} a.{i}\n"


def count(NS, i):
    """Each second, for an arena that is awake: how long it has been alone."""
    return f"execute if score #{i}_veille mj_n matches 2 run function {NS}:veille/compte with storage {STORE} a.{i}"


def of(NS, score, order):
    """Runs an order with the arena ({i}) that a player is in or watches."""
    return [
        f"scoreboard players operation #a mj_n = {score}",
        numeros.arena("#a mj_n"),
        f"execute store result storage {STORE} q.n int 1 run scoreboard players get #a mj_n",
        f"data modify storage {STORE} q.f set value " + json.dumps(order.removeprefix("function ")),
        f"function {NS}:veille/de with storage {STORE} q",
    ]


def write(kit, dim, arenas, drawn):
    """arenas: (number, id, area to load, more to know of it), in the order of the numbers; drawn: the MAP once drawn."""
    NS = kit.NS
    F = lambda name, *lines: kit.W(kit.fn / f"veille/{name}.mcfunction", "\n".join(lines) + "\n")
    call = lambda name: f"function {NS}:veille/{name}"
    first = f"{STORE} file[0]"
    say = "title @s actionbar " + kit.SNBT(
        [{"text": "◆ ", "color": "#ff9ecf"}, {"text": "la carte s'ouvre dans un instant", "color": "white"}]
    )

    # ------------------------------------------------------------------ waking up
    F(
        "reveille",
        f"$scoreboard players set #$(i)_veille_t mj_n {DELAY}",
        "$execute if score #$(i)_veille mj_n matches 1..2 run return 0",
        "$scoreboard players set #$(i)_veille mj_n 1",
        "scoreboard players set #eveillees mj_n 1",  # at once; « arene/seconde » counts them
        f"$data modify storage {STORE} file append from storage {STORE} a.$(i)",
        f'$data modify storage {STORE} debout append value {{i:"$(i)"}}',
        f"$stopwatch create {NS}:$(i)",  # the real time: that of the game stands still while it loads
        f"$stopwatch restart {NS}:$(i)",
    )
    F(
        "pas",  # each tick, while an arena wakes up
        f"{call('tete')} with storage {first}",
        f"execute unless score #tete mj_n matches 1 run return run data remove storage {first}",  # done at once meanwhile
        "execute if score #veille mj_n matches 1.. run return run scoreboard players remove #veille mj_n 1",
        f"execute if data storage {first}.g[0] run return run {call('grille')}",
        f"execute if data storage {first}.r[0] run return run {call('bandes')}",
        f"{call('eveillee')} with storage {first}",
        f"data remove storage {first}",
    )
    F("tete", "$scoreboard players operation #tete mj_n = #$(i)_veille mj_n")
    for name, one, key, many, pause in (
        ("grille", "ticket", "g", GRID, READ),
        ("bandes", "bande", "r", STRIPS, 1),
    ):
        F(
            name,
            *(
                line
                for _ in range(many)
                for line in (
                    f"execute if data storage {first}.{key}[0] run {call(one)} with storage {first}.{key}[0]",
                    f"data remove storage {first}.{key}[0]",
                )
            ),
            f"execute unless data storage {first}.{key}[0] run scoreboard players set #veille mj_n {pause}",
        )
    F("ticket", f"$execute in {dim} run forceload add $(x) $(z)")
    F("bande", f"$execute in {dim} run forceload add $(x) $(z) $(u) $(v)")
    F(
        "eveillee",
        "$scoreboard players set #$(i)_veille mj_n 2",
        # its signs and characters, once after an update or a new drawing
        f"$execute unless score #$(i)_veille_d mj_n = #deco mj_n run function {NS}:deco/$(i)",
        "$scoreboard players operation #$(i)_veille_d mj_n = #deco mj_n",
        f"$execute store result score #veille_ms mj_n run stopwatch query {NS}:$(i) 1000",
        f"$stopwatch remove {NS}:$(i)",
        f'$data modify storage {STORE} reveils append value {{i:"$(i)",ms:0}}',
        f"execute store result storage {STORE} reveils[-1].ms int 1 run scoreboard players get #veille_ms mj_n",
        f"execute if data storage {STORE} reveils[{WAKES}] run data remove storage {STORE} reveils[0]",
    )
    F(
        "vite",  # all at once: the game would start on half a map
        f'${call("reveille")} {{i:"$(i)"}}',
        f"$data modify storage {STORE} t set from storage {STORE} a.$(i)",
        call("vite_suite"),
        f"{call('eveillee')} with storage {STORE} t",
    )
    F(
        "vite_suite",
        f"execute unless data storage {STORE} t.r[0] run return 0",
        f"{call('bande')} with storage {STORE} t.r[0]",
        f"data remove storage {STORE} t.r[0]",
        call("vite_suite"),
    )

    # ------------------------------------------------------------------ falling asleep
    nobody = "".join(
        f" unless entity @a[scores={{{score}=$({where})}}]"
        for score, where in (
            ("mj_lieu", "n"),
            ("mj_lieu", "s"),
            ("mj_encore", "n"),
            ("mj_attend", "n"),
            ("mj_va", "n"),
        )
    )
    F(
        "compte",  # each second, for an arena that is awake
        f"$execute unless score #$(i)_p mj_n matches 1..3 unless entity @a[tag=mj_$(i)]{nobody}"
        f" run return run {call('seule')} with storage {STORE} a.$(i)",
        f"$scoreboard players set #$(i)_veille_t mj_n {DELAY}",
    )
    F(
        "seule",
        f"execute unless score #carte mj_n matches {drawn} run return 0",  # it would unload what is being drawn
        "$scoreboard players remove #$(i)_veille_t mj_n 1",
        "$execute if score #$(i)_veille_t mj_n matches 1.. run return 0",
        "$scoreboard players set #$(i)_veille mj_n 0",
        f'$data remove storage {STORE} debout[{{i:"$(i)"}}]',
        f"$data modify storage {STORE} t set from storage {STORE} a.$(i)",
        call("endort"),
    )
    F(
        "endort",
        f"execute unless data storage {STORE} t.r[0] run return 0",
        f"{call('lache')} with storage {STORE} t.r[0]",
        f"data remove storage {STORE} t.r[0]",
        call("endort"),
    )
    F("lache", f"$execute in {dim} run forceload remove $(x) $(z) $(u) $(v)")

    # ------------------------------------------------------------------ the way in
    F(
        "entre",  # as a player
        f'$execute if score @s mj_lieu matches 1.. run return run function {NS}:menu {{menu:"mj_entrer_$(i)"}}',
        f'${call("reveille")} {{i:"$(i)"}}',
        f'$execute if score #$(i)_veille mj_n matches 2 run return run function {NS}:menu {{menu:"mj_entrer_$(i)"}}',
        f"$execute store result score @s mj_attend run data get storage {STORE} a.$(i).n",
        "execute store result score @s mj_att_t run time query gametime",
        f"scoreboard players add @s mj_att_t {PATIENCE}",
        say,
    )
    F(
        "attend",  # each tick, as who waits; #now: the game time
        "execute if score @s mj_lieu matches 1.. run return run scoreboard players set @s mj_attend 0",
        # they left the server meanwhile: they come back to the lobby
        "execute if score #now mj_n > @s mj_att_t run return run scoreboard players set @s mj_attend 0",
        "execute if score @s mj_va matches 1.. run scoreboard players set @s mj_va_t 40",  # their place is kept
        f"execute store result storage {STORE} q.n int 1 run scoreboard players get @s mj_attend",
        f"{call('attend_n')} with storage {STORE} q",
    )
    F("attend_n", f"${call('attend_i')} with storage {STORE} noms[$(n)]")
    F(
        "attend_i",
        "$execute unless score #$(i)_veille mj_n matches 2 unless score #now mj_n = @s mj_att_t run return 0",
        "scoreboard players set @s mj_attend 0",
        f'$function {NS}:menu {{menu:"mj_entrer_$(i)"}}',
    )
    F(
        "vitrine",  # as a player at the gate of a game that has a single map: it wakes up while they read
        f'${call("reveille")} {{i:"$(i)"}}',
        f'$function {NS}:menu {{menu:"mj_$(i)"}}',
    )

    # ------------------------------------------------------------------ a start of the server
    F("ici", *of(NS, "@s mj_lieu", call("reveille")))  # as who is in an arena, or on its balcony
    F("de", f"$function $(f) with storage {STORE} noms[$(n)]")
    compact = lambda what: json.dumps(what, separators=(",", ":"))
    F(
        "remise",
        f"execute in {dim} run forceload remove all",
        *(f"data modify storage {STORE} {name} set value []" for name in ("file", "debout", "reveils")),
        "scoreboard players set #veille mj_n 0",
        "scoreboard players set #eveillees mj_n 0",
        "scoreboard players set #reprise mj_n 1",
        f"data modify storage {STORE} noms set value "
        + compact([{}, *({"i": i} | more for _, i, _, more in arenas)]),
        *(
            line
            for number, i, area, _ in arenas
            for line in (
                f"data modify storage {STORE} a.{i} set value {compact(row(number, i, area))}",
                f"scoreboard players set #{i}_veille mj_n 0",
            )
        ),
        f"execute as @a[scores={{mj_lieu=1..}}] run {call('ici')}",
    )
    return dict(
        tick=[
            f"execute if data storage {first} run {call('pas')}",
            "execute store result score #now mj_n run time query gametime",
            f"execute as @a[scores={{mj_attend=1..}}] at @s run {call('attend')}",
        ],
        load=[
            "scoreboard objectives add mj_attend dummy",
            "scoreboard objectives add mj_att_t dummy",
            call("remise"),
        ],
    )
