"""The founder's menu: lead an evening from inside the game (ADR 0073).

The player whose title is « FONDATEUR » (titres.py) gets an item in the lobby and in the waiting rooms, and two
commands, /fondateur and /annonce. Everything goes through one trigger, ``mj_fond``, that only they can use; the
functions check the title again. Its value: one of the orders below, or a range as wide as the numbers of the arenas
(numeros.py): the number of a game to send everybody to, the place of a game in the list to stop it, the place of a
player in the list to choose what to do with them, a page of the list of the games.

Two orders belong to plugins or to the console: starting a game early is a command of the arenas, which asks for
an operator, and throwing a player out is one of the console, behind a second window.

Scores: ``mj_fd_no`` the place of a player in the list; ``mj_fd_t`` ticks before the next step of a journey,
``mj_fd_pas`` which journey it is, ``mj_fd_but`` the ``mj_num`` of who it leads to, ``mj_fd_essai`` its tries.
There is one founder: names that start with #fd are only used for them.
"""

from lobby import couronne
from lobby import pages as compass
from moteur import numeros
from outils.regles.duels import GREY, PINK_LINK, ROSE
from rendu.cadre import SOUND, Window, banner_of, says
from rendu.fenetres import soft

SEND, RECALL, LAUNCH, STOP, SPEAK, PLAYERS, MENU, RECALL_SURE, STOP_SURE, GO_TO, KICK = range(1, 12)
SEND_TO, STOP_AT, SHOW_AT, PAGE = (k * numeros.BALCONY for k in range(1, 5))
PLACES = [9 * r + c for r in (1, 2, 3) for c in range(9)]  # of a list, in its window
SEATS = 20  # players the server takes
assert SEATS <= len(PLACES)  # so as many games at once as the list can show
pages = lambda games: [games[k : k + len(PLACES)] for k in range(0, max(1, len(games)), len(PLACES))]
GOLD = "#ffd166"
HELD = 'custom_data~{mj:"fondateur"}'
ITEM = (
    'nether_star[custom_name={text:"Menu du fondateur",color:"#ffd166",bold:true,italic:false},'
    'lore=[{text:"Clic droit : envoyer, rappeler, annoncer...",color:"gray",italic:false}],'
    'custom_data={mj:"fondateur"},max_stack_size=1,'
    'consumable={consume_seconds:100000f,animation:"none",has_consume_particles:false}]'
)
TO_PLAYER, TO_LAUNCH = 1, 2  # the journeys
SHORT, LONG = 16, 40  # letters of an announcement that fit in a title, then under it
RIGHT = "battlearena.command.spleef.advance"  # an operator has it for every arena


