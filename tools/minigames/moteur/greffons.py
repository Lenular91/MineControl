"""The settings of the plugins: arenas, lobby, player list, menus. Only what differs from theirs is shipped."""

import zipfile

import yaml

from jeux.liste import ALL
from lobby import banniere, profil
from moteur import numeros
from moteur.arenes import (
    BUILD,
    DUELS,
    FIGHTS,
    FLYING,
    GATHER,
    GUN,
    LATE_JOIN,
    LEAST,
    LOOK_FROM,
    NUMBER,
    OWN,
    PALACE,
    RACES,
)
from moteur.commun import GRAD, KANJI, NAME, NS, SC, SLOTS, WORLD, D, W

# The lobby's double jump is a right to fly, given again on the way to an arena: only a real change of game
# mode takes it away. Those who wait or watch lose it within a second (« sol »).
GROUNDED = ["change-gamemode{gamemode=survival}", "change-gamemode{gamemode=adventure}"]


def arena(g):
    decay, own = g["game"] == "decay", g in OWN
    phase = lambda k: (
        "run-command{command=function %s:phase/%s_%d;source=console}" % (NS, g["id"], k)
    )  # tells the data pack
    # « Bob has 2 [mj_rang] » in the console: MineControl keeps the scores of the evening
    console = lambda c: "run-command{command=%s;source=console}" % c
    rank = lambda how: [
        console('function %s:soiree/%s_%s {nom:"%%player%%"}' % (NS, how, g["id"])),
        console("scoreboard players get %player% mj_rang"),
    ]
    place = lambda n: [
        console(f"scoreboard players set %player% mj_lieu {n}"),
        console("scoreboard players get %player% mj_lieu"),
    ]
    number = NUMBER[g["id"]]  # where a player is (numeros.py)
    return {
        "name": g["arena"],
        "mode": "Spleef",
        "type": "Match",
        "team-options": {
            "named-teams": False,
            "team-size": 1,
            "team-amount": f"{LEAST(g)}-{g['most']}" if "most" in g else f"{LEAST(g)}+",
            "team-selection": "none",
        },
        "modules": ["scoreboards"],
        # in a duel one dies for good and comes back: the game counts, not the arena
        "lives": {"enabled": True, "amount": 100000} if g in FIGHTS else {"enabled": False},
        "victory-conditions": {
            "teams-alive": {"amount": 0 if own else 1},
            "time-limit": {"time-limit": f"{g.get('minutes', 5)}m"},
        },
        "layer-decay-delay": "10m" if decay else "2m",
        "layer-decay-time": "1m",
        "game": "bow_spleef" if decay or own else g["game"],  # bow_spleef: no floor rule of its own
        "events": {
            "on-join": [
                "store{types=all}",
                "change-gamemode{gamemode=adventure}",
                "teleport{location=waitroom}",
                *place(number),
            ],
            # Watching happens on the balcony, in adventure mode, with the same way out as players
            "on-spectate": [
                "store{types=all}",
                "change-gamemode{gamemode=adventure}",
                "teleport{location=spectator}",
                *place(numeros.BALCONY + number),
                # walls hide everything from the balcony
                *(
                    [console(f"execute as %player% at @s run function {NS}:{g['id']}/regarde")]
                    if g in FLYING
                    else []
                ),
            ],
            "on-leave": [*rank("fin"), *place(0), "clear-effects", "restore{types=all}"],
            "on-death": [
                console(f"execute as %player% at @s run function {NS}:{g['id']}/mort"),
                "respawn",
            ]
            if g in FIGHTS
            else [
                *rank("fin"),
                "clear-inventory",
                "respawn",
                "delay{ticks=1}",
                "change-gamemode{gamemode=spectator}",
                "teleport{location=waitroom}",
                console(f"execute as %player% at @s run function {NS}:spectre/debut"),
            ],
        },
        # Without block-interact, a click with the bed is ignored when the player looks at a near block; adventure mode protects the blocks
        "options": [
            "block-break{enabled=false}",
            "block-place{enabled=false}",
            "block-drops{enabled=false}",
            "block-interact{enabled=true}",
            "item-drops{enabled=false}",
            "keep-inventory{enabled=true}",
            "keep-experience{enabled=true}",
            "damage-entities{option=never}",
            "damage-players{option=never}",
        ],
        "initial-phase": "waiting",
        "phases": {
            "waiting": {
                "allow-join": True,
                "next-phase": "countdown",
                "events": {"on-start": [phase(0)]},
            },
            "countdown": {
                "allow-join": True,
                "allow-spectate": True,
                "revert-phase": True,
                "next-phase": "ingame",
                "countdown-time": f"{GATHER(g)}s",
                "events": {
                    "on-start": [*([] if own else ["paste-layers"]), phase(1)],
                    "on-complete": [
                        "teleport{location=team_spawn}",
                        "play-sound{sound=block.note_block.pling;pitch=2;volume=1}",
                    ],
                },
            },
            "ingame": {
                "allow-join": g in LATE_JOIN,
                "allow-spectate": True,
                "next-phase": "victory",
                "options": ["block-interact{enabled=true}"]
                + (
                    [
                        "block-break{enabled=true}",
                        "block-place{enabled=true}",
                        "damage-entities{option=always}",  # to take back a frame or an armor stand
                    ]
                    if g in BUILD
                    else [
                        "block-break{enabled=true}",
                        "block-place{enabled=true}",
                        "item-drops{enabled=true}",
                        "damage-players{option=always}",  # the teams of the game itself decide
                    ]
                    if g in DUELS
                    else [
                        "damage-players{option=always}",
                        "damage-entities{option=always}",  # the straw dummies of the training
                    ]
                    if g in GUN
                    else ["damage-entities{option=always}"]  # a left click on what one uses
                    if g in PALACE
                    else []
                ),
                "events": {
                    "on-start": [console(f"tag %player% add mj_vivant_{g['id']}")]
                    + (GROUNDED if own else GROUNDED[:1])
                    + (
                        [console(f"execute as %player% run function {NS}:spleef/pelle")]
                        if g["shovel"]
                        else []
                    )
                    + [phase(2)]
                },
            },
            "victory": {
                "allow-join": False,
                "allow-spectate": False,
                "next-phase": "waiting",
                "duration": "1s" if own else "5s",  # ours show who won before; zero is refused
                "events": {
                    "on-start": [phase(3)],
                    "on-complete": ["leave"],
                    "on-victory": [
                        *rank("gagne"),
                        "send-message{message=<green><bold>Bravo, tu as gagné !</bold></green>}",
                        "play-sound{sound=entity.player.levelup;pitch=1;volume=1}",
                    ],
                    "on-lose": [
                        "send-message{message=<red>Perdu, bien joué quand même !</red>}",
                        "play-sound{sound=block.anvil.place;pitch=0;volume=1}",
                    ],
                    "on-draw": [
                        *rank("fin" if own else "egal"),
                        "send-message{message=<yellow>%s</yellow>}"
                        % ("Temps écoulé, la partie est finie !" if own else "Égalité !"),
                        "play-sound{sound=block.beacon.deactivate;pitch=0;volume=1}",
                    ],
                },
            },
        },
    }


