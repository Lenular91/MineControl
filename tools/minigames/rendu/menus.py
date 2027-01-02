"""The windows of the menus: the compass, the gate of each game, the choices made during a game."""

from types import SimpleNamespace

from jeux.liste import ALL, GAMES
from lobby import catalogue, fondateur, groupes, pages, profil
from moteur import numeros, records, rejouer, salles
from moteur.arenes import (
    CHOICES,
    DUELS,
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
from rendu import cadre, fenetres, pieces


def window(site, name, content):
    z = site.menus
    W(z / f"inventories/{name}.yml", D(fenetres.dress(content)))


def maker(site):
    """make(name, title without the pack, rows): a new window, in the font that they all share."""
    return lambda name, plain, rows=6: cadre.Window(site.letters, name, plain, rows)


told = lambda g: ["<gray>" + line for rule in g["rules"] for line in cadre.lore(rule)]
tip, CLOSE = cadre.Window.tip, cadre.CLOSE


def named_maps(g):
    """The maps of a game, six at most, on lines that fit beside the window."""
    names = [o["map"].replace(" ", "\u00a0") for o in HALLS(g)]  # a name is never cut
    more = len(names) - catalogue.PER_CHOICE
    text = ", ".join(names[: catalogue.PER_CHOICE]) + (f"… et {more} autres" if more > 1 else "… et une autre" if more == 1 else "")
    first, *rest = cadre.lore(text, 38)
    return [f"<#ff9ecf>◆ <gray>{SC('cartes')} <white>{first}", *(f"<white>   {line}" for line in rest)]


facts = lambda g: [
    f"<#ff9ecf>◆ <gray>{SC('joueurs')} <white>{SHOWN(g)} à {MOST(g)}"
    if g not in DUELS
    else f"<#ff9ecf>◆ <gray>{SC('équipes')} <white>{', '.join(SIDES(g))}",
    *(
        [f"<#ff9ecf>◆ <gray>{SC('carte')} <white>{g['map']}"] if g not in MAPPED else named_maps(g)
    ),
]
about = lambda g: tip(g["hexa"], g["name"], [*told(g), "", *facts(g)])
run = lambda *commands: [CLOSE, {"type": "player_command", "commands": list(commands)}]


def boussole(site):
    """The home, the families, the players, a game drawn by chance (lobby/pages.py)."""
    for name, content in pages.windows(maker(site), lambda g: [*told(g), "", *facts(g)]).items():
        window(site, f"mj_{name}", content)
    W(site.fn / "jeux.mcfunction", f"function {NS}:menu/accueil\n")  # the compass, /jeux


DUEL_AT = {1: [(0, 2, 5, 2)], 2: [(0, 0, 4, 2), (0, 5, 4, 2)], 3: [(0, 0, 4, 2), (0, 5, 4, 2), (2, 0, 4, 2)]}
DUEL_AT[4] = [*DUEL_AT[3], (2, 5, 4, 2)]


def salons(site):
    """A duel, at its gate: how many a side. The data pack tells how many wait (w) and how many games go on (g)."""
    for g in OPENED:
        k, names, teams = NUMBER[g["id"]], SIDES(g), len(g["bases"])
        ask = lambda what: run(f"trigger mj_mode set {salles.order(k, what)}")
        w = maker(site)(g["id"], g["name"])
        places = DUEL_AT[len(names)]
        w.banner(g, g["name"], sub=f"{teams} équipes")
        for size, name, at in zip(g["modes"], names, places):
            x, y, wide, _ = w.rect(at)
            w.looks(at, f"w{size}", {n: "attend" if n else "calme" for n in range(cadre.MOST_TOLD + 1)})
            picture, title = cadre.shared(f"gens_{size}"), salles.NAMES[size]
            long = w.fits(title, wide - 30)
            people = picture[1]().width // 2
            start = x + (wide - people - 4 - long) // 2
            w.drawn(picture, start, y + 3, people, 14)
            w.text(title, start + people + 4, y + 7)
            count = lambda text: w.part(x, lambda s: s.centred(text, x, wide, y + 21))
            w.choice(f"h.places{at[0]}.{size * teams}.@w{size}", x, {0: count(f"{size * teams} joueurs")}, cadre.MAUVE)
            waits = {n: count(f"{n} prêt{'s' * (n > 1)} sur {size * teams}") for n in range(1, cadre.MOST_TOLD + 1)}
            w.choice(f"h.attente{at[0]}.{size * teams}.@w{size}", x, waits, cadre.GREEN)
            text = [
                f"<gray>{'Chacun pour soi' if size == 1 else f'{size} joueurs par équipe'}",
                "",
                f"<#8fe08f>● En attente : <white>%zmenu_argument_w{size}%",
                f"<#ffd65c>● Parties en cours : <white>%zmenu_argument_g{size}%",
                "",
                "<green>Clique pour jouer",
            ]
            shown = pieces.unseen(f"<{g['hexa']}><b>{SC(title)}</b> <white>{name}", text)
            w.place(f"mode_{size}", at, shown, ask(size))
        if len(names) == 3:  # in the place of the fourth one, what the game is
            x, y, wide, _ = w.panel((2, 5, 4, 2))
            for j, line in enumerate(w.lines(g.get("pitch", g["rules"][0]), wide - 8, 3)):
                w.text(line, x + 4, y + 4 + 9 * j, colour=cadre.MAUVE)
            w.place("infos", (2, 5, 4, 2), about(g))
        else:
            w.button("infos", (1, 4, 1, 2) if len(names) != 1 else (2, 2, 5, 1), None, "?", about(g), None)
        w.button("regarder", (4, 0, 9, 1), "oeil", "Regarder", tip("yellow", "regarder", ["<gray>Suis une partie en volant"]), ask(salles.WATCH), "calme")
        w.foot(pages.back(act=[catalogue.ask(catalogue.BACK)]), pages.home(), love=pages.love(k))
        window(site, f"mj_{g['id']}", w.content())


def vignette(g, k):
    """(name, how it is drawn) of the picture of its map k."""
    file = cadre.of_game(g["id"], f"carte_{k}")
    if file:
        return f"carte_{g['id']}_{k}", lambda: pieces.image(file)
    from rendu import vignettes

    return f"carte_{g['id']}_{k}", lambda: vignettes.picture(found(f"jeux.{g['id']}.vignettes").SCENES[k - 1], k)


def cartes(site):
    """A game with several maps, at its gate: a card for each. The data pack tells who is there (n and e) and, for a race, the
    record of the server, who holds it and the best time of who looks (records.py)."""
    for g in CHOICES:
        sheets = catalogue.card_pages(HALLS(g))
        for page, halls in enumerate(sheets, 1):
            _cartes(site, g, halls, page, len(sheets))


def _cartes(site, g, halls, page, count):
    number, name = NUMBER[g["id"]], g["id"] if page == 1 else f"{g['id']}_p{page}"
    places = [(1 + 2 * (k // 3), 3 * (k % 3), 3, 2) for k in range(catalogue.PER_CHOICE if count > 1 else len(halls))]
    w = maker(site)(name, g["name"], places[-1][0] + 3)
    font = w.font
    w.banner(g, g["name"], sub=f"{len(HALLS(g))} cartes")
    for key, at, art, text, line, order in (
        ("voir", (0, 0, 4, 1), "oeil", "Regarder", "La carte où l'on joue le plus", numeros.BUSIEST),
        ("hasard", (0, 5, 4, 1), "de", "Au hasard", "Une carte où personne ne joue", numeros.ANY),
    ):
        w.button(key, at, art, text, tip("#ffd65c" if key == "voir" else "#8fe08f", text, [f"<gray>{line}"]), run(f"trigger mj_carte set {order + number}"))
    w.button("infos", (0, 4), None, "?", about(g), None)
    for k, (o, at) in enumerate(zip(halls, places), catalogue.PER_CHOICE * (page - 1) + 1):
        x, y, wide, _ = w.rect(at)
        w.looks(at, f"e{k}", {0: "calme", 1: "attend", 2: "joue"})
        picture, draw = vignette(g, k)
        w.put(*cadre.scene(picture, draw, wide - 4, 20), x + 2, y + 2)
        w.centred(cadre.brief(font, o["map"], g.get("cards", {}).get(o["map"]), wide - 4), x, wide, y + 24)
        # how many are there, in the corner of the picture
        badge = lambda n: w.part(x + wide - 14, lambda s: (s.put("pastille", lambda: pieces.panel(12, 11), x + wide - 14, y + 2), s.centred(str(n), x + wide - 14, 12, y + 4)))
        w.choice(f"h.gens{at[0]}.@n{k}", x + wide - 14, {n: badge(n) for n in range(1, cadre.MOST_TOLD + 1)})
        times = records.lines(k) if g in RACES else []
        ask = lambda order: run(f"trigger mj_carte set {order}")
        act = {
            "click-requirement": {
                "jouer": {"clicks": ["LEFT", "SHIFT_LEFT"], "success": ask(NUMBER[o["id"]])},
                "voir": {"clicks": ["RIGHT", "SHIFT_RIGHT"], "success": ask(numeros.WATCH + NUMBER[o["id"]])},
            },
        }
        for state, now in enumerate(
            (
                "<gray>Personne pour l'instant",
                f"<#8fe08f>● En attente : <white>%zmenu_argument_n{k}%",
                f"<#ffd65c>● En jeu : <white>%zmenu_argument_n{k}%",
            )
        ):
            text = [
                *("<gray>" + line for line in cadre.lore(o["about"])),
                "",
                *times,
                now,
                "",
                "<green>Clic gauche : jouer",
                "<yellow>Clic droit : regarder",
            ]
            w.place(f"carte_{k}", at, tip(g["hexa"], o["map"], text), act, when=[cadre.says(f"e{k}", state)], state=state)
    turns = None
    if count > 1:
        turn = lambda to, text: (tip("#ffd9ea", f"cartes {text}", [f"<gray>{page} sur {count}"]), [catalogue.ask(numeros.map_page(number, to))])
        turns = (turn(page - 1, "précédentes") if page > 1 else None, turn(page + 1, "suivantes") if page < count else None)
    w.foot(pages.back(act=[catalogue.ask(catalogue.BACK)]), pages.home(), love=pages.love(number), turns=turns)
    window(site, f"mj_{name}", w.content())


def jeux(site):
    """One game, at its gate."""
    for g in GAMES:
        if g in DUELS or g in MAPPED:
            continue
        w = maker(site)(g["id"], g["name"])
        w.banner(g, g["name"], sub=f"{SHOWN(g)} à {MOST(g)} joueurs")
        # its map: a picture, and its name under it
        at = (0, 0, 5, 3)
        x, y, wide, high = w.panel(at)
        file = cadre.of_game(g["id"], "carte")
        picture = (f"carte_{g['id']}", lambda: pieces.image(file)) if file else ("carte_jeu", lambda: pieces.image("carte"))
        w.put(*cadre.scene(*picture, wide - 4, 39), x + 2, y + 2)
        name = cadre.brief(w.font, g["map"], g.get("cards", {}).get(g["map"]), wide - 4)
        w.centred(name, x, wide, y + 43, cadre.GOLD)
        w.place("infos", at, about(g))
        start = [f"<gray>Départ {GATHER(g)} secondes après", "<gray>le premier joueur" if LEAST(g) == 1 else "<gray>le deuxième joueur"]
        w.pink("jouer", (0, 5, 4, 2), "jouer", "Jouer", tip("green", "jouer", start), run(f"trigger mj_carte set {NUMBER[g['id']]}"), lift=11)
        # who is there already: s, whether they wait or play, and w, how many
        x, y, wide, high = w.rect((0, 5, 4, 2))
        line = lambda text: w.part(x, lambda s: s.centred(text, x, wide, y + high - 13))
        some = range(1, cadre.MOST_TOLD + 1)
        there = {(0, 0): line("Sois le premier")} | {(1, n): line(f"{n} attend{'ent' * (n > 1)}") for n in some} | {(2, n): line(f"{n} en jeu") for n in some}
        w.choice("h.presse.@s.@w", x, there, "#ffe3f1")
        watch = [f"<gray>Suis la partie {'en volant' if g.get('flies') else 'depuis le balcon'}"]
        see = catalogue.click(catalogue.WATCH, catalogue.GAME, NUMBER[g["id"]])  # its map may sleep: the plugin would answer in English
        w.button("voir", (2, 5, 4, 1), "oeil", "Regarder", tip("yellow", "regarder", watch), [CLOSE, catalogue.ask(see)], "calme")
        # what one does there
        x, y, wide, high = w.panel((3, 0, 9, 2))
        lines = w.lines(g["rules"][0], wide - 12, 3)
        for j, line in enumerate(lines):
            w.text(line, x + 6, y + (high - 10 * len(lines)) // 2 + 1 + 10 * j, colour=cadre.SNOW)
        w.place("regles", (3, 0, 9, 2), about(g))
        w.foot(pages.back(act=[catalogue.ask(catalogue.BACK)]), pages.home(), love=pages.love(NUMBER[g["id"]]))
        window(site, f"mj_{g['id']}", w.content())


def propres(site, games):
    """The windows that games draw themselves, and what their players may type."""
    for g in games:
        for name, content in (site.windows[g["id"]] or (lambda _: {}))(maker(site)).items():
            window(site, name, content)
        for name, command in site.orders[g["id"]].items():
            W(site.menus / f"commands/{name}.yml", D({"commands": {name: command}}))


TEAMS_AT = {2: [(0, 0, 4, 2), (0, 5, 4, 2)], 4: [(0, 0, 2, 2), (0, 2, 2, 2), (0, 5, 2, 2), (0, 7, 2, 2)]}


def equipes(site):
    """Duels: the team one wishes for, and the windows of these games. The data pack gives how many chose each of them."""
    for g in OPENED:
        teams = duels.TEAMS[: len(g["bases"])]
        wish = lambda value: run(f"trigger mj_eq_v set {value}")
        w = maker(site)(f"equipe_{g['id']}", "Choisis ton équipe", 3)
        w.banner(g, "Ton équipe", sub="Choisis ta couleur")
        for t, at in zip(teams, TEAMS_AT[len(teams)]):
            w.board(at)
            x, y, wide, _ = w.rect(at)
            picture = f"equipe_{t.key}"
            w.drawn((picture, lambda: pieces.dyed(pieces.image("icones/titre_fleur"), cadre.rgb(t.hexa))), x, y + 1, wide, 22)
            title = t.name[0].upper() + t.name[1:]
            w.fits(title, wide - 4)
            w.centred(title, x, wide, y + 24, t.hexa)
            badge = lambda n: w.part(x + wide - 14, lambda s: (s.put("pastille", lambda: pieces.panel(12, 11), x + wide - 14, y + 2), s.centred(str(n), x + wide - 14, 12, y + 4)))
            w.choice(f"h.choisie.@c{t.n}", x + wide - 14, {n: badge(n) for n in range(cadre.MOST_TOLD + 1)})
            lines = [f"<gray>Déjà choisie par <white>%zmenu_argument_c{t.n}%", "", "<green>Clique pour choisir"]
            w.place(t.key, at, tip(t.hexa, f"équipe {t.name}", lines), wish(t.n))
        x, y, wide, high = w.rect((0, 4, 1, 2))
        w.drawn(cadre.shared("epees"), x - 2, y, wide + 4, high)
        w.pink("hasard", (2, 1, 7, 1), "de", "Au hasard", tip("white", "au hasard", ["<gray>Le jeu complète les équipes"]), wish(9))
        window(site, f"mj_equipe_{g['id']}", w.content())
        propres(site, [g])


def commandes(site):
    """The windows and the commands of the founder, of the profile and of the groups."""
    z = site.menus
    for name, content in fondateur.windows(
        NS,
        maker(site),
        [
            SimpleNamespace(
                number=NUMBER[g["id"]], id=g["id"], name=g["name"], icon=g["icon"], hexa=g["hexa"]
            )
            for g in GAMES
        ],
    ).items():
        window(site, f"mj_{name}", content)
    W(z / "commands/fondateur.yml", D({"commands": fondateur.commands(NS)}))
    for name, content in profil.windows(maker(site), site.profiles).items():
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
    """All of them."""
    for step in (boussole, salons, cartes, jeux, equipes):
        step(site)
    propres(site, [g for g in LATE_JOIN if g not in DUELS])
    commandes(site)
    assert not site.letters.faults, "\n".join(["some texts are too long:", *site.letters.faults])
