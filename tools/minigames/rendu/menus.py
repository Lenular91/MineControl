"""The windows of the menus: the compass, the gate of each game, the choices made during a game."""

from types import SimpleNamespace

from jeux.liste import ALL, FAMILIES, GAMES
from lobby import fondateur, groupes, profil, quartiers
from moteur import numeros, records, rejouer, salles
from moteur.arenes import (
    ALONE,
    BASE_OF,
    CHOICES,
    DUELS,
    FEW,
    GATHER,
    HALLS,
    LATE_JOIN,
    LEAST,
    MAPPED,
    MOST,
    NUMBER,
    OPENED,
    RACES,
    SHOWN,
    SIDES,
)
from moteur.commun import NS, SC, D, W
from moteur.plan import found
from outils.regles import duels, toile
from rendu import fenetres


def frame(site, name, draw, text, hexa):
    """The title of a window; draw(text): its background, drawn once for the windows that share a name."""
    if name not in site.sheets:
        site.sheets[name] = draw(text)
    return fenetres.title(list(site.sheets).index(name), f"<{hexa}><b>{SC(text)}</b>")


def window(site, name, content):
    z = site.menus
    W(z / f"inventories/{name}.yml", D(fenetres.dress(content)))


EARLY = (
    "hide_seek",
    "loup_garou",
)  # their windows came before those of the duels: each background keeps its number
rgb = fenetres.rgb
told = lambda g: ["<gray>" + line for rule in g["rules"] for line in fenetres.lore(rule)]
facts = lambda g: [
    f"<#ff9ecf>◆ <gray>{SC('joueurs')} <white>{SHOWN(g)} à {MOST(g)}"
    if g not in DUELS
    else f"<#ff9ecf>◆ <gray>{SC('équipes')} <white>{', '.join(SIDES(g))}",
    f"<#ff9ecf>◆ <gray>{SC('carte')} <white>{g['map']}"
    if g not in MAPPED
    else f"<#ff9ecf>◆ <gray>{SC('cartes')} <white>{', '.join(o['map'] for o in HALLS(g))}",
]
run = lambda *commands: [{"type": "close"}, {"type": "player_command", "commands": list(commands)}]
given = lambda key, value, how="EQUAL_TO": {
    "requirements": [
        {"type": "placeholder", "placeholder": f"%zmenu_argument_{key}%", "value": str(value), "action": how}
    ]
}
# The compass: a row for each family of games. The data pack opens it, and tells for each game how many
# players it has (n) and what they do (e: 0 nobody, 1 they wait, 2 they play).
ROWS = [(*FAMILIES[f], [g for g in GAMES if g["family"] == f]) for f in FAMILIES]
assert sum(len(r[-1]) for r in ROWS) == len(GAMES)
it = {}
COMPASS = fenetres.compass([len(r[-1]) for r in ROWS])