def bounds(x1, y1, z1, x2, y2, z2):
    return {"min-x": x1, "min-y": y1, "min-z": z1, "max-x": x2, "max-y": y2, "max-z": z2}


def spawns(g):
    """One spot per player, on the edge of the top floor, facing the middle."""
    if "starts" in g:
        yaw = 90.0 if g in RACES else 180.0
        return [
            dict(x=x + 0.5, y=float(y), z=z + 0.5, yaw=float(own[0] if own else yaw), pitch=0.0)
            for x, y, z, *own in g["starts"]
        ]
    r, n = g["half"] - 2, SLOTS // 4
    y = max(g["layers"]) + 1
    out = []
    for i in range(n):
        d = -r + round(2 * r * i / n)
        for x, z, yaw in ((d, -r, 0), (r, d, 90), (-d, r, 180), (-r, -d, -90)):
            out.append(dict(x=g["x"] + x + 0.5, y=float(y), z=z + 0.5, yaw=float(yaw), pitch=0.0))
    return out


def gmap(g):
    x, h = g["x"], g["half"]
    wx, wy, wz = g["wait"]
    yaw, pitch = LOOK_FROM(g)
    wait = dict(x=wx + 0.5, y=float(wy), z=wz + 0.5, yaw=float(yaw), pitch=float(pitch))
    z0, y1 = g.get("span", (-h, 300))
    out = {
        "name": g["map"],
        "arena": g["arena"],
        "type": "static",
        "world": WORLD,
        "bounds": bounds(x - h - 2, 64, z0, x + h + 2, y1, h + 2),
        "spawns": {
            "waitroom": wait,
            "spectator": dict(wait),
            "team-spawns": {"Default": {"spawns": spawns(g)}},
        },
        "layers": [
            {"bounds": bounds(x - h, y, -h, x + h, y, h), "block-data": "minecraft:" + g["block"]}
            for y in g["layers"]
        ],
        "death-region": bounds(x - h - 1, 68, -h - 1, x + h + 1, 76, h + 1),
    }
    if g in OWN:
        del out["death-region"]  # nobody is out by falling
    return out


