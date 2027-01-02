"""The rooms of the duels: several games of the same kind at once, each with its own team size.

A player picks a game, then how many a side (« 2v2 »). This module finds the room: the one where others wait
for the same thing, else a free one. An evening led from MineControl shares everybody out between the rooms.

A room is an arena of its own (``g["id"]``). Its scores: ``mode`` players in a team, ``cap`` how many it takes,
``ici`` how many play or wait there, « libre » when friends may be more numerous in a team than its size.
A player on the way to a room holds its number in ``mj_va`` until they are there: two clicks on the same tick
never take the same last place.
"""

from moteur import veille
from outils.regles.duels import GREY, PINK_LINK, ROSE

WATCH, OPEN = 9, 8  # what a player asks for, besides the size of a team
SOON = 60  # seconds after the start during which a room still completes its teams
TOLD = 40  # the most that the window of a game can count (lobby/catalogue.py)
NAMES = {1: "Solo", 2: "Duo", 3: "Trio", 4: "Quatuor"}


def sides(size, teams):
    """« 2v2v2v2 »: what players call a size."""
    return "v".join([str(size)] * teams)


def order(number, size):
    """What the windows and the chat send: the game, then the size."""
    return 10 * number + size


def rooms(base, halls, kit, *, number, teams):
    """The functions of one game. halls: its rooms; number: the one of the game; kit.where(g): of a room."""
    B, NS, SNBT = base["id"], kit.NS, kit.SNBT
    sizes, crowd = base["modes"], base.get("crowd", max(base["modes"]))
    W = lambda name, *lines: kit.W(kit.fn / f"{name}.mcfunction", "\n".join(lines) + "\n")
    F = lambda name, *lines: W(f"salon/{B}/{name}", *lines)
    call = lambda name: f"function {NS}:salon/{B}/{name}"
    say = lambda who, *parts: f"tellraw {who} " + SNBT(["", {"text": "◆ ", "color": ROSE}, *parts])
    grey = lambda text: {"text": text, "color": GREY}
    title = {"text": base["name"], "color": base["hexa"], "bold": True}

    # ------------------------------------------------------------------ who is where
    F(
        "compte",
        *[
            line
            for g in halls
            for i, where in ((g["id"], kit.where(g)),)
            for line in (
                f"execute store result score #{i}_ici mj_n if entity"
                f" @a[tag=mj_{i},tag=!mj_pv_regarde,scores={{mj_lieu={where}}}]",
                f"execute store result score #a mj_n if entity @a[tag=!mj_{i},scores={{mj_va={where}}}]",
                f"scoreboard players operation #{i}_ici mj_n += #a mj_n",
                f"scoreboard players operation #{i}_reste mj_n = #{i}_cap mj_n",
                f"scoreboard players operation #{i}_reste mj_n -= #{i}_ici mj_n",
            )
        ],
    )
    for g in halls:
        i, where = g["id"], kit.where(g)
        s = lambda k: f"score #{i}_{k} mj_n"
        for size in sizes:
            W(
                f"{i}/mode_{size}",
                f"scoreboard players set #{i}_mode mj_n {size}",
                f"scoreboard players set #{i}_cap mj_n {size * teams}",
                f"scoreboard players set #{i}_libre mj_n 0",
                f"bossbar set {NS}:{i}_1 name " + SNBT(kit.bar_of(g, sides(size, teams))),
            )
        W(
            f"{i}/ouvert",  # can somebody still enter to play?
            f"execute if {s('ici')} >= #{i}_cap mj_n run return fail",
            f"execute if {s('p')} matches 0..1 run return 1",
            f"execute if {s('p')} matches 2 if {s('t')} matches ..4 run return 1",
            f"execute if {s('p')} matches 2 if {s('seul')} matches 1 run return 1",
            f"execute if {s('p')} matches 2 if {s('sec')} matches ..{SOON} run return 1",
            "return fail",
        )
        F(
            f"va_{i}",  # as a player
            f"scoreboard players set @s mj_va {where}",
            "scoreboard players set @s mj_va_t 40",
            veille.enter(NS, i),
        )
        F(
            f"mene_{i}",  # as a player who chose: a leader keeps the places of the group at the same tick
            call(f"va_{i}"),
            "execute unless entity @s[tag=mj_gr_chef] run return 0",
            f"scoreboard players set #lieu mj_n {where}",
            f"function {NS}:groupe/avec",
        )

    # ------------------------------------------------------------------ a player asks for a size
    for size in sizes:
        label = {"text": sides(size, teams), "color": "white", "bold": True}
        F(
            f"joue_{size}",
            f"execute unless entity @s[{kit.nowhere}] run return run "
            + say("@s", grey("Quitte d'abord ta partie : "), {"text": "/hub", "color": "white"}),
            call("compte"),
            "scoreboard players set #besoin mj_n 1",
            f"execute if entity @s[tag=mj_gr_chef] run function {NS}:groupe/combien",
            f"execute if score #besoin mj_n matches {size * teams + 1}.. run scoreboard players set #besoin mj_n {size * teams}",
            # back from a lost connection: the game that still counts on them
            *[
                f"execute if score @s mj_pv_no = #{g['id']}_no mj_n if score #{g['id']}_p mj_n matches 2"
                f" if score #{g['id']}_mode mj_n matches {size} if score #{g['id']}_seul mj_n matches 0"
                f" if score #{g['id']}_ici mj_n matches 1.. if score @s mj_pv_eq matches 1..4 run return run {call('mene_' + g['id'])}"
                for g in halls
            ],
            # those who wait for the same thing, where the whole group has a place
            *[
                f"execute if score #{g['id']}_mode mj_n matches {size} if score #{g['id']}_ici mj_n matches 1.."
                f" if score #{g['id']}_reste mj_n >= #besoin mj_n"
                f" if function {NS}:{g['id']}/ouvert run return run {call('mene_' + g['id'])}"
                for g in halls
            ],
            *[
                f"execute if score #{g['id']}_ici mj_n matches 0 if score #{g['id']}_p mj_n matches 0"
                f" run return run {call(f'ouvre_{g["id"]}_{size}')}"
                for g in halls
            ],
            # no room for all of the group together: better split than out
            *[
                f"execute if score #{g['id']}_mode mj_n matches {size} if score #{g['id']}_ici mj_n matches 1.."
                f" if function {NS}:{g['id']}/ouvert run return run {call('mene_' + g['id'])}"
                for g in halls
            ],
            say("@s", grey("Toutes les salles sont prises. Attends une fin de partie, ou regarde-en une.")),
            "playsound entity.villager.no master @s ~ ~ ~ 0.7 1",
        )
        for g in halls:
            F(
                f"ouvre_{g['id']}_{size}",
                f"function {NS}:{g['id']}/mode_{size}",
                say(
                    f"@a[{kit.nowhere}]",
                    {"selector": "@s"},
                    grey(" attend des joueurs : "),
                    title,
                    {"text": " "},
                    label,
                    {"text": "  "},
                    {
                        "text": "[Rejoindre]",
                        "color": PINK_LINK,
                        "bold": True,
                        "click_event": {
                            "action": "run_command",
                            "command": f"trigger mj_mode set {order(number, size)}",
                        },
                        "hover_event": {"action": "show_text", "value": "Clique pour jouer avec eux"},
                    },
                ),
                call(f"mene_{g['id']}"),
            )
    # ------------------------------------------------------------------ a group (groupes.py)
    for g in halls:
        i, where = g["id"], kit.where(g)
        F(
            f"suit_{i}",  # as a member: the room of the leader, else another one of the same size
            call("compte"),
            f"execute if function {NS}:{i}/ouvert run return run {call(f'va_{i}')}",
            *[
                f"execute if score #{i}_mode mj_n matches {size} run return run {call(f'joue_{size}')}"
                for size in sizes
            ],
        )
        # as the leader, the members tagged mj_gr_moi: who has not chosen a team goes with the others
        friends = f"tag=mj_gr_moi,tag=mj_pv_salle,scores={{mj_lieu={where}}}"
        others = lambda t: f"@a[tag=!mj_gr_moi,tag=mj_pv_salle,scores={{mj_lieu={where},mj_eq={t}}}]"
        room = lambda t: [
            f"execute store result score #c mj_n if entity {others(t)}",
            "scoreboard players operation #c mj_n += #n mj_n",
        ]
        F(
            f"ensemble_{i}",
            f"execute store result score #n mj_n if entity @a[{friends}]",
            "execute unless score #n mj_n matches 2.. run return 0",
            f"execute if score #n mj_n > #{i}_mode mj_n run return 0",
            *[
                line
                for how in ("if score @s mj_eq matches {} ", "")  # the leader's team first
                for t in range(1, teams + 1)
                for line in (
                    *room(t),
                    f"execute {how.format(t)}if score #c mj_n <= #{i}_mode mj_n"
                    f" run return run {call(f'ensemble_{i}_{t}')}",
                )
            ],
        )
        for t in range(1, teams + 1):
            F(
                f"ensemble_{i}_{t}",
                f"scoreboard players set @a[{friends[:-1]},mj_eq=0}}] mj_eq_v {t}",
                say(
                    f"@a[{friends}]",
                    grey("Ton groupe joue dans la même équipe. La laine permet d'en changer."),
                ),
            )
    F(
        "regarde",  # the room with the most players among those that play
        f"execute unless entity @s[{kit.nowhere}] run return 0",
        call("compte"),
        "scoreboard players set #a mj_n 0",
        *[
            f"execute if score #{g['id']}_p mj_n matches 1..2 run scoreboard players operation #a mj_n > #{g['id']}_ici mj_n"
            for g in halls
        ],
        *[
            f"execute if score #a mj_n matches 1.. if score #{g['id']}_p mj_n matches 1..2"
            f' if score #{g["id"]}_ici mj_n = #a mj_n run return run function {NS}:menu {{menu:"mj_voir_{g["id"]}"}}'
            for g in halls
        ],
        say("@s", grey("Personne ne joue à ce jeu pour l'instant.")),
    )

    # ------------------------------------------------------------------ the window of the sizes
    F(
        "prepare",  # the first free room wakes up while the player chooses, at the gate only: « compte » has just run
        *[
            f"execute if score #{g['id']}_p mj_n matches 0 if score #{g['id']}_ici mj_n matches 0"
            f" run return run {veille.wake(NS, g['id'])}"
            for g in halls
        ],
    )
    F(
        "fenetre",  # for each size, how many wait (w) and how many games are under way (g)
        call("compte"),
        *[
            line
            for size in sizes
            for line in (
                "scoreboard players set #w mj_n 0",
                "scoreboard players set #g mj_n 0",
                *(
                    f"execute if score #{g['id']}_mode mj_n matches {size} if score #{g['id']}_ici mj_n matches 1.."
                    f" if function {NS}:{g['id']}/ouvert run scoreboard players operation #w mj_n += #{g['id']}_ici mj_n"
                    for g in halls
                ),
                *(
                    f"execute if score #{g['id']}_mode mj_n matches {size} if score #{g['id']}_ici mj_n matches 1.."
                    f" if score #{g['id']}_p mj_n matches 2 if score #{g['id']}_seul mj_n matches 0"
                    f" if score #{g['id']}_t mj_n matches 5.. run scoreboard players add #g mj_n 1"
                    for g in halls
                ),
                f"execute if score #w mj_n matches {TOLD + 1}.. run scoreboard players set #w mj_n {TOLD}",
                f"execute store result storage {NS}:salon a.w{size} int 1 run scoreboard players get #w mj_n",
                f"execute store result storage {NS}:salon a.g{size} int 1 run scoreboard players get #g mj_n",
            )
        ],
        f'function {NS}:menu/aimes {{n:{number},ou:"{NS}:salon"}}',
        f"{call('fenetre_ouvre')} with storage {NS}:salon a",
    )
    F(
        "fenetre_ouvre",
        f"$zmenu open mj_{B} @s false " + " ".join(f"{k}{size}:$({k}{size})" for size in sizes for k in "wg") + " f:$(f)",
    )
    F(
        "demande",  # as who asked, #q: a size, or one of the two others
        *[f"execute if score #q mj_n matches {size} run return run {call(f'joue_{size}')}" for size in sizes],
        f"execute if score #q mj_n matches {WATCH} run return run {call('regarde')}",
        f"execute if score #q mj_n matches {OPEN} run {call('fenetre')}",
    )

    # ------------------------------------------------------------------ an evening: everybody is shared out
    last = len(halls)
    F(
        "repartit",
        "tag @a remove mj_rep",
        f"tag @a[{kit.nowhere}] add mj_rep",
        "execute store result score #rep_n mj_n if entity @a[tag=mj_rep]",
        "execute if score #rep_n mj_n matches 0 run return 0",
        # as few rooms as it takes, then the size that seats everybody
        "scoreboard players operation #rep_k mj_n = #rep_n mj_n",
        f"scoreboard players add #rep_k mj_n {crowd * teams - 1}",
        f"scoreboard players set #rep_d mj_n {crowd * teams}",
        "scoreboard players operation #rep_k mj_n /= #rep_d mj_n",
        f"execute if score #rep_k mj_n matches {last + 1}.. run scoreboard players set #rep_k mj_n {last}",
        f"scoreboard players set #rep_d mj_n {teams}",
        "scoreboard players operation #rep_d mj_n *= #rep_k mj_n",
        "scoreboard players operation #rep_z mj_n = #rep_n mj_n",
        "scoreboard players operation #rep_z mj_n += #rep_d mj_n",
        "scoreboard players remove #rep_z mj_n 1",
        "scoreboard players operation #rep_z mj_n /= #rep_d mj_n",
        f"execute if score #rep_z mj_n matches {max(sizes) + 1}.. run scoreboard players set #rep_z mj_n {max(sizes)}",
        *[
            f"execute if score #rep_k mj_n matches {k}.. if score #rep_z mj_n matches {size} run function {NS}:{g['id']}/mode_{size}"
            for k, g in enumerate(halls, 1)
            for size in sizes
        ],
        *[f"scoreboard players set #{g['id']}_libre mj_n 1" for g in halls],
        "scoreboard players set #rep_j mj_n 0",
        f"execute as @a[tag=mj_rep,sort=random] at @s run {call('repartit_un')}",
        "tag @a remove mj_rep",
    )
    F(
        "repartit_un",
        "scoreboard players add #rep_j mj_n 1",
        "execute if score #rep_j mj_n > #rep_k mj_n run scoreboard players set #rep_j mj_n 1",
        *[
            f"execute if score #rep_j mj_n matches {k} run return run {call('va_' + g['id'])}"
            for k, g in enumerate(halls, 1)
        ],
    )