def write(kit, arenas):
    """arenas: number, id, base (of a game itself), name, place, icon, enter (the order that lets a player in),
    timed (a game that sends its players back by itself, a little later)."""
    NS, SNBT = kit.NS, kit.SNBT
    ST = f"{NS}:fondateur"
    F = lambda name, *lines: kit.W(kit.fn / f"fondateur/{name}.mcfunction", "\n".join(lines) + "\n")
    call = lambda name: f"function {NS}:fondateur/{name}"
    menu = lambda name: f'function {NS}:menu {{menu:"mj_{name}"}}'
    grey = lambda text: {"text": text, "color": GREY}
    say = lambda *parts: "tellraw @s " + SNBT(["", couronne.PART, {"text": " "}, *parts])
    white = lambda text: {"text": text, "color": "white"}
    target = "@a[tag=mj_fd_vise,limit=1]"
    them = {"selector": target}
    only = f"execute unless score @s mj_titre matches 1 run return run {call('refus')}"
    games = [a for a in arenas if a.id == a.base]
    # place of a player, whether they play or watch: 0 in the lobby
    place = lambda score, who: [
        f"scoreboard players set {score} mj_n 0",
        f"execute if score {who} mj_lieu matches 1.. run scoreboard players operation {score} mj_n = {who} mj_lieu",
        numeros.arena(f"{score} mj_n"),
    ]

    F("refus", say(grey("Ce menu est réservé au fondateur du serveur.")))
    F(
        "ouvre",  # the command, and the item
        only,
        "execute if entity @s[gamemode=spectator] run return run "
        + say(grey("On ne clique pas en volant : "), white("/hub"), grey(" d'abord, puis rouvre le menu.")),
        menu("fondateur"),
    )
    F(
        "clic",  # fires on every tick while the button is held
        f"advancement revoke @s only {NS}:fondateur",
        "execute store result score #fd_now mj_n run time query gametime",
        "scoreboard players operation #fd_ecart mj_n = #fd_now mj_n",
        "scoreboard players operation #fd_ecart mj_n -= @s mj_fd_clic",
        "scoreboard players operation @s mj_fd_clic = #fd_now mj_n",
        f"execute unless score #fd_ecart mj_n matches 0..5 run {call('ouvre')}",
    )
    seats = range(1, SEATS + 1)
    F(
        "demande",
        only,
        "scoreboard players operation #q mj_n = @s mj_fond",
        "scoreboard players set @s mj_fond 0",
        "scoreboard players enable @s mj_fond",
        *[
            f"execute if score #q mj_n matches {order} run return run {run}"
            for order, run in (
                (SEND, menu("fondateur_envoi")),
                (RECALL, call("rappelle")),
                (LAUNCH, call("lance")),
                (STOP, call("arenes")),
                (SPEAK, call("annonce")),
                (PLAYERS, call("joueurs")),
                (MENU, call("ouvre")),
                (RECALL_SURE, f"function {NS}:soiree/rappel"),
                (STOP_SURE, call("arrete")),
                *((PAGE + k, menu(f"fondateur_envoi_{k}")) for k in range(2, len(pages(games)) + 1)),
                *((SEND_TO + a.number, call(f"envoie_{a.id}")) for a in games),
                *((STOP_AT + k, call("choisit") + f" {{k:{k}}}") for k in range(1, len(PLACES) + 1)),
                *((SHOW_AT + k, call("vise") + f' {{k:{k},fait:"montre"}}') for k in seats),
                *((order, call("vise_lui") + f' {{fait:"{what}"}}') for order, what in ((GO_TO, "va"), (KICK, "expulse"))),
            )
        ],
    )

    # ------------------------------------------------------------------ everybody to a game, or back
    F(
        "occupe",
        *[
            f"execute if score #{a.id} mj_n matches 1.. if score #{a.id}_p mj_n matches 2..3 run return 1"
            for a in arenas
        ],
        "return 0",
    )
    for a in games:
        F(
            f"envoie_{a.id}",
            f"execute if function {NS}:fondateur/occupe run return run "
            + say(grey("Une partie est en cours. Attends la fin, arrête-la, ou rappelle tout le monde.")),
            f"function {NS}:soiree/aller_{a.id}",
        )
    F(
        "rappelle",
        f"execute if function {NS}:fondateur/occupe run return run {menu('fondateur_rappel')}",
        f"function {NS}:soiree/rappel",
    )

    # ------------------------------------------------------------------ start without waiting
    F(
        "lance",
        *place("#a", "@s"),
        f"execute if score #a mj_n matches 1.. run return run {call('part')}",
        # from the lobby: the countdown with the most players, seen from its balcony
        "scoreboard players set #m mj_n 0",
        *[
            f"execute if score #{a.id}_p mj_n matches 1 run scoreboard players operation #m mj_n > #{a.id} mj_n"
            for a in arenas
        ],
        "execute if score #m mj_n matches 0 run return run "
        + say(
            grey("Aucun compte à rebours en ce moment : il faut assez de joueurs dans une salle d'attente.")
        ),
        f"scoreboard players set @s mj_fd_pas {TO_LAUNCH}",
        "scoreboard players set @s mj_fd_t 15",
        *[
            f"execute if score #{a.id}_p mj_n matches 1 if score #{a.id} mj_n = #m mj_n run return run"
            f" {menu(f'voir_{a.id}')}"
            for a in arenas
        ],
    )
    F(
        "part",  # the arena #a, where the founder is
        *[
            f"execute if score #a mj_n matches {a.number} if score #{a.id}_p mj_n matches 1 run return run"
            f" {menu(f'lancer_{a.id}')}"
            for a in arenas
        ],
        *[
            f"execute if score #a mj_n matches {a.number} if score #{a.id}_p mj_n matches 2.. run return run "
            + say(grey("La partie a déjà commencé."))
            for a in arenas
        ],
        say(grey("Il manque des joueurs : le compte à rebours n'a pas commencé.")),
    )

    # ------------------------------------------------------------------ stop one game
    many = range(1, len(PLACES) + 1)
    F(
        "arenes",
        f"data modify storage {ST} a set value {{"
        + ",".join(f'm{k}:"-",t{k}:"-",d{k}:"-",j{k}:1' for k in many)
        + "}",
        "scoreboard players set #fd_k mj_n 0",
        *[
            f"execute if score #{a.id} mj_n matches 1.. run {call('arene')}"
            f' {{n:{a.number},i:"{a.id}",m:"{a.icon.upper()}",t:"{soft(a.name)}",d:"{soft(a.place)}"}}'
            for a in arenas
        ],
        "execute if score #fd_k mj_n matches 0 run return run "
        + say(grey("Personne n'est dans un jeu en ce moment.")),
        f"{call('arenes_ouvre')} with storage {ST} a",
    )
    F(
        "arene",
        "scoreboard players add #fd_k mj_n 1",
        f"execute if score #fd_k mj_n matches {len(PLACES) + 1}.. run return 0",
        f'$data modify storage {ST} b set value {{m:"$(m)",t:"$(t)",d:"$(d)",e:"{soft("en attente")}"}}',
        *[
            f"$execute if score #$(i)_p mj_n matches {k} run data modify storage {ST} b.e set value"
            f' "{soft(text)}"'
            for k, text in ((1, "départ imminent"), (2, "en jeu"), (3, "partie finie"))
        ],
        f"execute store result storage {ST} b.k int 1 run scoreboard players get #fd_k mj_n",
        f"$execute store result storage {ST} b.j int 1 run scoreboard players get #$(i) mj_n",
        "$scoreboard players set #fd_vise mj_n $(n)",
        f"{call('arene_ecrit')} with storage {ST} b",
    )
    F(
        "arene_ecrit",
        f"$data modify storage {ST} a merge value"
        f' {{m$(k):"$(m)",t$(k):"$(t)",d$(k):"$(d),{soft(" ")}$(e)",j$(k):$(j)}}',
        "$scoreboard players operation #fd_$(k) mj_n = #fd_vise mj_n",
    )
    F(
        "arenes_ouvre",
        "$zmenu open mj_fondateur_arenes @s false "
        + " ".join(f"{c}{k}:$({c}{k})" for k in many for c in "mtdj"),
    )
    F(
        "choisit",
        "$scoreboard players operation #fd_vise mj_n = #fd_$(k) mj_n",
        *[f"$data modify storage {ST} c.{c} set from storage {ST} a.{c}$(k)" for c in "mtd"],
        f"{call('arret_ouvre')} with storage {ST} c",
    )
    F("arret_ouvre", "$zmenu open mj_fondateur_arret @s false m:$(m) t:$(t) d:$(d)")
    F(
        "arrete",
        "execute as @a if score @s mj_encore = #fd_vise mj_n run function " + f"{NS}:rejouer/oublie",
        *[
            f"execute if score #fd_vise mj_n matches {a.number} run return run {call(f'arrete_{a.id}')}"
            for a in arenas
        ],
    )
    for a in arenas:
        who = f"@a[tag=mj_{a.id}]"
        F(
            f"arrete_{a.id}",
            f"scoreboard players set #{a.id}_x mj_n 1",
            *([f"schedule clear {NS}:{a.id}/sortie"] if a.timed else []),
            f"title {who} times 5 45 10",
            f"title {who} subtitle " + SNBT({"text": "retour au hub", "color": "white"}),
            f"title {who} title " + SNBT({"text": kit.small("partie arrêtée"), "color": ROSE, "bold": True}),
            f"execute as {who} at @s run playsound block.note_block.chime master @s ~ ~ ~ 1 0.8",
            say(white(a.name), grey(" : la partie est arrêtée, personne ne marque de point.")),
            f"execute as {who} at @s run {kit.leave}",
        )

    # ------------------------------------------------------------------ a word to everybody
    F(
        "annonce",
        say(
            {
                "text": "[Écrire une annonce]",
                "color": PINK_LINK,
                "bold": True,
                "click_event": {"action": "suggest_command", "command": "/annonce "},
                "hover_event": {
                    "action": "show_text",
                    "value": "Prépare la commande : il reste à écrire le texte",
                },
            },
            grey("  ou tape "),
            white("/annonce ton texte"),
        ),
    )
    typed = {"nbt": "dit", "storage": ST, "interpret": True}  # without it, the game shows the quotes too
    text = lambda **look: SNBT({**typed, **look})
    F(
        "dit",  # the text typed is in the storage, and never leaves it
        only,
        f"execute unless data storage {ST} dit run return run "
        + say(grey('Écris ton texte après la commande, sans guillemet " ni barre \\.')),
        f"execute store result score #fd_l mj_n run data get storage {ST} dit",
        "title @a times 10 100 20",
        f"execute if score #fd_l mj_n matches ..{SHORT} run title @a subtitle "
        + SNBT({"text": "annonce du fondateur", "color": GREY}),
        f"execute if score #fd_l mj_n matches {SHORT + 1}..{LONG} run title @a subtitle "
        + text(color="white"),
        f"execute if score #fd_l mj_n matches {LONG + 1}.. run title @a subtitle "
        + SNBT({"text": "à lire dans le chat", "color": "white"}),
        f"execute if score #fd_l mj_n matches ..{SHORT} run title @a title " + text(color=GOLD, bold=True),
        f"execute if score #fd_l mj_n matches {SHORT + 1}.. run title @a title "
        + SNBT({"text": kit.small("annonce"), "color": GOLD, "bold": True}),
        "tellraw @a "
        + SNBT(
            [
                "\n",
                couronne.PART,
                {"text": " " + kit.small("annonce du fondateur"), "color": GOLD, "bold": True},
                "\n  ",
                {**typed, "color": "white"},
                "\n",
            ]
        ),
        "execute as @a at @s run playsound block.bell.use master @s ~ ~ ~ 1 1",
        f"data remove storage {ST} dit",
    )

    # ------------------------------------------------------------------ the players
    HEAD = "@e[type=item_display,tag=mj_fd_tete,limit=1]"
    F(
        "joueurs",
        f"data modify storage {ST} a set value {{" + ",".join(f'j{k}:"-",o{k}:"-"' for k in seats) + "}",
        "scoreboard players reset * mj_fd_no",
        "scoreboard players set #fd_k mj_n 0",
        "tag @a remove mj_fd_moi",
        "tag @s add mj_fd_moi",
        "execute unless entity @a[tag=!mj_fd_moi] run return run "
        + say(grey("Tu es seul sur le serveur pour l'instant.")),
        'summon item_display ~ ~ ~ {Tags:["mj_fd_tete"]}',
        f"execute as @a[tag=!mj_fd_moi] run {call('joueur')}",
        "kill @e[type=item_display,tag=mj_fd_tete]",
        f"{call('joueurs_ouvre')} with storage {ST} a",
    )
    F(
        "joueur",
        "scoreboard players add #fd_k mj_n 1",
        f"execute if score #fd_k mj_n matches {SEATS + 1}.. run return 0",
        "scoreboard players operation @s mj_fd_no = #fd_k mj_n",
        # a player's head is where the game writes a name we can read
        f"loot replace entity {HEAD} contents loot {NS}:tete",
        f'data modify storage {ST} b set value {{o:"{soft("au hub")}"}}',
        f'data modify storage {ST} b.j set from entity {HEAD} item.components."minecraft:profile".name',
        *place("#a", "@s"),
        *[
            f"execute if score #a mj_n matches {a.number} run data modify storage {ST} b.o set value"
            f' "{soft(a.name)}"'
            for a in arenas
        ],
        f"execute store result storage {ST} b.k int 1 run scoreboard players get #fd_k mj_n",
        f"{call('joueur_ecrit')} with storage {ST} b",
    )
    F("joueur_ecrit", f'$data modify storage {ST} a merge value {{j$(k):"$(j)",o$(k):"$(o)"}}')
    F(
        "joueurs_ouvre",
        "$zmenu open mj_fondateur_joueurs @s false "
        + " ".join(f"{c}{k}:$({c}{k})" for k in seats for c in "jo"),
    )
    F(
        "vise",
        "tag @a remove mj_fd_vise",
        "$tag @a[scores={mj_fd_no=$(k)}] add mj_fd_vise",
        f"execute unless entity {target} run return run " + say(grey("Ce joueur n'est plus en ligne.")),
        *[f"$data modify storage {ST} c.{c} set from storage {ST} a.{c}$(k)" for c in "jo"],
        f"$data modify storage {ST} c.k set value $(k)",
        f"$function {NS}:fondateur/$(fait)",
    )
    F(
        "vise_lui",  # who the window shows
        f'$data modify storage {ST} c.fait set value "$(fait)"',
        f"{call('vise')} with storage {ST} c",
    )
    F("montre", f"{call('montre_ouvre')} with storage {ST} c")
    F("montre_ouvre", "$zmenu open mj_fondateur_joueur @s false j:$(j) o:$(o)")
    F("expulse", f"{call('expulse_ouvre')} with storage {ST} c")
    F("expulse_ouvre", "$zmenu open mj_fondateur_expulse @s false j:$(j)")
    F(
        "expulse_dit",  # before the console does it
        only,
        "$execute unless entity @a[name=$(nom)] run return run "
        + say(grey("Ce joueur n'est plus en ligne.")),
        "$"
        + say(
            white("$(nom)"),
            grey(" : expulsion faite. Pour empêcher un retour : la liste blanche, dans MineControl."),
        ),
    )
    F(
        "joue",
        *[f"execute if entity @s[tag=mj_vivant_{a.id},tag=!mj_pv_fini] run return 1" for a in arenas],
        "return 0",
    )
    F(
        "va",  # to the player tagged mj_fd_vise
        f"execute if function {NS}:fondateur/joue run return run "
        + say(grey("Tu es en pleine partie : "), white("/hub"), grey(" pour la quitter d'abord.")),
        f"scoreboard players operation @s mj_fd_but = {target} mj_num",
        f"scoreboard players set @s mj_fd_pas {TO_PLAYER}",
        "scoreboard players set @s mj_fd_essai 0",
        "scoreboard players set @s mj_fd_t 1",
        *place("#a", target),
        *place("#b", "@s"),
        "execute if score #a mj_n = #b mj_n run return 0",
        "execute if score #b mj_n matches 0 run return 0",
        "scoreboard players set @s mj_fd_t 45",
        kit.leave,
    )
    F(
        "suite",  # each tick of a journey
        "scoreboard players remove @s mj_fd_t 1",
        "execute if score @s mj_fd_t matches 1.. run return 0",
        f"execute if score @s mj_fd_pas matches {TO_PLAYER} run return run {call('arrive')}",
        *place("#a", "@s"),
        f"execute if score #a mj_n matches 1.. run return run {call('part')}",
        say(grey("Impossible d'entrer dans cette salle pour le moment.")),
    )
    F(
        "arrive",
        "tag @a remove mj_fd_vise",
        "scoreboard players operation #d mj_n = @s mj_fd_but",
        "execute as @a if score @s mj_num = #d mj_n run tag @s add mj_fd_vise",
        f"execute unless entity {target} run return run " + say(grey("Ce joueur n'est plus en ligne.")),
        *place("#a", target),
        *place("#b", "@s"),
        "execute if score #a mj_n matches 1.. if score #a mj_n = #b mj_n run return run " + call("rejoint"),
        "scoreboard players add @s mj_fd_essai 1",
        "execute if score @s mj_fd_essai matches 2.. run return run "
        + say(them, grey(" est ailleurs maintenant, ou sa partie est fermée. Réessaie.")),
        "execute if score #b mj_n matches 1.. run return run "
        + say(grey("Impossible de quitter cette salle pour le moment.")),
        f"execute if score #a mj_n matches 0 run tp @s {target}",
        "execute if score #a mj_n matches 0 run return run playsound entity.enderman.teleport master @s ~ ~ ~ 0.5 1.2",
        *[
            f"execute if score #a mj_n matches {a.number} run return run {call(f'entre_{a.id}')}"
            for a in arenas
        ],
    )
    for a in arenas:
        F(
            f"entre_{a.id}",
            f"execute if score #{a.id}_p mj_n matches 3 run return run "
            + say(grey("La partie se termine : "), them, grey(" revient au hub dans quelques secondes.")),
            f"execute if score #{a.id}_p mj_n matches 1..2 run scoreboard players set @s mj_fd_t 20",
            f"execute if score #{a.id}_p mj_n matches 1..2 run return run {menu(f'voir_{a.id}')}",
            a.enter,
        )
    F(
        "rejoint",  # in the same arena
        f"execute if entity @s[gamemode=spectator] run tp @s {target}",
        "execute if entity @s[gamemode=spectator] run return run "
        + say(grey("Te voilà auprès de "), them, grey(".")),
        say(them, grey(" est dans la même salle que toi.")),
    )

    # ------------------------------------------------------------------ the item
    F(
        "seconde",
        f"execute as @a[scores={{mj_titre=1}}] unless score @s mj_num matches 1.. run function {NS}:groupe/numero",
        "scoreboard players enable @a[scores={mj_titre=1}] mj_fond",
        f"execute as @a unless score @s mj_titre matches 1 if items entity @s container.* *[{HELD}] run clear @s *[{HELD}]",
        f"execute as @a[scores={{mj_titre=1}},gamemode=adventure,{kit.nowhere}] unless items entity @s hotbar.6"
        f" *[{HELD}] run item replace entity @s hotbar.6 with {ITEM}",
        f"execute as @a[scores={{mj_titre=1,mj_lieu={numeros.PLAYING}}},gamemode=adventure] run {call('salle')}",
    )
    F(
        "salle",  # in a waiting room, if its place is free
        "execute if items entity @s container.* *[" + HELD + "] run return 0",
        "execute if items entity @s hotbar.7 * run return 0",
        *[
            f"execute if score @s mj_lieu matches {a.number} if score #{a.id}_p mj_n matches 0..1 run return run"
            f" item replace entity @s hotbar.7 with {ITEM}"
            for a in arenas
        ],
    )
    return dict(
        tick=[
            f"execute as @a[scores={{mj_fond=1..}}] at @s run {call('demande')}",
            f"execute as @a[scores={{mj_fd_t=1..}}] at @s run {call('suite')}",
        ],
        second=[call("seconde")],
        load=[
            "scoreboard objectives add mj_fond trigger",
            *(
                f"scoreboard objectives add mj_fd_{k} dummy"
                for k in ("no", "t", "pas", "but", "essai", "clic")
            ),
            "scoreboard players set #100 mj_n 100",
            *numeros.LOAD,
        ],
    )