def plugin(site, name, member, path=None):
    """A settings file as the plugin ships it, remembered to store only our changes. path: where it goes."""
    jar = next(j for j in site.jars.glob("*.jar") if j.name.lower().startswith(name.lower()))
    text = zipfile.ZipFile(jar).read(member).decode("utf-8")
    site.settings[f"plugins/{name}/{path or member}"] = (name, member, yaml.safe_load(text))
    return text


FR = {
    "arena-advanced-phase": "<yellow>C'est lancé !</yellow>",
    "arena-already-in-arena": "<red>Tu es déjà dans une partie !</red>",
    "arena-arena-with-name": "<red>Cette arène n'existe pas !</red>",
    "arena-error": "<red>Erreur en rejoignant la partie : {} !</red>",
    "arena-fight": "<green><bold>C'est parti !</bold></green>",
    "arena-full": "<red>La partie est pleine !</red>",
    "arena-joined": "<yellow>Tu as rejoint <gold>{}</gold> !</yellow>",
    "arena-left": "<yellow>Tu as quitté <gold>{}</gold>.</yellow>",
    "arena-kicked-player": "<red>Tu as été retiré de la partie !</red>",
    "arena-no-open-arenas": "<red>Aucune partie ouverte !</red>",
    "arena-no-open-maps-for-arena": "<red>Aucune carte pour ce jeu !</red>",
    "arena-not-in-arena": "<red>Tu n'es dans aucune partie !</red>",
    "arena-not-joinable": "<red>Partie en cours : attends la fin, ou regarde-la !</red>",
    "arena-not-spectatable": "<red>Impossible de regarder cette partie pour le moment !</red>",
    "arena-spectate": "<yellow>Tu regardes <gold>{}</gold>.</yellow>",
    "arena-starts-cancelled": "<red>Départ annulé : il n'y a plus assez de joueurs.</red>",
    "arena-starts-in": "<yellow>{} commence dans <gold>{}</gold> !</yellow>",
    "cannot-leave-arena": "<red>Tu ne peux pas sortir de l'arène !</red>",
    "command-no-permission": "<red>Tu n'as pas le droit d'utiliser cette commande !</red>",
    "util-second": "seconde",
    "util-seconds": "secondes",
    "util-minute": "minute",
    "util-minutes": "minutes",
}


