"""The windows of the compass: the home, a page for each family, who is connected, a game drawn by chance (ADR 0107, 0108).

What they show is counted by catalogue.py, which opens them with these arguments; here is only what is drawn, and what a click asks.
"""

from jeux.liste import FAMILIES, GAMES
from lobby import quartiers
from lobby.catalogue import (
    ARENA,
    BACK,
    BEFORE,
    CALM,
    CHANCE,
    GAME,
    GATHERS,
    HOME,
    IN_GAME,
    IN_LOBBY,
    LISTED,
    LISTS,
    LIVE,
    LOVE,
    LOVE_GATE,
    PLACES,
    PLAY,
    PLAYERS,
    PLAYS,
    PRESENT,
    SEATS,
    SEATS_AT,
    WAITS,
    WATCH,
    ask,
    click,
    first_page,
    people,
    sheets,
    tabbed,
)
from moteur.arenes import DUELS, MAPPED, NUMBER
from rendu import pieces
from rendu.cadre import (
    CLOSE,
    GOLD,
    GREEN,
    MAUVE,
    MOST_TOLD,
    SNOW,
    Window,
    arg,
    banner_of,
    command,
    icon_of,
    says,
    shared,
    words,
)
from rendu.pieces import PINK, SLOT

LEFT, SHIFT, RIGHT, KEY = ["LEFT"], ["SHIFT_LEFT"], ["RIGHT", "SHIFT_RIGHT"], ["SWAP_OFFHAND"]
TO_PLAY, TO_WATCH, TO_LOVE = "<green>Clic gauche : ", "<yellow>Clic droit : ", "<#ffd65c>Touche F : "
TO_SEE, AT_ONCE = TO_PLAY + "voir le jeu", "<green>Maj + clic gauche : "
OPEN = ["", "<green>Clique pour ouvrir"]
FLAGS = ["HIDE_ATTRIBUTES", "HIDE_ADDITIONAL_TOOLTIP"]
NAME = 3 * SLOT - 4  # pixels for a name, right of its item
LOOK = {CALM: "calme", WAITS: "attend", PLAYS: "joue", LIVE: "joue", GATHERS: "attend"}
HEADS = {"decouvre": "À découvrir", "moment": "En ce moment", "favoris": "Favoris", "recents": "Récents"}
NOTHING = {
    "favoris": ("Aucun favori pour l'instant", "Touche F sur un jeu : il vient ici"),
    "recents": ("Aucune partie pour l'instant", "Tes derniers jeux viendront ici"),
}
tip = Window.tip


def gestures(play=None, watch=None, love=None, show=None):
    """Each one: the actions of a click. show: what the left click does when it is not to play, which then asks for Shift."""
    plays = SHIFT if show else LEFT + SHIFT
    asked = (("montrer", LEFT, show), ("jouer", plays, play), ("voir", RIGHT, watch), ("favori", KEY, love))
    return {"click-requirement": {name: {"clicks": clicks, "success": act} for name, clicks, act in asked if act}}


# ---------------------------------------------------------------------- the last row of most windows: (tip, actions)
def back(line="La dernière page que tu as vue", act=None):
    return tip("#c77dff", "retour", [f"<gray>{line}"]), act or [ask(BACK)]


def home():
    return tip("#ff9ecf", "accueil", ["<gray>Ce qui se passe, tes favoris, tous les jeux"]), [ask(HOME)]


def love(number):
    """The star of a game: when it is not a favourite one, when it is."""
    line = ["<gray>Tes favoris sont à l'accueil de la boussole", ""]
    act = [ask(click(LOVE_GATE, GAME, number))]
    return (
        (pieces.unseen("<gray>Pas dans tes favoris", [*line, "<green>Clique pour l'ajouter"]), act),
        (pieces.unseen("<#ffd65c>Dans tes favoris", [*line, "<green>Clique pour le retirer"]), act),
    )


# ---------------------------------------------------------------------- what the home and the families share
def _how_many(family):
    count = sum(g["family"] == family for g in GAMES)
    return f"{count} jeu{'x' * (count > 1)}"