def taken(arena):
    """When a game starts, its players only hold what the game gives."""
    return f"clear @a[tag=mj_{arena}] *[{HELD}]\n"


def commands(NS):
    """/fondateur and /annonce, for the menu plugin."""
    store = f"{NS}:fondateur"
    as_player = lambda name: f"execute as %player% at @s run function {NS}:fondateur/{name}"
    return {
        "fondateur": {
            "command": "fondateur",
            "actions": [{"type": "console_command", "commands": [as_player("ouvre")]}],
        },
        "annonce": {
            "command": "annonce",
            "arguments": [{"name": "message", "type": "string"}],
            "actions": [
                {
                    "type": "console_command",
                    "commands": [
                        f"data remove storage {store} dit",
                        f'data modify storage {store} dit set value "%message%"',
                        as_player("dit"),
                    ],
                }
            ],
        },
    }


BUTTONS = (  # order, name, picture, colour, what it says
    (SEND, "envoyer", "Envoyer", "jouer", (110, 206, 122), "tout le monde dans un jeu"),
    (RECALL, "rappeler", "Rappeler", "torii", (255, 158, 207), "tout le monde au hub"),
    (LAUNCH, "lancer", "Lancer", "eclair", (255, 214, 92), "sans attendre le compte à rebours"),
    (STOP, "arreter", "Arrêter", "sablier", (255, 122, 122), "une seule partie, si elle est bloquée"),
    (SPEAK, "annonce", "Annonce", "cloche", (126, 184, 255), "en grand, sur l'écran de tous"),
    (PLAYERS, "joueurs", "Joueurs", "gens", (190, 134, 255), "en rejoindre un, ou l'expulser"),
)