def arenes(site):
    """The plugins that hold the arenas, and what each player may do."""
    ba = site.folder / "plugins/BattleArena"
    sp = site.folder / "plugins/ArenaSpleef"
    for g in ALL:
        W(sp / f"arenas/{g['id']}.yml", D(arena(g)))
        name = g["id"] if "level" in g else g["map"].lower()
        W(ba / f"maps/{g['arena'].lower()}/{name}.yml", D(gmap(g)))
    c = yaml.safe_load(plugin(site, "BattleArena", "config.yml"))
    c["events"] = {}
    W(ba / "config.yml", D(c))
    c = yaml.safe_load(plugin(site, "ArenaSpleef", "config.yml"))
    c["projectiles-break-blocks"] = True  # only the snow of the arena: the plugin checks it
    W(sp / "config.yml", D(c))
    W(ba / "messages.yml", D(FR))  # the plugin adds the others
    nodes = {
        f"battlearena.command.{g['arena'].lower()}.{n}": {"description": f"{g['name']}: {n}", "default": True}
        for g in ALL
        for n in ("join", "join.map", "leave", "spectate")
    }
    nodes["minijeux.jamais"] = {
        "description": "Never granted: lets a menu act without opening",
        "default": False,
    }
    # Akropolis lets operators break, place and use the blocks of the lobby: in creative mode, a click broke
    # the map. Paper reads this file before the plugins and keeps the first definition of a permission, so
    # this group replaces the one of Akropolis.
    nodes["akropolis.block.*"] = {
        "description": "The lobby stays as it is, for operators too",
        "default": True,
        "children": {f"akropolis.block.{n}": False for n in ("break", "place", "interact")},
    }
    nodes["akropolis.player.*"] = {
        "description": "Nobody hits anybody in the lobby, not even an operator",
        "default": True,
        "children": {"akropolis.player.pvp": False},
    }
    W(site.folder / "permissions.yml", D(nodes))


