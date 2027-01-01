"""The groups players make themselves: /party (ADR 0071).

A player invites others, who answer in the chat. When the leader enters an arena, the members who are in the
lobby follow; those who play elsewhere get a link. Nothing here needs an operator: the command and the links
only run these functions.

Scores: ``mj_gr`` the number of a player's group, 0 for none; ``mj_num`` a number for each player, what the links
of the chat send; ``mj_gr_inv`` the group that invites them and ``mj_gr_inv_t`` the seconds left to answer.
Tags: ``mj_gr_chef`` the leader; ``mj_gr_moi`` the members of the group at work (#g); ``mj_gr_vise`` who an order
is about; ``mj_gr_lit`` who reads the panel.

What a player types is kept in a storage and only compared, never put in a command.
"""

from moteur import numeros
from outils.regles.duels import GREY, PINK_LINK, ROSE

PANEL, ACCEPT, REFUSE, LEAVE, DISBAND, REJOIN = range(1, 7)
INVITE, KICK, LEAD, STEP = 1, 2, 3, 10000  # INVITE * STEP + mj_num
ANSWER = 60  # seconds to answer
AWAY = 6000  # ticks a player may be disconnected and still be in the group
ORPHAN = 30  # seconds without a leader before another one is chosen
ALONE = 120  # seconds a group of one lasts
NOTHING = "-"  # what the menu plugin gives for a word that was not typed
WORDS = {
    "invite": ("inviter", "invite", "add"),
    "accepte": ("accepter", "accept", "rejoindre", "join"),
    "refuse": ("refuser", "deny"),
    "quitte": ("quitter", "leave"),
    "exclut": ("exclure", "kick"),
    "nomme": ("chef", "promote"),
    "dissout": ("dissoudre", "disband"),
    "panneau": ("liste", "list"),
}
SHOWN = ("inviter", "accepter", "refuser", "liste", "quitter", "exclure", "chef", "dissoudre", "aide")


def command(NS):
    """/party, for the menu plugin."""
    store = f"{NS}:groupe"
    word = lambda name, **more: {
        "name": name,
        "type": "string",
        "isRequired": False,
        "default-value": NOTHING,
        **more,
    }
    return {
        "command": "party",
        "aliases": ["groupe", "p"],
        "arguments": [word("action", **{"auto-completion": list(SHOWN)}), word("joueur")],
        "actions": [
            {
                "type": "console_command",
                "commands": [
                    f"data remove storage {store} dit",
                    f"data remove storage {store} nom",
                    f'data modify storage {store} dit set value "%action%"',
                    f'data modify storage {store} nom set value "%joueur%"',
                    f"execute as %player% at @s run function {NS}:groupe/commande",
                ],
            }
        ],
    }


