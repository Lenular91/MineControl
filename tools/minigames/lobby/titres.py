"""The titles before a name: the founder and the admins of the server (ADR 0072).

MineControl gives the list with one command, ``titres/maj``, at each start and when it changes; the score
``mj_titre`` keeps it. A title is the prefix of a team of the game: the name above the head and the player list
show it, and the chat too with a setting of Paper that MineControl writes. The player list sorts by team, so
everybody without one gets a plain team that comes after.

A team of a game always wins: only players in none, or in one of these, are moved. In the games with secrets,
a title would give its owner away: it is taken off as soon as they enter. A race has a team where nobody pushes
anybody: each title has a second one like it.
"""

from lobby import couronne
from moteur import numeros

FOUNDER, ADMIN, PLAIN = "mj_a_fondateur", "mj_b_admin", "mj_c_joueur"  # the player list follows this order
RACE = "_course"
TEAMS = (
    (
        1,
        FOUNDER,
        "light_purple",
        [couronne.PART, {"text": " FONDATEUR ", "color": "#ffd166"}],
    ),
    (2, ADMIN, "white", [{"text": "✿ ", "color": "#ff9ecf"}, {"text": "ADMIN ", "color": "#8fe0b0"}]),
)


def write(kit, arenas, races):
    """arenas: the numbers of those where a title may stay. Watchers, above 100, keep theirs.
    races: those whose players are in the team ``mj_course``."""
    NS = kit.NS
    F = lambda name, *lines: kit.W(kit.fn / f"titres/{name}.mcfunction", "\n".join(lines) + "\n")
    call = lambda name: f"function {NS}:titres/{name}"
    ST = f"storage {NS}:titres"
    F(
        "maj",
        "scoreboard players reset * mj_titre",
        f"$data modify {ST} joueurs set value $(joueurs)",
        f"execute if data {ST} joueurs[0] run {call('suivant')}",
        call("seconde"),
    )
    F(
        "suivant",
        f"{call('un')} with {ST} joueurs[0]",
        f"data remove {ST} joueurs[0]",
        f"execute if data {ST} joueurs[0] run {call('suivant')}",
    )
    F("un", "$scoreboard players set $(nom) mj_titre $(rang)")
    F(
        "seconde",
        *[
            f"team join {team}{RACE} @a[team=mj_course,scores={{mj_titre={rank}}}]"
            for rank, team, _, _ in TEAMS
        ],
        *[f"execute as @a[team={team}] run {call('pose')}" for team in ("", FOUNDER, ADMIN, PLAIN)],
        *[
            f"execute as @a[team={team}{RACE}] "
            + "".join(f"unless score @s mj_lieu matches {n} " for n in races)
            + f"run {call('pose')}"
            for _, team, _, _ in TEAMS
        ],
    )
    F(
        "pose",
        "scoreboard players set #titre mj_n 0",
        "execute if score @s mj_titre matches 1.. run scoreboard players operation #titre mj_n = @s mj_titre",
        "scoreboard players set #ici mj_n 0",
        f"execute unless score @s mj_lieu matches {numeros.PLAYING} run scoreboard players set #ici mj_n 1",
        *[f"execute if score @s mj_lieu matches {n} run scoreboard players set #ici mj_n 1" for n in arenas],
        "execute if score #ici mj_n matches 0 run scoreboard players set #titre mj_n 0",
        # a team is only joined once: each time tells every player
        *[
            f"execute if score #titre mj_n matches {rank} if entity @s[team=!{team}] run team join {team} @s"
            for rank, team, _, _ in TEAMS
        ],
        f"execute if score #titre mj_n matches 0 if entity @s[team=!{PLAIN}] run team join {PLAIN} @s",
    )
    return dict(
        second=[call("seconde")],
        load=[
            "scoreboard objectives add mj_titre dummy",
            f"team add {PLAIN}",
            f"team modify {PLAIN} seeFriendlyInvisibles false",  # as without a team
            *[
                line
                for _, base, color, prefix in TEAMS
                for team in (base, base + RACE)
                for line in (
                    f"team add {team}",
                    f"team modify {team} seeFriendlyInvisibles false",
                    f"team modify {team} color {color}",
                    f"team modify {team} prefix "
                    + kit.SNBT(["", *({"bold": True, **part} for part in prefix)]),
                )
            ],
            *[f"team modify {team}{RACE} collisionRule never" for _, team, _, _ in TEAMS],
        ],
    )