def _tabs(w, active):
    """The column on the left: always there, in every page."""
    w.put("rail", lambda: pieces.rail(106), 22, 18)
    for k, family in enumerate([None, *tabbed()]):
        name, _, colour = FAMILIES[family] if family else ("Accueil", None, "#ff9ecf")
        what = "Ce qui se passe, tes favoris" if family is None else _how_many(family)
        x, y, *_ = w.rect((k, 0))
        picture, draw = shared(f"onglet_{family or 'accueil'}")
        on = k == active
        w.put(f"{picture}_{'ici' if on else 'la'}", lambda: pieces.tab(draw(), on), x - 2 * on, y - 2 * on)
        lines = [f"<gray>{what}", "", "<#ff9ecf>Tu es ici" if on else "<green>Clique pour ouvrir"]
        w.place(f"onglet_{family or 'accueil'}", (k, 0), tip(colour, name, lines), [ask(first_page(family) if family else HOME)])


def name_on_card(font, g):
    """The whole name of a game if it holds on one line, else the one that its sheet gives for the cards."""
    return g["name"] if font.wide(g["name"]) <= NAME else g.get("short", g["name"])


def _named(s, font, x, y, name):
    lines = words(font, name, NAME)
    for j, line in enumerate(lines):
        s.centred(line, x, NAME, y + (4 if len(lines) == 1 else 8 * j))


def _squares(w, k, at, looks, beside=None):
    """The looks of the square k: only the one that its argument « e » names is seen. beside: the place of its name."""
    o = arg(f"o{k}")
    does = lambda gesture: ask(f"{gesture}{o}")  # the digits follow each other
    lines = [f"<gray>{arg(f'x{k}')}", None, f"<gray>{arg(f'z{k}')}", f"<gray>{arg(f'w{k}')}"]
    thing = {"material": arg(f"m{k}"), "amount": arg(f"n{k}"), "flags": FLAGS, "model-id": pieces.MARK}
    head = {"playerHead": arg(f"t{k}")}
    play, watch, loved = [CLOSE, does(PLAY)], [CLOSE, does(WATCH)], [does(LOVE)]
    a_game = play, watch, loved, [does(PRESENT)]  # its window takes the place of this one: the mouse does not move
    usual = [TO_SEE, AT_ONCE + "jouer", TO_WATCH + "regarder", TO_LOVE + "favori"]
    all_looks = {
        CALM: (thing, "gray", usual, a_game),
        LIVE: (thing, "#ffd65c", usual, a_game),
        GATHERS: (thing, "#8fe08f", usual, a_game),
        WAITS: (thing, "#8fe08f", [TO_PLAY + "jouer avec eux", *usual[2:]], (play, watch, loved)),
        PLAYS: (thing, "#ffd65c", ["<yellow>Clique pour regarder", TO_LOVE + "favori"], (watch, watch, loved)),
        IN_GAME: (head, "#ffd65c", [TO_PLAY + "rejoindre", TO_WATCH + "regarder"], (play, watch, None)),
        IN_LOBBY: (head, "gray", ["<green>Clique pour l'inviter dans ton groupe"], (play, play, None)),
    }
    for look in looks:
        item, colour, hints, acts = all_looks[look]
        text = [line or f"<{colour}>{arg(f'y{k}')}" for line in lines] + ["", *hints]
        name = f"<{arg(f'c{k}')}><b>{arg(f't{k}')}</b>"
        when = [says(f"e{k}", look)]
        w.place(f"case_{k}", at, {**item, "name": name, "lore": text}, gestures(*acts), when=when, state=look)
        if beside:
            w.place(f"case_{k}", beside, pieces.unseen(name, text), gestures(*acts), when=when, state=f"{look}_nom")