def accueil(site):
    """The plugins of the lobby and of the player list, and those of the menus."""
    z = site.menus
    ak = site.folder / "plugins/Akropolis"
    A = lambda n: yaml.safe_load(plugin(site, "Akropolis", n))
    c = A("config.yml")
    c["disabled-worlds"] = {"invert": True, "worlds": ["world"]}  # active in the hub only
    for k in ("anti_wdl", "announcements", "anti_swear", "fight_mode", "groups", "launchpad"):
        c[k]["enabled"] = False
    TITLE = GRAD % f"✿ {SC(NAME)} {KANJI} ✿"
    c["scoreboard"]["enabled"] = False  # the pills replace it
    c["tablist"]["enabled"] = False  # it takes its own away in the arenas: TAB shows it everywhere
    c["world_settings"]["disable_mob_spawning"] = (
        False  # the game rule already stops mobs; characters need it
    )
    c["double_jump"].update(cooldown=1, launch_power=1.1)
    # The plugin refuses the double jump to whoever may use /fly, so to every operator: let them fly in the lobby
    c["fly"]["force_on_join"] = True
    c["join_leave_messages"].update(
        join_message="<dark_gray>[<green>+<dark_gray>] <white><player>",
        quit_message="<dark_gray>[<red>-<dark_gray>] <white><player>",
    )
    c["join_events"] = [
        "[GAMEMODE] adventure",
        f"[TITLE] {TITLE};<white>" + SC("ouvre ta boussole pour choisir un jeu") + ";1;3;1",
        "[SOUND] ENTITY_PLAYER_LEVELUP",
    ]
    c["join_settings"]["firework"]["enabled"] = False
    c["join_settings"]["clear_inventory"] = True
    c["custom_join_items"]["items"] = {
        "boussole": {
            "material": "COMPASS",
            "amount": 1,
            "slot": 4,
            "glow": True,
            "cooldown": 0,
            "display_name": "<light_purple><b>Choisir un jeu</b> <gray>(clic droit)",
            "lore": ["<gray>Ouvre le menu des mini-jeux"],
            "actions": ["[COMMAND] jeux"],
        },
        "groupe": {
            "material": "PINK_PETALS",
            "amount": 1,
            "slot": 0,
            "glow": False,
            "cooldown": 0,
            "display_name": "<#ff9ecf><b>Jouer en groupe</b> <gray>(clic droit)",
            "lore": ["<gray>Invite tes amis : ils te suivent dans les jeux"],
            "actions": ["[COMMAND] party"],
        },
        "profil": profil.ITEM,
    }
    h = c["player_hider"]
    h["not_hidden"].update(
        display_name="<gray>Joueurs : <green>visibles <gray>(clic droit)",
        lore=["<gray>Clique pour cacher les autres"],
    )
    h["hidden"].update(
        display_name="<gray>Joueurs : <red>cachés <gray>(clic droit)", lore=["<gray>Clique pour les revoir"]
    )
    W(ak / "config.yml", D(c))

    # The player list, the same in the lobby and in the games. Its header starts over the pills at the top of the
    # screen: a picture hides them (banniere.py), and the names come below. The plugin does nothing else.
    c = yaml.safe_load(plugin(site, "TAB", "config/config.yml", "config.yml"))
    for k in ("tablist-name-formatting", "scoreboard-teams", "playerlist-objective", "proxy-support"):
        c[k]["enabled"] = False
    rule = "<dark_gray>" + "─" * 24
    dot = "  <dark_gray>•  "
    c["header-footer"]["designs"] = {
        "default": {
            "header": [banniere.TEXT] + [""] * (banniere.LINES - 1),
            "footer": [
                rule,
                f"<gray>{SC('en ligne')} <white>%online%{dot}<gray>{SC('ping')} <white>%ping% ms",
                f"<#ff9ecf>/jeux <gray>{SC('choisir')}{dot}<#ff9ecf>/party <gray>{SC('groupe')}{dot}<#ff9ecf>/hub <gray>{SC('sortir')}",
                "",
            ],
        }
    }
    c["placeholder-output-replacements"] = {}
    c["conditions"] = {}
    W(site.folder / "plugins/TAB/config.yml", D(c))

    W(
        ak / "data.yml",
        D({"chat_locked": False})
        + "spawn:\n  ==: org.bukkit.Location\n  world: world\n  x: 0.5\n  y: 101.0\n  z: 9.5\n  pitch: 0.0\n  yaw: 180.0\n",
    )
    c = A("commands.yml")
    c.pop("custom_commands")  # /jeux is a command of the menu plugin
    W(ak / "commands.yml", D(c))
    m = plugin(site, "Akropolis", "messages.yml")
    for x, y in {
        "<gold><b>Akropolis <reset><dark_gray>||": f"<light_purple><b>{NAME} <reset><dark_gray>|",
        "You are forbidden to use this.": "Tu n'as pas le droit de faire ça.",
        "You must wait <yellow><time>s <red>before doing this again!": "Attends encore <yellow><time>s<red>.",
        "Player visibility disabled.": "Joueurs cachés.",
        "Player visibility enabled.": "Joueurs visibles.",
    }.items():
        assert x in m, x
        m = m.replace(x, y)
    W(ak / "messages.yml", m)
    c = yaml.safe_load(plugin(site, "zMenu", "config.yml"))
    c.update(
        {
            "generate-default-file": False,
            "enable-information-message": False,
            "skip-update-check": True,
            "enable-player-open-inventory-logs": False,
            "cooldown-click-milliseconds": 80,  # its 250 would lose half of what is bought in a hurry
        }
    )
    W(z / "config.yml", D(c))
    W(
        site.folder / "spigot.yml", "advancements:\n  disabled:\n  - minecraft\n"
    )  # no recipe popups; ours (minijeux:*) stay
