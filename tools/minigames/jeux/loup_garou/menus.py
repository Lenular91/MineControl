"""The windows of Loup-garou: the heads of the players one can choose, and the potions of the witch.

The data pack gives the names when it opens a window (« j1:Bob j2:- »), so each player sees their own list; « - »:
nobody at this place.
"""

from rendu import fenetres

SAVE, POISON, NOTHING = 21, 22, 23  # orders that are not a player


def windows(g, titled, choices):
    """name -> window (rendu/menus.py). choices: (name, title, what a click does, the words to choose nobody)."""
    out = {}
    seats = [r * 9 + c for r in (1, 2, 3) for c in range(1, 8)][:20]
    shown = lambda key: {
        "requirements": [
            {
                "type": "placeholder",
                "placeholder": f"%zmenu_argument_{key}%",
                "value": "-",
                "action": "DIFFERENT_STRING",
            }
        ]
    }
    order = lambda value: [
        {"type": "close"},
        {"type": "player_command", "commands": [f"trigger mj_lg_choix set {value}"]},
    ]

    def night(name, title, it):
        places = sorted({divmod(button["slot"], 9) for button in it.values()})
        draw = lambda text: fenetres.grid(text, 5, places, fenetres.rgb(g["hexa"]), g["pill"][0])
        out[f"mj_lg_{name}"] = {"size": 45, "name": titled(f"lg_{name}", draw, title, g["hexa"]), "items": it}

    for name, title, lore, blank in choices:
        it = {}
        for k, at in enumerate(seats, 1):
            it[f"joueur_{k}"] = {
                "slot": at,
                "view-requirement": shown(f"j{k}"),
                "item": {
                    "playerHead": f"%zmenu_argument_j{k}%",
                    "name": f"<{g['hexa']}><b>%zmenu_argument_j{k}%</b>",
                    "lore": ["", f"<gray>{lore}"],
                },
                "sound": "UI_BUTTON_CLICK",
                "actions": order(k),
            }
        if blank:
            it["rien"] = {
                "slot": 40,
                "item": {"material": "PAPER", "name": f"<white><b>{blank}</b>"},
                "sound": "UI_BUTTON_CLICK",
                "actions": order(NOTHING),
            }
        night(name, title, it)
    it = {}
    it["sauver"] = {
        "slot": 20,
        "view-requirement": shown("v"),
        "item": {
            "playerHead": "%zmenu_argument_v%",
            "name": "<green><b>Sauver %zmenu_argument_v%</b>",
            "lore": [
                "",
                "<gray>Les loups l'ont choisi cette nuit",
                "<gray>Une seule potion pour la partie",
            ],
        },
        "sound": "UI_BUTTON_CLICK",
        "actions": order(SAVE),
    }
    it["tuer"] = {
        "slot": 22,
        "view-requirement": shown("m"),
        "item": {
            "material": "WITHER_ROSE",
            "name": "<red><b>Empoisonner quelqu'un</b>",
            "lore": ["", "<gray>Une seule potion pour la partie"],
        },
        "sound": "UI_BUTTON_CLICK",
        "actions": order(POISON),
    }
    it["rien"] = {
        "slot": 24,
        "item": {"material": "PAPER", "name": "<white><b>Ne rien faire</b>"},
        "sound": "UI_BUTTON_CLICK",
        "actions": order(NOTHING),
    }
    night("sorciere", "tes potions", it)
    return out


def commands(g, NS):
    """The pack talks with /loup. The text goes to a storage, never into a command of ours: when it holds a quote, the
    game refuses the line, and the data pack finds nothing to repeat."""
    return {
        "loup": {
            "command": "loup",
            "arguments": [{"name": "message", "type": "string"}],
            "actions": [
                {
                    "type": "console_command",
                    "commands": [
                        f"data remove storage {NS}:loup dit",
                        f'data modify storage {NS}:loup dit set value "%message%"',
                        f"execute as %player% at @s run function {NS}:{g['id']}/dit",
                    ],
                }
            ],
        }
    }