def boussole(site):
    """The compass: a row for each family of games."""
    fn = site.fn
    it = {}
    for (line, high, squares), family, (name, _, color, games) in zip(COMPASS, FAMILIES, ROWS):
        it[f"quartier_{family}"] = {  # its name leads to its quarter of the lobby
            "slots": fenetres.spread((line, 0), fenetres.NAMED, high),
            "item": fenetres.unseen(
                f"<{color}><b>{SC(name)}</b>", ["<gray>Un quartier du hub", "", "<green>Clique pour y aller"]
            ),
            "sound": "UI_BUTTON_CLICK",
            "actions": run(quartiers.ORDER(family)),
        }
        for (row_, column), g in zip(squares, games):
            a, k = g["arena"].lower(), NUMBER[g["id"]]
            ask = lambda what: f"trigger mj_mode set {salles.order(k, what)}"
            play, watch = (
                (ask(salles.OPEN), ask(salles.WATCH)) if g in DUELS else (f"{a} join", f"{a} spectate")
            )
            if g in FEW + ALONE:
                play = f"trigger mj_carte set {k}"
            if g in MAPPED:
                play, watch = (
                    f"trigger mj_carte set {k + what}" for what in (numeros.WINDOW, numeros.BUSIEST)
                )
            for state, now in enumerate(
                (
                    "<gray>Personne pour l'instant",
                    f"<#8fe08f>● En attente : <white>%zmenu_argument_n{k}%",
                    f"<#ffd65c>● En jeu : <white>%zmenu_argument_n{k}%",
                )
            ):
                it[f"{g['id']}_{state}"] = {
                    "slot": 9 * row_ + column,
                    "view-requirement": given(f"e{k}", state),
                    "item": {
                        "material": g["icon"].upper(),
                        "amount": f"%zmenu_argument_n{k}%" if state else 1,
                        "name": f"<{g['hexa']}><b>{SC(g['name'])}</b>",
                        "flags": ["HIDE_ATTRIBUTES", "HIDE_ADDITIONAL_TOOLTIP"],
                        "lore": [
                            *told(g),
                            "",
                            *facts(g),
                            now,
                            "",
                            "<green>Clic gauche : "
                            + (
                                "choisir la taille des équipes"
                                if g in DUELS
                                else "choisir la carte"
                                if g in MAPPED
                                else "jouer"
                            ),
                            "<yellow>Clic droit : regarder",
                        ],
                        **({"glow": True} if state else {}),
                    },
                    "sound": "UI_BUTTON_CLICK",
                    "click-requirement": {
                        "jouer": {"clicks": ["LEFT", "SHIFT_LEFT"], "success": run(play)},
                        "voir": {"clicks": ["RIGHT", "SHIFT_RIGHT"], "success": run(watch)},
                    },
                }
    draw = lambda text: fenetres.games(text, [(n, i, rgb(c), len(games)) for n, i, c, games in ROWS])
    window(
        site,
        "mj_jeux",
        {"size": 54, "name": frame(site, "jeux", draw, "choisis ton jeu", "#ffd9ea"), "items": it},
    )
    W(
        fn / "jeux.mcfunction",  # as who opens it
        "\n".join(
            line
            for k, g in enumerate(GAMES, 1)
            for line in (
                f"execute store result storage {NS}:jeux a.n{k} int 1 run scoreboard players get #{g['id']}_tout mj_n",
                f"data modify storage {NS}:jeux a.e{k} set value 0",
                f"execute if score #{g['id']}_tout mj_n matches 1.. run data modify storage {NS}:jeux a.e{k} set value 2",
                *(  # somebody waits in one of its rooms
                    f"execute if score #{o['id']} mj_n matches 1.. if score #{o['id']}_p mj_n matches ..1"
                    f" run data modify storage {NS}:jeux a.e{k} set value 1"
                    for o in HALLS(g)
                ),
            )
        )
        + f"\nfunction {NS}:jeux_ouvre with storage {NS}:jeux a\n",
    )
    W(
        fn / "jeux_ouvre.mcfunction",
        "$zmenu open mj_jeux @s false "
        + " ".join(f"{a}{k}:$({a}{k})" for k in range(1, len(GAMES) + 1) for a in "ne")
        + "\n",
    )