def write(kit, arenas):
    """arenas: number, id, order that enters it as a player, whether that order takes a whole group to a duel."""
    NS, SNBT = kit.NS, kit.SNBT
    ST = f"{NS}:groupe"
    F = lambda name, *lines: kit.W(kit.fn / f"groupe/{name}.mcfunction", "\n".join(lines) + "\n")
    call = lambda name: f"function {NS}:groupe/{name}"
    tell = lambda who, *parts: f"tellraw {who} " + SNBT(["", {"text": "◆ ", "color": ROSE}, *parts])
    line = lambda who, *parts: f"tellraw {who} " + SNBT(["", *parts])
    grey = lambda text: {"text": text, "color": GREY}
    link = lambda text, order, hint, col=PINK_LINK: {
        "text": f"[{text}]",
        "color": col,
        "bold": True,
        "click_event": {"action": "run_command", "command": f"trigger mj_groupe set {order}"},
        "hover_event": {"action": "show_text", "value": hint},
    }
    sound = lambda who, what, pitch=1: (
        f"execute as {who} at @s run playsound {what} master @s ~ ~ ~ 0.7 {pitch}"
    )
    no = "playsound entity.villager.no master @s ~ ~ ~ 0.7 1"
    me, them = {"selector": "@s"}, {"selector": "@a[tag=mj_gr_vise]"}
    US, SEEN = "@a[tag=mj_gr_moi]", "@a[tag=mj_gr_vise,limit=1]"
    BOSS = "@a[tag=mj_gr_moi,tag=mj_gr_chef,limit=1]"
    free = kit.nowhere
    mine = ["scoreboard players operation #g mj_n = @s mj_gr", call("miens")]
    refused = lambda when, *parts: f"execute {when} run return run " + tell("@s", *parts)
    leads = [
        refused("unless score @s mj_gr matches 1..", grey("Tu n'es pas dans un groupe.")),
        refused("if entity @s[tag=!mj_gr_chef]", grey("Seul le chef du groupe peut le faire.")),
    ]

    F(
        "miens",  # of the group #g
        "tag @a remove mj_gr_moi",
        "execute if score #g mj_n matches 1.. as @a[scores={mj_gr=1..}] if score @s mj_gr = #g mj_n"
        " run tag @s add mj_gr_moi",
    )

    # ------------------------------------------------------------------ what a player asks for
    F(
        "commande",  # as who typed it: the words are in the storage
        "tag @a remove mj_gr_vise",
        f"execute unless data storage {ST} dit run return run {call('panneau')}",
        f'execute if data storage {ST} {{dit:"{NOTHING}"}} run return run {call("panneau")}',
        f'execute if data storage {ST} nom unless data storage {ST} {{nom:"{NOTHING}"}} run {call("cherche")}',
        *[
            f'execute if data storage {ST} {{dit:"{word}"}} run return run {call(name)}'
            for name, words in WORDS.items()
            for word in words
        ],
        f'execute if data storage {ST} {{dit:"aide"}} run return run {call("aide")}',
        f"data modify storage {ST} nom set from storage {ST} dit",  # /party Bob
        call("cherche"),
        f"execute if entity {SEEN} run return run {call('invite')}",
        call("aide"),
    )
    HEAD = "@e[type=item_display,tag=mj_gr_tete,limit=1]"
    F(
        "cherche",  # tags the player whose name was typed
        'summon item_display ~ ~ ~ {Tags:["mj_gr_tete"]}',
        f"execute as @a run {call('compare')}",
        "kill @e[type=item_display,tag=mj_gr_tete]",
    )
    F(
        "compare",  # a player's head is where the game writes a name we can read
        f"loot replace entity {HEAD} contents loot {NS}:tete",
        f'data modify storage {ST} vu set from entity {HEAD} item.components."minecraft:profile".name',
        f"execute store success score #d mj_n run data modify storage {ST} vu set from storage {ST} nom",
        "execute if score #d mj_n matches 0 run tag @s add mj_gr_vise",
    )
    F(
        "demande",  # as who clicked
        "scoreboard players operation #q mj_n = @s mj_groupe",
        "scoreboard players set @s mj_groupe 0",
        "scoreboard players enable @s mj_groupe",
        "tag @a remove mj_gr_vise",
        *[
            f"execute if score #q mj_n matches {order} run return run {call(name)}"
            for order, name in (
                (PANEL, "panneau"),
                (ACCEPT, "accepte"),
                (REFUSE, "refuse"),
                (LEAVE, "quitte"),
                (DISBAND, "dissout"),
                (REJOIN, "rejoint"),
            )
        ],
        "scoreboard players operation #o mj_n = #q mj_n",
        f"scoreboard players operation #o mj_n /= #{STEP} mj_n",
        f"scoreboard players operation #q mj_n %= #{STEP} mj_n",
        "execute as @a if score @s mj_num = #q mj_n run tag @s add mj_gr_vise",
        *[
            f"execute if score #o mj_n matches {order} run return run {call(name)}"
            for order, name in ((INVITE, "invite"), (KICK, "exclut"), (LEAD, "nomme"))
        ],
    )
    F(
        "aide",
        line("@s", {"text": "✿ Jouer en groupe", "color": ROSE, "bold": True}),
        *[
            line("@s", {"text": f"  {what}", "color": PINK_LINK}, grey(f"  {why}"))
            for what, why in (
                ("/party", "ton groupe, et qui inviter"),
                ("/party Pseudo", "inviter un joueur"),
                ("/party quitter", "sortir du groupe"),
                ("/party exclure Pseudo", "pour le chef"),
                ("/party chef Pseudo", "donner sa place"),
                ("/party dissoudre", "pour le chef"),
            )
        ],
        line("@s", grey("Quand le chef entre dans un jeu, tout le groupe le suit.")),
    )

    # ------------------------------------------------------------------ in and out
    F(
        "cree",
        "scoreboard players add #gr_num mj_n 1",
        "scoreboard players operation @s mj_gr = #gr_num mj_n",
        "scoreboard players operation @s mj_gr_vu = #temps mj_n",
        call("prend_la_tete"),
    )
    F(
        "prend_la_tete",  # as the one who leads from now on
        "scoreboard players add #gr_rang mj_n 1",
        "scoreboard players operation @s mj_gr_rang = #gr_rang mj_n",
        "scoreboard players operation @s mj_gr_l = @s mj_lieu",  # the group follows from the next arena
        *[f"scoreboard players set @s mj_gr_{k} 0" for k in ("seul", "off", "suit", "eq")],
        "tag @s add mj_gr_chef",
    )
    F(
        "devient_chef",  # in the group #g
        call("miens"),
        f"tag {US} remove mj_gr_chef",
        call("prend_la_tete"),
        tell(US, me, grey(" est maintenant le chef du groupe.")),
    )
    F(
        "invite",
        refused(
            "if entity @s[tag=!mj_gr_chef,scores={mj_gr=1..}]", grey("Seul le chef du groupe peut inviter.")
        ),
        f"execute unless entity {SEEN} run return run {call('inconnu')}",
        refused("if entity @s[tag=mj_gr_vise]", grey("C'est toi ! Invite quelqu'un d'autre.")),
        "scoreboard players operation #g mj_n = @s mj_gr",
        refused(
            f"if score #g mj_n matches 1.. if score {SEEN} mj_gr = #g mj_n",
            them,
            grey(" est déjà dans ton groupe."),
        ),
        refused(
            f"if score #g mj_n matches 1.. if score {SEEN} mj_gr_inv_t matches 1.."
            f" if score {SEEN} mj_gr_inv = #g mj_n",
            them,
            grey(" n'a pas encore répondu."),
        ),
        f"execute unless score #g mj_n matches 1.. run {call('cree')}",
        "scoreboard players set @s mj_gr_seul 0",
        "scoreboard players operation @a[tag=mj_gr_vise] mj_gr_inv = @s mj_gr",
        f"scoreboard players set @a[tag=mj_gr_vise] mj_gr_inv_t {ANSWER}",
        tell(
            "@a[tag=mj_gr_vise]",
            me,
            grey(" t'invite dans son groupe.  "),
            link("Accepter", ACCEPT, "Vous irez dans les jeux ensemble", "#8fe08f"),
            {"text": " "},
            link("Refuser", REFUSE, "Rester de ton côté", "#ff7a7a"),
        ),
        sound("@a[tag=mj_gr_vise]", "block.note_block.chime", 1.4),
        tell("@s", grey("Invitation envoyée à "), them, grey(f". Il reste {ANSWER} secondes pour répondre.")),
    )
    F(
        "inconnu",
        tell("@s", grey("Personne en ligne n'a exactement ce nom.")),
        no,
        call("panneau"),
    )
    F(
        "accepte",
        "execute unless score @s mj_gr_inv_t matches 1.. if score @s mj_gr matches 1.. run return run "
        + call("rejoint"),
        refused("unless score @s mj_gr_inv_t matches 1..", grey("Aucune invitation ne t'attend.")),
        "scoreboard players set @s mj_gr_inv_t 0",
        "scoreboard players operation #g mj_n = @s mj_gr_inv",
        call("miens"),
        refused(f"unless entity {US}", grey("Ce groupe n'existe plus.")),
        "execute if entity @s[tag=mj_gr_moi] run return 0",
        f"execute if score @s mj_gr matches 1.. run {call('quitte')}",
        "scoreboard players operation @s mj_gr = @s mj_gr_inv",
        "scoreboard players operation @s mj_gr_vu = #temps mj_n",
        "scoreboard players set @s mj_gr_off 0",
        *mine,
        tell(US, me, grey(" rejoint le groupe.")),
        sound(US, "block.note_block.chime", 1.2),
        # the leader waits for a game already: come along
        f"scoreboard players set @a[tag=mj_gr_moi,tag=mj_gr_chef,scores={{mj_lieu={numeros.PLAYING}}}] mj_gr_suit 10",
    )
    F(
        "refuse",
        refused("unless score @s mj_gr_inv_t matches 1..", grey("Aucune invitation ne t'attend.")),
        "scoreboard players set @s mj_gr_inv_t 0",
        "scoreboard players operation #g mj_n = @s mj_gr_inv",
        call("miens"),
        tell(BOSS, me, grey(" ne vient pas cette fois.")),
        tell("@s", grey("Invitation refusée.")),
    )
    F(
        "attente",  # once a second, as who was invited
        "scoreboard players remove @s mj_gr_inv_t 1",
        "execute if score @s mj_gr_inv_t matches 1.. run return 0",
        "scoreboard players operation #g mj_n = @s mj_gr_inv",
        call("miens"),
        tell(BOSS, me, grey(" n'a pas répondu à ton invitation.")),
        tell("@s", grey("L'invitation n'est plus valable.")),
    )
    F(
        "quitte",
        refused("unless score @s mj_gr matches 1..", grey("Tu n'es pas dans un groupe.")),
        *mine,
        tell(US, me, grey(" quitte le groupe.")),
        "scoreboard players set @s mj_gr 0",
        f"execute if entity @s[tag=mj_gr_chef] run {call('succede')}",
    )
    F(
        "succede",  # the leader left #g: somebody else, if anybody is left
        "tag @s remove mj_gr_chef",
        call("miens"),
        f"execute as @a[tag=mj_gr_moi,sort=random,limit=1] run {call('devient_chef')}",
    )
    target = [
        f"execute unless entity {SEEN} run return run {call('inconnu')}",
        *mine,
        refused(f"unless entity {SEEN[:-1]},tag=mj_gr_moi]", them, grey(" n'est pas dans ton groupe.")),
        refused("if entity @s[tag=mj_gr_vise]", grey("C'est toi, le chef du groupe.")),
    ]
    F(
        "exclut",
        *leads,
        *target,
        tell(US, them, grey(" ne fait plus partie du groupe.")),
        "scoreboard players set @a[tag=mj_gr_vise] mj_gr 0",
    )
    F(
        "nomme",
        *leads,
        *target,
        f"execute as @a[tag=mj_gr_vise] run {call('devient_chef')}",
    )
    F("dissout", *leads, *mine, call("fini"))
    F(
        "fini",
        tell(US, grey("Le groupe est dissous.")),
        f"scoreboard players set {US} mj_gr 0",
        f"tag {US} remove mj_gr_chef",
    )

    # ------------------------------------------------------------------ the panel, in the chat
    F(
        "panneau",
        "tag @a remove mj_gr_lit",
        "tag @s add mj_gr_lit",
        *mine,
        line("@s", {"text": "✿ Ton groupe", "color": ROSE, "bold": True}),
        "execute if score @s mj_gr_inv_t matches 1.. run "
        + line(
            "@s",
            grey("  Une invitation t'attend : "),
            link("Accepter", ACCEPT, "Vous irez dans les jeux ensemble", "#8fe08f"),
            {"text": " "},
            link("Refuser", REFUSE, "Rester de ton côté", "#ff7a7a"),
        ),
        "execute unless score #g mj_n matches 1.. run "
        + line("@s", grey("  Personne pour l'instant. Invite quelqu'un : il te suivra dans tous les jeux.")),
        f"execute as @a[tag=mj_gr_moi,tag=mj_gr_chef] run {call('ligne')}",
        f"execute as @a[tag=mj_gr_moi,tag=!mj_gr_chef] run {call('ligne')}",
        f"execute unless entity @s[tag=!mj_gr_chef,scores={{mj_gr=1..}}] run {call('a_inviter')}",
        "execute if entity @s[tag=mj_gr_chef] run "
        + line(
            "@s",
            {"text": "  "},
            link("Dissoudre le groupe", DISBAND, "Chacun repart de son côté", "#ff7a7a"),
        ),
        "execute if entity @s[tag=!mj_gr_chef,scores={mj_gr=1..}] run "
        + line(
            "@s",
            {"text": "  "},
            link("Rejoindre le chef", REJOIN, "Aller dans la partie du chef"),
            {"text": " "},
            link("Quitter le groupe", LEAVE, "Rester de ton côté", "#ff7a7a"),
        ),
    )
    F(
        "rang",  # what the links about this player send
        f"execute store result storage {ST} a.id int 1 run scoreboard players get @s mj_num",
        "scoreboard players operation #i mj_n = @s mj_num",
        *[
            line
            for name in ("inviter", "exclure", "nommer")  # INVITE, KICK, LEAD
            for line in (
                f"scoreboard players add #i mj_n {STEP}",
                f"execute store result storage {ST} a.{name} int 1 run scoreboard players get #i mj_n",
            )
        ],
    )
    F(
        "ligne",  # as each member, for who reads
        call("rang"),
        "execute if entity @s[tag=mj_gr_chef] run return run "
        + line("@a[tag=mj_gr_lit]", {"text": "  ♛ ", "color": "#ffd65c"}, me, grey("  chef")),
        "execute if entity @a[tag=mj_gr_lit,tag=mj_gr_chef] run return run "
        + f"{call('ligne_chef')} with storage {ST} a",
        line("@a[tag=mj_gr_lit]", {"text": "  ✿ ", "color": ROSE}, me),
    )
    F(
        "ligne_chef",
        "$"
        + line(
            "@a[tag=mj_gr_lit]",
            {"text": "  ✿ ", "color": ROSE},
            me,
            {"text": "  "},
            link("Nommer chef", "$(nommer)", "Lui donner ta place"),
            {"text": " "},
            link("Exclure", "$(exclure)", "Le sortir du groupe", "#ff7a7a"),
        ),
    )
    F(
        "a_inviter",
        f"data modify storage {ST} a.l set value []",
        f"execute as @a[tag=!mj_gr_lit,tag=!mj_gr_moi] run {call('propose')}",
        f"execute unless data storage {ST} a.l[0] run return run "
        + line("@s", grey("  Personne d'autre à inviter pour l'instant.")),
        f"{call('propose_tous')} with storage {ST} a",
    )
    F(
        "propose",
        call("rang"),
        f"{call('propose_un')} with storage {ST} a",
    )
    F(
        "propose_un",
        f"$data modify storage {ST} a.l append value "
        + SNBT(
            {
                "text": "",
                "extra": [
                    {
                        **link("+ ", "$(inviter)", "Clique pour inviter", "#8fe08f"),
                        "text": "[+ ",
                        "extra": [{"selector": "@a[scores={mj_num=$(id)}]", "color": "white"}, {"text": "]"}],
                    },
                    {"text": " "},
                ],
            }
        ),
    )
    F(
        "propose_tous",
        "$" + line("@s", grey("  Inviter : "), {"text": "", "extra": "$(l)"}).replace('"$(l)"', "$(l)"),
    )

    # ------------------------------------------------------------------ the group follows its leader
    F(
        "bouge",  # as a leader who is somewhere else than before
        "scoreboard players operation @s mj_gr_l = @s mj_lieu",
        f"execute if score @s mj_lieu matches {numeros.PLAYING} run scoreboard players set @s mj_gr_suit 10",
    )
    F(
        "attend",  # the time for an evening to send everybody by itself
        "scoreboard players remove @s mj_gr_suit 1",
        f"execute if score @s mj_gr_suit matches 0 run {call('emmene')}",
    )
    F(
        "emmene",
        f"execute unless score @s mj_lieu matches {numeros.PLAYING} run return 0",
        "execute if entity @s[gamemode=spectator] run return 0",  # who watches takes nobody along
        "execute if entity @s[tag=mj_pv_regarde] run return 0",
        *mine,
        "scoreboard players operation #lieu mj_n = @s mj_lieu",
        "execute as @a[tag=mj_gr_moi,tag=!mj_gr_chef,scores={mj_lieu=1..}] unless score @s mj_lieu = #lieu mj_n run "
        + tell(
            "@s",
            grey("Ton groupe est parti jouer.  "),
            link("Quitter et rejoindre", REJOIN, "Sortir de cette partie pour retrouver ton groupe"),
        ),
        f"execute as @a[tag=mj_gr_moi,tag=!mj_gr_chef,{free}] unless score @s mj_va matches 1.. at @s run "
        + call("entre"),
        "scoreboard players set @s mj_gr_eq 40",
    )
    F(
        "avec",  # as a leader who just took a place in #lieu: theirs are taken at the same tick, nobody comes between
        *mine,
        f"execute as @a[tag=mj_gr_moi,tag=!mj_gr_chef,{free}] unless score @s mj_va matches 1.. at @s run "
        + call("entre"),
    )
    F(
        "entre",  # as a member in the lobby, to the arena #lieu
        tell("@s", {"selector": BOSS}, grey(" t'emmène dans sa partie.")),
        *[
            f"execute if score #lieu mj_n matches {number} run return run {order}"
            for number, _, order, _ in arenas
        ],
    )
    F(
        "ensemble",  # once the group has arrived: the same team, in a duel
        "scoreboard players remove @s mj_gr_eq 1",
        "execute if score @s mj_gr_eq matches 1.. run return 0",
        *mine,
        *[
            f"execute if score @s mj_lieu matches {number} run return run {order}"
            for number, _, _, order in arenas
            if order
        ],
    )
    F(
        "combien",  # places the leader needs: theirs, and one for each member in the lobby
        *mine,
        f"execute store result score #besoin mj_n if entity @a[tag=mj_gr_moi,{free}]",
    )
    F(
        "rejoint",
        refused("unless score @s mj_gr matches 1..", grey("Tu n'es pas dans un groupe.")),
        refused(
            "if entity @s[tag=mj_gr_chef]", grey("C'est toi le chef : choisis un jeu, le groupe te suit.")
        ),
        *mine,
        refused(f"unless entity {BOSS}", grey("Le chef du groupe n'est pas en ligne.")),
        f"scoreboard players operation #lieu mj_n = {BOSS} mj_lieu",
        refused(
            f"unless score #lieu mj_n matches {numeros.PLAYING}",
            grey("Le chef du groupe n'est dans aucun jeu."),
        ),
        "execute if score @s mj_lieu = #lieu mj_n run return 0",
        f"execute if entity @s[{free}] run return run {call('entre')}",
        "scoreboard players set @s mj_gr_rej 40",
        kit.leave,
    )
    F(
        "revient",  # out of an arena, on the way to the leader's
        "scoreboard players remove @s mj_gr_rej 1",
        "execute if score @s mj_gr_rej matches 21.. run return 0",
        f"execute unless entity @s[{free}] run return 0",
        "scoreboard players set @s mj_gr_rej 0",
        call("rejoint"),
    )

    # ------------------------------------------------------------------ once a second
    F(
        "seconde",
        "execute store result score #temps mj_n run time query gametime",
        f"execute as @a unless score @s mj_num matches 1.. run {call('numero')}",
        "execute as @a[tag=mj_gr_chef] unless score @s mj_gr matches 1.. run tag @s remove mj_gr_chef",
        f"execute as @a[scores={{mj_gr=1..}}] run {call('veille')}",
        f"execute as @a[scores={{mj_gr_inv_t=1..}}] run {call('attente')}",
    )
    F(
        "numero",
        # an objective of its own: Hide and Seek writes « mj_id » again at each game, Hanako the score « #id »
        "scoreboard players add #dernier mj_num 1",
        "scoreboard players operation @s mj_num = #dernier mj_num",
        f"execute store result storage {ST} a.neuf int 1 run scoreboard players get @s mj_num",
        f"function {NS}:menu/neuf with storage {ST} a",
    )
    F(
        "veille",  # as each member
        "scoreboard players operation #a mj_n = #temps mj_n",
        "scoreboard players operation #a mj_n -= @s mj_gr_vu",
        "scoreboard players operation @s mj_gr_vu = #temps mj_n",
        f"execute if score #a mj_n matches {AWAY}.. run return run {call('perdu')}",
        *mine,
        f"execute store result score #n mj_n if entity {US}",
        f"execute if entity @s[tag=mj_gr_chef] run return run {call('veille_chef')}",
        "scoreboard players add @s mj_gr_off 1",
        f"execute if entity {BOSS} run return run scoreboard players set @s mj_gr_off 0",
        f"execute if score @s mj_gr_off matches ..{ORPHAN - 1} run return 0",
        f"execute if score #n mj_n matches 1 run return run {call('fini')}",
        call("devient_chef"),
    )
    F(
        "veille_chef",
        # back after another one took the place: the last named leads
        "scoreboard players operation #r mj_n = @s mj_gr_rang",
        "execute as @a[tag=mj_gr_moi,tag=mj_gr_chef] if score @s mj_gr_rang > #r mj_n"
        " run scoreboard players set #r mj_n -1",
        "execute if score #r mj_n matches -1 run return run tag @s remove mj_gr_chef",
        # alone, and nobody still has to answer
        "execute if score #n mj_n matches 2.. run return run scoreboard players set @s mj_gr_seul 0",
        "execute as @a[scores={mj_gr_inv_t=1..}] if score @s mj_gr_inv = #g mj_n run return 0",
        "scoreboard players add @s mj_gr_seul 1",
        f"execute if score @s mj_gr_seul matches {ALONE}.. run {call('fini')}",
    )
    F(
        "perdu",
        "scoreboard players set @s mj_gr 0",
        "tag @s remove mj_gr_chef",
        tell("@s", grey("Ton groupe a continué sans toi.")),
    )
    scores = "vu rang l seul off suit eq rej inv inv_t".split()
    return dict(
        tick=[
            f"execute as @a[scores={{mj_groupe=1..}}] at @s run {call('demande')}",
            f"execute as @a[tag=mj_gr_chef] unless score @s mj_gr_l = @s mj_lieu run {call('bouge')}",
            f"execute as @a[scores={{mj_gr_suit=1..}}] at @s run {call('attend')}",
            f"execute as @a[scores={{mj_gr_eq=1..}}] at @s run {call('ensemble')}",
            f"execute as @a[scores={{mj_gr_rej=1..}}] at @s run {call('revient')}",
        ],
        second=["scoreboard players enable @a mj_groupe", call("seconde")],
        load=[
            "scoreboard objectives add mj_groupe trigger",
            "scoreboard objectives add mj_gr dummy",
            "scoreboard objectives add mj_id dummy",  # of Hide and Seek
            "scoreboard objectives add mj_num dummy",
            *(f"scoreboard objectives add mj_gr_{k} dummy" for k in scores),
            f"scoreboard players set #{STEP} mj_n {STEP}",
        ],
    )