def shared(kit, bases):
    """Once for all the games. bases: (number, id)."""
    NS = kit.NS
    kit.W(
        kit.fn / "salon/demande.mcfunction",  # as who sent an order
        "\n".join(
            (
                "scoreboard players operation #q mj_n = @s mj_mode",
                "scoreboard players set @s mj_mode 0",
                "scoreboard players enable @s mj_mode",
                "scoreboard players operation #r mj_n = #q mj_n",
                "scoreboard players operation #r mj_n /= #10 mj_n",
                "scoreboard players operation #q mj_n %= #10 mj_n",
                *(
                    f"execute if score #r mj_n matches {number} run function {NS}:salon/{base}/demande"
                    for number, base in bases
                ),
            )
        )
        + "\n",
    )
    return dict(
        tick=[
            f"execute as @a[scores={{mj_mode=1..}}] at @s run function {NS}:salon/demande",
            "execute as @a[scores={mj_va_t=1}] run scoreboard players reset @s mj_va",
            "scoreboard players remove @a[scores={mj_va_t=1..}] mj_va_t 1",
        ],
        second=["scoreboard players enable @a mj_mode"],
        load=[
            "scoreboard objectives add mj_mode trigger",
            "scoreboard objectives add mj_va dummy",
            "scoreboard objectives add mj_va_t dummy",
            "scoreboard players set #10 mj_n 10",
        ],
    )