def salons(site):
    """A duel, at its gate: how many a side."""
    # A duel, at its gate: how many a side. The data pack tells how many wait (w) and how many games go on (g).
    for g in OPENED:
        k, names = NUMBER[g["id"]], SIDES(g)
        ask = lambda what: run(f"trigger mj_mode set {salles.order(k, what)}")
        places = fenetres.modes_at(len(names))
        it = {
            "infos": {
                "slots": fenetres.spread((0, 3), 3, 2),
                "item": fenetres.unseen(f"<{g['hexa']}><b>{SC(g['name'])}</b>", [*told(g), "", *facts(g)]),
            }
        }
        for size, name, (at, columns) in zip(g["modes"], names, places):
            title = f"<{g['hexa']}><b>{SC(salles.NAMES[size])}</b> <white>{name}"
            text = [
                f"<gray>{'Chacun pour soi' if size == 1 else f'{size} joueurs par équipe'}",
                "",
                f"<#8fe08f>● En attente : <white>%zmenu_argument_w{size}%",
                f"<#ffd65c>● Parties en cours : <white>%zmenu_argument_g{size}%",
                "",
                "<green>Clique pour jouer",
            ]
            *under, last = fenetres.spread(at, columns, 1)
            act = {"sound": "UI_BUTTON_CLICK", "actions": ask(size)}
            it[f"mode_{size}"] = {"slots": under, "item": fenetres.unseen(title, text), **act}
            it[f"mode_{size}_vide"] = {
                "slot": last,
                "view-requirement": given(f"w{size}", 0),
                "item": fenetres.unseen(title, text),
                **act,
            }
            it[f"mode_{size}_attend"] = {  # a lantern is lit: somebody waits there
                "slot": last,
                "view-requirement": given(f"w{size}", 0, "DIFFERENT_STRING"),
                "item": {
                    "material": "LANTERN",
                    "amount": f"%zmenu_argument_w{size}%",
                    "name": title,
                    "lore": text,
                    "glow": True,
                },
                **act,
            }
        for (at, columns), name, lines, act in (
            (
                fenetres.WATCHED,
                "<yellow><b>" + SC("regarder") + "</b>",
                ["<gray>Suis une partie en volant"],
                ask(salles.WATCH),
            ),
            (
                fenetres.OTHERS,
                "<#c77dff><b>" + SC("tous les jeux") + "</b>",
                ["<gray>Rangés par catégorie"],
                run("jeux"),
            ),
        ):
            it[f"bas_{at[1]}"] = {
                "slots": fenetres.spread(at, columns, 1),
                "item": fenetres.unseen(name, lines),
                "sound": "UI_BUTTON_CLICK",
                "actions": act,
            }
        draw = lambda text: fenetres.modes(text, g["pill"][0], rgb(g["hexa"]), names)
        window(
            site,
            f"mj_{g['id']}",
            {"size": 45, "name": frame(site, g["id"], draw, g["name"], g["hexa"]), "items": it},
        )


def cartes(site):
    """A game with several maps, at its gate: a card for each."""
    # A game with several maps, at its gate: a card for each. The data pack tells who is there (n and e) and, for a
    # race, the record of the server, who holds it and the best time of who looks (records.py).
    for g in CHOICES:
        halls, scenes = HALLS(g), found(f"jeux.{g['id']}.vignettes").SCENES
        draw = lambda text: fenetres.maps(
            text, g["pill"][0], rgb(g["hexa"]), scenes, [o["map"] for o in halls]
        )
        places = fenetres.cards(len(halls))
        top = places[0][0]
        it = {
            "infos": {
                "slots": fenetres.spread((0, 3), 3, top),
                "item": fenetres.unseen(f"<{g['hexa']}><b>{SC(g['name'])}</b>", [*told(g), "", *facts(g)]),
            }
        }
        for k, (o, at) in enumerate(zip(halls, places), 1):
            slots = fenetres.spread(at, 3, 2)
            corner = slots[2]  # upper right: a lantern when somebody is there
            times = records.lines(k) if g in RACES else []
            ask = lambda order: run(f"trigger mj_carte set {order}")
            act = {
                "sound": "UI_BUTTON_CLICK",
                "click-requirement": {
                    "jouer": {"clicks": ["LEFT", "SHIFT_LEFT"], "success": ask(NUMBER[o["id"]])},
                    "voir": {
                        "clicks": ["RIGHT", "SHIFT_RIGHT"],
                        "success": ask(numeros.WATCH + NUMBER[o["id"]]),
                    },
                },
            }
            title = f"<{g['hexa']}><b>{SC(o['map'])}</b>"
            for state, (now, lamp) in enumerate(
                (
                    ("<gray>Personne pour l'instant", None),
                    (f"<#8fe08f>● En attente : <white>%zmenu_argument_n{k}%", "LANTERN"),
                    (f"<#ffd65c>● En jeu : <white>%zmenu_argument_n{k}%", "SOUL_LANTERN"),
                )
            ):
                text = [
                    *("<gray>" + line for line in fenetres.lore(o["about"])),
                    "",
                    *times,
                    now,
                    "",
                    "<green>Clic gauche : jouer",
                    "<yellow>Clic droit : regarder",
                ]
                when = given(f"e{k}", state)
                it[f"carte_{k}_{state}"] = {
                    "slots": [s for s in slots if not lamp or s != corner],
                    "view-requirement": when,
                    "item": fenetres.unseen(title, text),
                    **act,
                }
                if lamp:
                    it[f"carte_{k}_{state}_lampe"] = {
                        "slot": corner,
                        "view-requirement": when,
                        "item": {
                            "material": lamp,
                            "amount": f"%zmenu_argument_n{k}%",
                            "name": title,
                            "lore": text,
                            "glow": True,
                        },
                        **act,
                    }
        row = places[-1][0] + 2
        for column, name, lines, act in (
            (
                0,
                "<green><b>" + SC("au hasard") + "</b>",
                ["<gray>Une carte où personne ne joue"],
                run(f"trigger mj_carte set {numeros.ANY + NUMBER[g['id']]}"),
            ),
            (5, "<#c77dff><b>" + SC("tous les jeux") + "</b>", ["<gray>Rangés par catégorie"], run("jeux")),
        ):
            it[f"bas_{column}"] = {
                "slots": fenetres.spread((row, column), 4, 1),
                "item": fenetres.unseen(name, lines),
                "sound": "UI_BUTTON_CLICK",
                "actions": act,
            }
        window(
            site,
            f"mj_{g['id']}",
            {"size": 9 * (row + 1), "name": frame(site, g["id"], draw, g["name"], g["hexa"]), "items": it},
        )