# ---------------------------------------------------------------------- the home
def _home(make):
    """The home, one's favourite games and the recent ones: six cards, whatever they hold. Arguments: tete the heading, compte its
    count, v what an empty list says, avant and apres the arrows, j how many others are connected; of each card, e its look and
    d its game."""
    w = make("jeux", "HANAMI, choisis ton jeu", 6)
    font, left = w.font, 29
    w.banner("accueil", "HANAMI", "titre_fleur", "Choisis ton jeu")
    _tabs(w, 0)
    # the heading, its thread, how many games
    y, right = w.rect((0, 1))[1] + 4, 168

    w.choice("h.tete.@tete", left, {key: w.part(left, lambda s: s.text(text, left, y, alphabet="titre")) for key, text in HEADS.items()})
    counts = {"jeux": (f"{len(GAMES)} jeux", right)}
    most = range(2, max(map(len, LISTS.values())) + 1)
    counts |= {f"{n}sur{m}": (f"{n}/{m}", 130) for m in most for n in range(1, m + 1)}

    def thread(text, count):
        """From the heading to where the count may start: a page is written further to the left than the number of games."""
        start = left + font.wide(text, "titre") + 5
        long = (130 if count == "jeux" else 108) - start
        return w.part(left, lambda s: s.put(f"fil_{long}", lambda: pieces.rule(long), start, y + 2))

    w.choice("h.fil.@tete.@compte", left, {(key, count): thread(text, count) for key, text in HEADS.items() for count in ("rien", *counts)})
    counted = lambda text, at: w.part(100, lambda s: s.text(text, at - font.wide(text), y))
    w.choice("h.compte.@compte", 100, {key: counted(*what) for key, what in counts.items()}, MAUVE)
    for key, column, name in (("avant", 7, "page précédente"), ("apres", 8, "page suivante")):
        x, top, *_ = w.rect((0, column))
        shown = font.picture(f"plaque_fleche_{int(key == 'apres')}", lambda: pieces.arrow(key == "apres"), top)
        w.choice(f"h.{key}.@{key}", x, {n: shown for n in LISTED})
        w.place(key, (0, column), tip("#ffd9ea", name), [ask(arg(key))], when=[says(key, 0, "DIFFERENT_STRING")])
    # the cards
    names = {g["id"]: name_on_card(font, g) for g in GAMES}
    for k, (row, column) in enumerate(PLACES, 1):
        x, y, *_ = w.rect((row, column))
        w.looks((row, column, 4, 1), f"e{k}", LOOK)
        w.choice(f"h.nom{row}.@d{k}", x + 18, {i: w.part(0, lambda s: _named(s, font, 0, y, name)) for i, name in names.items()})
        _squares(w, k, (row, column), range(CALM, GATHERS + 1), (row, column + 1, 3, 1))
    x, y, *_ = w.rect((2, 1))
    empty = lambda lines: lambda s: [s.centred(line, x, 8 * SLOT - 2, y + 2 + 11 * j) for j, line in enumerate(lines)]
    w.choice("h.vide.@v", x, {key: w.part(x, empty(lines)) for key, lines in NOTHING.items()}, MAUVE)
    # one's own games, then chance
    told = ["<gray>La touche F, sur un jeu, l'ajoute ou le retire", *OPEN]
    w.button("favoris", (4, 1, 4, 1), "favoris", "Favoris", tip("#ffd65c", "favoris", told), [ask(LISTS["favoris"][0])])
    w.button("recents", (4, 5, 4, 1), "recents", "Récents", tip("#be86ff", "récents", ["<gray>Tes derniers jeux", *OPEN]), [ask(LISTS["recents"][0])])
    chance = tip("#ff9ecf", "jeu aléatoire", ["<gray>Un jeu libre, à ton nombre de joueurs"]), [ask(CHANCE)]

    def last(others):
        def draw(s):
            at = (5, 1, 6 if others else 8, 1)
            x, y, long, h = s.rect(at)
            s.put(f"rose_{long}x{h}", lambda: pieces.rose(long, h), x, y)
            s.label(at, "de", "Jeu aléatoire", alphabet="titre", gap=5)
            if others:
                s.board((5, 7, 2, 1))
                s.label((5, 7, 2, 1), "gens_1", str(others), gap=3)

        return w.part(w.rect((5, 1))[0], draw)

    w.choice("h.bas.@j", w.rect((5, 1))[0], {n: last(n) for n in range(MOST_TOLD + 1)})
    w.place("hasard", (5, 1, 6, 1), *chance, either="bas")
    w.place("hasard_bout", (5, 7, 2, 1), *chance, when=[says("j", 0)], either="bas")
    others = tip("#7eb8ff", "joueurs connectés", [f"<gray>Avec toi : <white>{arg('j')}", "", "<green>Rejoins-les, ou invite-les"])
    w.place("joueurs", (5, 7, 2, 1), others, [ask(PLAYERS)], when=[says("j", 0, "DIFFERENT_STRING")], either="bas")
    return w.content()