def windows(NS, make, games):
    """The windows, for the menu plugin. make(name, title without the pack, rows): a new one; games: number, id, name, icon, hexa."""
    PINK = "#ffd9ea"
    order = lambda value: [
        {"type": "close"},
        {"type": "player_command", "commands": [f"trigger mj_fond set {value}"]},
    ]
    click, tip = SOUND, Window.tip
    shown = lambda key: {"requirements": [says(key, "-", "DIFFERENT_STRING")]}
    bold = lambda col, text: tip(col, text)["name"]
    hexa = lambda col: "#{:02x}{:02x}{:02x}".format(*col)
    THEIRS = banner_of("fondateur", "recompenses")
    banner = lambda w, sub: w.banner(THEIRS, "Fondateur", "titre_couronne", sub)

    # ------------------------------------------------------------------ the menu itself
    w = make("fondateur", "Fondateur", 4)
    banner(w, "Mène la soirée")
    for k, (value, key, name, art, col, what) in enumerate(BUTTONS):
        at = (2 * (k // 3), 3 * (k % 3), 3, 2)
        w.large(key, at, art, name, tip(hexa(col), name, [f"<gray>{what}"]), order(value), "danger" if value == STOP else "calme")
    # the arenas would answer in English to who has no right to it, once the window is closed
    launch = w.items["lancer"]
    launch["click-requirement"] = {
        "droit": {
            "clicks": ["LEFT", "SHIFT_LEFT", "RIGHT", "SHIFT_RIGHT"],
            "requirements": [{"type": "permission", "permission": RIGHT}],
            "success": launch.pop("actions"),
            "deny": [
                {"type": "close"},
                {
                    "type": "message",
                    "messages": [
                        f"{couronne.TEXT} <gray>Pour lancer une partie, il faut être opérateur :"
                        " l'onglet <white>Joueurs<gray> de MineControl."
                    ],
                },
            ],
        }
    }
    out = {"fondateur": w.content()}

    # ------------------------------------------------------------------ the three lists: one drawing
    def listed(name, title, told, it, turns=(), page=None):
        """turns: where its arrows lead, as (order of the page before, of the page after), or None for none."""
        w = make(f"fondateur_{name}", title, 5)
        banner(w, title)
        w.heading(0, told)
        w.cells([divmod(at, 9) for at in PLACES])
        w.adopt(it)
        arrows = tuple(value and (tip("#ffd9ea", text), order(value)) for value, text in zip(turns, ("page précédente", "page suivante")))
        w.foot(compass.back("Le menu du fondateur", order(MENU)), compass.home(), turns=arrows or None, page=page)
        out[f"fondateur_{name}"] = w.content()

    sheets = pages(games)
    for n, shown_games in enumerate(sheets, 1):
        before = (SEND if n == 2 else PAGE + n - 1) if n > 1 else None
        listed(
            "envoi" if n == 1 else f"envoi_{n}",
            "Quel jeu ?",
            "Tout le monde y va",
            {
                g.id: {
                    "slot": at,
                    "item": {
                        "material": g.icon.upper(),
                        "name": bold(g.hexa, g.name),
                        "flags": ["HIDE_ATTRIBUTES", "HIDE_ADDITIONAL_TOOLTIP"],
                        "lore": ["", "<gray>Clique pour y envoyer tout le monde"],
                    },
                    **click,
                    "actions": order(SEND_TO + g.number),
                }
                for g, at in zip(shown_games, PLACES)
            },
            (before, PAGE + n + 1 if n < len(sheets) else None) if len(sheets) > 1 else (),
            f"{n}/{len(sheets)}",
        )
    listed(
        "arenes",
        "Quelle partie ?",
        "Elle s'arrête tout de suite",
        {
            f"partie_{k}": {
                "slot": at,
                "view-requirement": shown(f"m{k}"),
                "item": {
                    "material": f"%zmenu_argument_m{k}%",
                    "amount": f"%zmenu_argument_j{k}%",
                    "name": f"<{PINK}><b>%zmenu_argument_t{k}%</b>",
                    "flags": ["HIDE_ATTRIBUTES", "HIDE_ADDITIONAL_TOOLTIP"],
                    "lore": [
                        f"<gray>%zmenu_argument_d{k}%",
                        f"<gray>Joueurs : <white>%zmenu_argument_j{k}%",
                        "",
                        "<#ff7a7a>Clique pour l'arrêter",
                    ],
                },
                **click,
                "actions": order(STOP_AT + k),
            }
            for k, at in enumerate(PLACES, 1)
        },
    )
    listed(
        "joueurs",
        "Les joueurs",
        "Clique sur l'un d'eux",
        {
            f"joueur_{k}": {
                "slot": at,
                "view-requirement": shown(f"j{k}"),
                "item": {
                    "playerHead": f"%zmenu_argument_j{k}%",
                    "name": f"<{PINK}><b>%zmenu_argument_j{k}%</b>",
                    "lore": [
                        f"<gray>%zmenu_argument_o{k}%",
                        "",
                        "<green>Clique : aller le voir, ou l'expulser",
                    ],
                },
                **click,
                "actions": order(SHOW_AT + k),
            }
            for k, at in enumerate(PLACES[:SEATS], 1)
        },
    )

    # ------------------------------------------------------------------ one player, one confirmation: one drawing
    def about(w, item, lines, sentence):
        """The first row: who or what it is about, and one sentence."""
        w.cells([(0, 0)], "porte")
        w.place("quoi", (0, 0), {**item, "lore": lines})
        x, y, wide, _ = w.rect((0, 1, 8, 1))
        w.fits(sentence, wide - 6)
        w.text(sentence, x + 4, y + 4, "#c9b0dc")

    where = "<gray>%zmenu_argument_o%"
    w = make("fondateur_joueur", "Que faire ?", 4)
    w.banner(THEIRS, "Ce joueur", "titre_tete", typed="%zmenu_argument_j%")
    about(w, {"playerHead": "%zmenu_argument_j%", "name": f"<{PINK}><b>%zmenu_argument_j%</b>"}, [where], "Que veux-tu faire ?")
    w.large("aller", (1, 0, 4, 2), "boussole", "Aller le voir", tip("#8ff0a0", "aller le voir", [where, "", "<green>Clique pour y aller"]), order(GO_TO))
    w.large("expulser", (1, 5, 4, 2), "cadenas", "Expulser", tip("#ff7a7a", "expulser", ["<gray>Une fenêtre demande confirmation"]), order(KICK), "danger")
    w.foot(compass.back("La liste des joueurs", order(PLAYERS)), compass.home())
    out["fondateur_joueur"] = w.content()

    def sure(name, title, who, item, lines, sentence, does, act, back):
        """title asks the very question, who: the player or the game it is about; back: where changing one's mind leads."""
        w = make(f"fondateur_{name}", title, 3)
        w.banner(THEIRS, title, "titre_couronne", typed=who) if who else w.banner(THEIRS, title, "titre_couronne", "Tous reviennent au hub")
        about(w, item, lines, sentence)
        w.large("oui", (1, 0, 4, 2), "coche", does, tip("#ff7a7a", does, lines), act, "danger")
        w.large("non", (1, 5, 4, 2), "retour", "Annuler", tip("#d6dbe4", "annuler", ["<gray>Rien ne change"]), order(back))
        out[f"fondateur_{name}"] = w.content()

    sure(
        "rappel",
        "Rappeler les joueurs ?",
        None,
        {"material": "ENDER_PEARL", "name": f"<{PINK}><b>Rappeler tout le monde</b>"},
        ["<gray>Une partie est en cours : elle s'arrête,", "<gray>et personne ne marque de point"],
        "Une partie est en cours !",
        "Rappeler",
        order(RECALL_SURE),
        MENU,
    )
    sure(
        "arret",
        "Arrêter cette partie ?",
        "%zmenu_argument_t%",
        {
            "material": "%zmenu_argument_m%",
            "name": f"<{PINK}><b>Arrêter %zmenu_argument_t%</b>",
            "flags": ["HIDE_ATTRIBUTES", "HIDE_ADDITIONAL_TOOLTIP"],
        },
        ["<gray>%zmenu_argument_d%", "<gray>Ses joueurs reviennent au hub,", "<gray>sans marquer de point"],
        "Ses joueurs reviennent au hub",
        "Arrêter",
        order(STOP_SURE),
        STOP,
    )
    sure(
        "expulse",
        "Expulser ce joueur ?",
        "%zmenu_argument_j%",
        {"playerHead": "%zmenu_argument_j%", "name": f"<{PINK}><b>Expulser %zmenu_argument_j%</b>"},
        ["<gray>Déconnecté tout de suite,", "<gray>mais libre de revenir"],
        "Il pourra se reconnecter",
        "Expulser",
        [
            {"type": "close"},
            {
                "type": "console_command",
                "commands": [
                    f'execute as %player% run function {NS}:fondateur/expulse_dit {{nom:"%zmenu_argument_j%"}}',
                    "kick %zmenu_argument_j% Le fondateur t'a expulsé du serveur.",
                ],
            },
        ],
        PLAYERS,
    )
    return out
