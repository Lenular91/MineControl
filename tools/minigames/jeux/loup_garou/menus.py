"""The windows of Loup-garou: the heads of the players one can choose, and the potions of the witch.

The data pack gives the names when it opens a window (« j1:Bob j2:- »), so each player sees their own list; « - »:
nobody at this place.
"""

from rendu.cadre import MAUVE, shared

SAVE, POISON, NOTHING = 21, 22, 23  # orders that are not a player


def windows(g, make, choices):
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

    def night(name, title, it, places, told, labels=()):
        w = make(f"lg_{name}", title, 5)
        w.banner(g, g["name"], sub=title[0].upper() + title[1:])
        w.heading(0, told)
        w.cells(places)
        w.adopt(it)
        for (row, column), text in zip(places, labels):
            x, y, *_ = w.rect((row + 1, column - 1))
            w.centred(text, x, 52, y + 3, MAUVE)
        if not any(row == 4 for row, _ in places):
            x, y, wide, high = w.rect((4, 0, 9, 1))
            w.drawn(shared("fleurs"), x, y, wide, high)
        out[f"mj_lg_{name}"] = w.content()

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
        night(name, title, it, [divmod(at, 9) for at in seats] + [(4, 4)] * bool(blank), "Choisis un joueur")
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
    night("sorciere", "tes potions", it, [(2, 2), (2, 4), (2, 6)], "Une fois par partie", ("Sauver", "Tuer", "Rien faire"))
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