# ---------------------------------------------------------------------- the families
def _family(make, sheet, lore):
    """A page of a family. lore(g): the rules and the facts that every window tells of a game."""
    order, family, number, count, games = sheet
    name, _, colour = FAMILIES[family]
    w = make(f"page_{family}_{number}", name, 6)
    font = w.font
    w.banner(banner_of(f"categorie_{family}", "accueil"), "HANAMI", "titre_fleur", name)
    _tabs(w, 1 + tabbed().index(family))
    w.heading(0, name, f"{number}/{count}" if count > 1 else _how_many(family), left=1, end=6)
    there = tip(colour, name, ["<gray>Un quartier du hub", "", "<green>Clique pour y aller"])
    w.button("quartier", (0, 6, 3, 1), "boussole", "Y aller", there, [CLOSE, command(quartiers.ORDER(family))])
    for k, g in enumerate(games):
        n = NUMBER[g["id"]]
        row, column = 1 + k // 2, (1, 5)[k % 2]
        x, y, *_ = w.rect((row, column))
        w.looks((row, column, 4, 1), f"e{n}", {0: "calme", 1: "attend", 2: "joue"})
        _named(w, font, x + 18, y, name_on_card(font, g))
        small = font.picture("etoile_coin", lambda: pieces.relief("etoile", 1).resize((16, 16), 0), y - 1)
        w.choice(f"h.aime{row}.@f{n}", x + 64, {1: small})
        act = gestures(
            [CLOSE, ask(click(PLAY, GAME, n))],
            [CLOSE, ask(click(WATCH, GAME, n))],
            [ask(click(LOVE, GAME, n))],
            [ask(click(PRESENT, GAME, n))],  # its window takes the place of this one: the mouse does not move
        )
        title = tip(g["hexa"], g["name"])["name"]
        plays = "jouer avec qui attend" if g in DUELS or g in MAPPED else "jouer tout de suite"
        for state, now in enumerate(
            (
                "<gray>Personne pour l'instant",
                f"<#8fe08f>● En attente : <white>{arg(f'n{n}')}",
                f"<#ffd65c>● En jeu : <white>{arg(f'n{n}')}",
            )
        ):
            for star in (0, 1):  # the whole card says the same
                hints = [TO_SEE, AT_ONCE + plays, TO_WATCH + "regarder", TO_LOVE + ("retirer des favoris" if star else "ajouter aux favoris")]
                text = [*lore(g), now, "", *hints]
                item = {
                    "material": g["icon"].upper(),
                    "amount": arg(f"n{n}") if state else 1,
                    "name": title,
                    "flags": FLAGS,
                    "lore": text,
                    "model-id": pieces.MARK,
                }
                when = [says(f"e{n}", state), says(f"f{n}", star)]
                w.place(g["id"], (row, column), item, act, when=when, state=f"{state}_{star}")
                w.place(g["id"], (row, column + 1, 3, 1), pieces.unseen(title, text), act, when=when, state=f"{state}_nom_{star}")
    free = 4 - -(-len(games) // 2)  # rows without a card
    if free:
        x, y, long, high = w.rect((5 - free, 1, 8, free))
        told = ["Maj + clic gauche : jouer", "Touche F : ajouter aux favoris"][: 2 * (free > 1)]
        w.drawn(shared("fleurs"), x, y, long, high - 11 * len(told))
        for j, line in enumerate(told):
            w.centred(line, x, long, y + high - 11 * (len(told) - j) - 2, MAUVE)
    w.button("retour", (5, 1, 3, 1), "retour", "Retour", *back(act=[ask(BEFORE)]))
    chance = tip("#ff9ecf", "jeu aléatoire", ["<gray>Un jeu libre, à ton nombre de joueurs"]), [ask(CHANCE)]
    if count == 1:
        w.pink("hasard", (5, 4, 5, 1), "de", "Au hasard", *chance)
        return w.content()
    for key, column, there, to, title in (
        ("precedent", 4, number > 1, order - 1, "page précédente"),
        ("suivant", 5, number < count, order + 1, "page suivante"),
    ):
        if there:
            w.arrow(key, (5, column), key == "suivant", tip("#ffd9ea", title, [f"<gray>{number} sur {count}"]), [ask(to)])
    w.button("hasard", (5, 6, 3, 1), "de", "Hasard", *chance)
    return w.content()


# ---------------------------------------------------------------------- who is connected
def _players(make):
    """Arguments of each place: e what they do, t their name, and what the tooltip says."""
    w = make("joueurs", "Joueurs connectés", 5)
    w.banner(banner_of("joueurs", "accueil"), "JOUEURS", "titre_tete", "Rejoins-les !")
    w.heading(0, "Connectés avec toi")
    w.cells(SEATS_AT)
    for k, (row, column) in enumerate(SEATS_AT[:SEATS], 1):
        look = lambda name: w.font.picture(f"case_{name}", lambda: pieces.cell(name), 17 + SLOT * row)
        w.choice(f"h.place{row}.@e{k}", 7 + SLOT * column, {IN_GAME: look("porte"), IN_LOBBY: look("libre")})
        _squares(w, k, (row, column), (IN_GAME, IN_LOBBY))
    w.foot(back(), home())
    return w.content()


# ---------------------------------------------------------------------- a game drawn by chance
def _chance(make):
    """Arguments: d the game, y for whom, and what the tooltip says."""
    w = make("hasard", "Le hasard propose", 4)
    font = w.font
    w.banner(banner_of("hasard", "recompenses"), "AU HASARD", "titre_de", "Et pourquoi pas ?")
    x, y, long, h = w.panel((0, 0, 9, 2))
    icons, names = {}, {}
    for g in GAMES:
        name, draw = icon_of(g)
        im = draw()
        letters, far = font.picture(name, lambda: im, y + (h - im.height // 2) // 2)
        gap = (28 - im.width // 2) // 2
        icons[g["id"]] = font.move(gap) + letters, gap + far
        names[g["id"]] = w.part(0, lambda s: s.text(g["name"], 0, y + 3, alphabet="titre"))
        w.fits(g["name"], long - 34, "titre")
    w.choice("h.tire_image.@d", x + 2, icons)
    w.choice("h.tire_nom.@d", x + 33, names)
    w.choice("h.tire_gens.@d", x + 33, {g["id"]: font.written(people(g).replace("\u00a0", " "), y + 14) for g in GAMES}, GOLD)
    title = f"<{arg('c')}><b>{arg('t')}</b>"
    about = [f"<gray>{arg(key)}" for key in "zw"] + ["", f"<#ff9ecf>◆ <gray>{arg('x')}", f"<#ff9ecf>◆ <gray>{arg('y')}"]
    w.place("jeu", (0, 0, 9, 2), pieces.unseen(title, about))
    w.pink("jouer", (2, 0, 5, 1), "jouer", "Jouer", pieces.unseen(title, [*about, "", "<green>Clique pour jouer"]), [CLOSE, ask(f"{PLAY}{arg('o')}")])
    w.button("autre", (2, 5, 4, 1), "de", "Un autre", tip("#ffd65c", "un autre", ["<gray>Le hasard propose encore"]), [ask(CHANCE)], "calme")
    w.foot(back(), home())
    w.typed(arg("y"), x + 33, y + 23, MAUVE)
    return w.content()


def windows(make, lore):
    """name -> content. make(name, title without the pack, rows): a new window; lore(g): what every window tells of a game."""
    out = {"jeux": _home(make)}
    for sheet in sheets():
        out[f"page_{sheet[1]}_{sheet[2]}"] = _family(make, sheet, lore)
    return out | {"joueurs": _players(make), "hasard": _chance(make)}


__all__ = ["ARENA", "GREEN", "PINK", "SNOW", "back", "home", "love", "windows"]