def jeux(site):
    """One game, at its gate."""
    # One game, at its gate
    for g in GAMES:
        if g in DUELS or g in MAPPED:
            continue
        a = g["arena"].lower()
        press = lambda key, name, lines, command: {
            "slots": fenetres.spread(fenetres.GATE[key], 3, 2),
            "item": fenetres.unseen(name, lines),
            "sound": "UI_BUTTON_CLICK",
            "actions": run(command),
        }
        draw = lambda text: fenetres.gate(
            text, g["pill"][0], rgb(g["hexa"]), f"{SHOWN(g)} à {MOST(g)} joueurs", g["map"]
        )
        window(
            site,
            f"mj_{g['id']}",
            {
                "size": 45,
                "name": frame(site, g["id"], draw, g["name"], g["hexa"]),
                "items": {
                    "infos": {
                        "slots": fenetres.spread((0, 3), 3, 2),
                        "item": fenetres.unseen(
                            f"<{g['hexa']}><b>{SC(g['name'])}</b>",
                            [*told(g), "", *facts(g)],
                        ),
                    },
                    "jouer": press(
                        "jouer",
                        "<green><b>" + SC("jouer") + "</b>",
                        [
                            f"<gray>Départ {GATHER(g)} secondes après",
                            "<gray>le premier joueur" if LEAST(g) == 1 else "<gray>le deuxième joueur",
                        ],
                        f"trigger mj_carte set {NUMBER[g['id']]}",
                    ),
                    "voir": press(
                        "voir",
                        "<yellow><b>" + SC("regarder") + "</b>",
                        [f"<gray>Suis la partie {'en volant' if g.get('flies') else 'depuis le balcon'}"],
                        f"{a} spectate",
                    ),
                    "autres": press(
                        "autres",
                        "<#c77dff><b>" + SC("tous les jeux") + "</b>",
                        ["<gray>Rangés par catégorie"],
                        "jeux",
                    ),
                },
            },
        )


def propres(site, games):
    """The windows that games draw themselves, and what their players may type."""
    titled = lambda *title: frame(site, *title)
    for g in games:
        for name, content in (site.windows[g["id"]] or (lambda _: {}))(titled).items():
            window(site, name, content)
        for name, command in site.orders[g["id"]].items():
            W(site.menus / f"commands/{name}.yml", D({"commands": {name: command}}))


def equipes(site):
    """Duels: the team one wishes for, and the windows of these games."""
    # Duels: the team one wishes for. The data pack gives how many chose each of them when it opens the window.
    for g in OPENED:
        teams = duels.TEAMS[: len(g["bases"])]
        wish = lambda value: [
            {"type": "close"},
            {"type": "player_command", "commands": [f"trigger mj_eq_v set {value}"]},
        ]
        press = lambda at, columns, rows, name, lines, value: {
            "slots": fenetres.spread(at, columns, rows),
            "item": fenetres.unseen(name, lines),
            **({"sound": "UI_BUTTON_CLICK", "actions": wish(value)} if value else {}),
        }
        row, chance = fenetres.CHANCE
        it = {
            "hasard": press(
                (row, chance[0]),
                len(chance),
                1,
                "<white><b>" + SC("au hasard") + "</b>",
                ["<gray>Le jeu complète les équipes"],
                9,
            ),
        }
        for t, columns in zip(teams, fenetres.banners(len(teams))):
            it[t.key] = press(
                (0, columns[0]),
                len(columns),
                2,
                f"<{t.hexa}><b>" + SC(f"équipe {t.name}") + "</b>",
                [f"<gray>Déjà choisie par <white>%zmenu_argument_c{t.n}%", "", "<green>Clique pour choisir"],
                t.n,
            )
        draw = lambda text: fenetres.teams(text, [(t.name, rgb(t.hexa)) for t in teams])
        window(
            site,
            f"mj_equipe_{g['id']}",
            {
                "size": 27,
                "name": frame(site, f"equipes_{len(teams)}", draw, "choisis ton équipe", "#ffd9ea"),
                "items": it,
            },
        )
        propres(site, [g])


def commandes(site):
    """The windows and the commands of the founder, of the profile and of the groups."""
    z = site.menus
    titled = lambda *title: frame(site, *title)
    for name, content in fondateur.windows(
        NS,
        titled,
        SC,
        [
            SimpleNamespace(
                number=NUMBER[g["id"]], id=g["id"], name=g["name"], icon=g["icon"], hexa=g["hexa"]
            )
            for g in GAMES
        ],
    ).items():
        window(site, f"mj_{name}", content)
    W(z / "commands/fondateur.yml", D({"commands": fondateur.commands(NS)}))
    for name, content in profil.windows(titled, SC, site.profiles).items():
        window(site, f"mj_{name}", content)
    W(z / "commands/profil.yml", D({"commands": profil.commands(NS)}))
    W(z / "commands/devine.yml", D({"commands": {"devine": toile.command(NS)}}))
    W(z / "commands/groupe.yml", D({"commands": {"party": groupes.command(NS)}}))
    # The compass, and the way back to the lobby for who lost the bed that leads there
    W(
        z / "commands/hub.yml",
        D(
            {
                "commands": {
                    "hub": {
                        "command": "hub",
                        "aliases": ["lobby"],
                        "actions": [
                            {
                                "type": "console_command",
                                "commands": [f"execute as %player% run function {NS}:rejouer/quitte"],
                            },
                            {"type": "player_command", "commands": [f"{GAMES[0]['arena'].lower()} leave"]},
                        ],
                    },
                    "jeux": {
                        "command": "jeux",
                        "aliases": ["menu"],
                        "actions": [
                            {
                                "type": "console_command",
                                "commands": [f"execute as %player% at @s run function {NS}:jeux"],
                            }
                        ],
                    },
                    "rejouer": rejouer.command(NS),
                }
            }
        ),
    )
    # The requirement always fails, so no window opens: closes the one that is open
    W(
        z / "inventories/mj_lg_ferme.yml",
        D(
            {
                "size": 9,
                "name": " ",
                "open-requirement": {
                    "requirements": [{"type": "permission", "permission": "minijeux.jamais"}],
                    "deny": [{"type": "close"}],
                },
                "items": {},
            }
        ),
    )
    # Runs a command as the player, the same way
    for name, command in [("quitter", f"{GAMES[0]['arena'].lower()} leave")] + [
        (f"{name}_{g['id']}", f"{g['arena'].lower()} {order}")
        for g in ALL
        for name, order in (("entrer", "join"), ("voir", "spectate"), ("lancer", "advance"))
    ]:
        W(
            z / f"inventories/mj_{name}.yml",
            D(
                {
                    "size": 9,
                    "name": " ",
                    "open-requirement": {
                        "requirements": [{"type": "permission", "permission": "minijeux.jamais"}],
                        "deny": [{"type": "player_command", "commands": [command]}],
                    },
                    "items": {},
                }
            ),
        )


def menus(site):
    """All of them. Their order gives its number to each background."""
    boussole(site)
    salons(site)
    cartes(site)
    jeux(site)
    propres(site, [g for g in LATE_JOIN if BASE_OF(g) in EARLY])
    equipes(site)
    propres(site, [g for g in LATE_JOIN if g not in DUELS and BASE_OF(g) not in EARLY])
    commandes(site)
