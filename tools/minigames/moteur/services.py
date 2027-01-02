"""What the games share around a game: rooms, maps, places, replay, groups, titles, profiles."""

from types import SimpleNamespace

from jeux.liste import ALL, GAMES
from lobby import catalogue, fondateur, groupes, profil, quartiers, titres
from moteur import cartes, places, records, rejouer, salles, veille
from moteur.arenes import (
    ALONE,
    BASE_OF,
    CHOICES,
    DUELS,
    FEW,
    HALLS,
    LATE_JOIN,
    MAPPED,
    MOST,
    NUMBER,
    OPENED,
    OWN,
    PLAYED_ON,
    RACES,
)
from moteur.commun import DIM, GR, LOBBY, NS, SC, SNBT, J, W, leave
from moteur.regles import offer
from moteur.soiree import placed
from moteur.sortie import flown
from rendu.barres import NAMED
from rendu.hud import pill, seg

ENTER = lambda g: (
    f"carte/{BASE_OF(g)}/va_{g['id']}"
    if g in CHOICES or BASE_OF(g) in {c["id"] for c in CHOICES}
    else f"salon/{BASE_OF(g)}/va_{g['id']}"
    if g in DUELS
    else f"places/{g['id']}/va"
    if g in FEW
    else "rejouer/entre"
)


def follow(site, g):
    """How a member of a group enters the arena of their leader: an order, and the one that makes a team."""
    fn = site.fn
    i, base = g["id"], BASE_OF(g)
    if g in DUELS:
        return f"function {NS}:salon/{base}/suit_{i}", f"function {NS}:salon/{base}/ensemble_{i}"
    if g in MAPPED or base in {o["id"] for o in MAPPED}:
        return f"function {NS}:carte/{base}/va_{i}", None
    if "most" in g:
        return f"function {NS}:places/{i}/va", None
    watch = {
        "text": "[Regarder]",
        "color": "#ff9ecf",
        "bold": True,
        "click_event": {"action": "run_command", "command": f"{g['arena'].lower()} spectate"},
        "hover_event": {"action": "show_text", "value": "Suivre la partie du groupe"},
    }
    late = {"text": "La partie a déjà commencé.  ", "color": GR}
    W(
        fn / f"groupe/entre_{i}.mcfunction",
        (
            ""
            if g in LATE_JOIN
            else f"execute if score #{i}_p mj_n matches 2..3 run return run tellraw @s {SNBT(['', late, watch])}\n"
        )
        + f"{veille.enter(NS, i)}\n",
    )
    return f"function {NS}:groupe/entre_{i}", None


# What tells an arena from the others of its game
SPOT = lambda g: (
    f"salle {HALLS(next(o for o in GAMES if o['id'] == BASE_OF(g))).index(g) + 1}" if g in DUELS else g["map"]
)


def services(site):
    """Their order is that of their lines in the data pack."""
    charge, fn, pack, sec, tick = site.charge, site.fn, site.pack, site.sec, site.tick
    site.lobby = SimpleNamespace(
        W=W,
        fn=fn,
        NS=NS,
        SNBT=SNBT,
        nowhere=LOBBY,
        where=lambda g: NUMBER[g["id"]],
        bar_of=lambda g, mode: NAMED(g, pill("epees", seg(mode, "white"))),
        leave=leave,
    )
    lines = places.shared(site.lobby, [(NUMBER[g["id"]], g["id"]) for g in FEW])
    sec += lines["second"]
    charge += lines["load"]
    again = rejouer.write(
        site.lobby,
        [
            SimpleNamespace(
                number=NUMBER[g["id"]],
                id=g["id"],
                late=g in LATE_JOIN,
                enter=ENTER(g),
                count=f"salon/{BASE_OF(g)}/compte" if g in DUELS else None,
                open=f"{g['id']}/ouvert" if g in DUELS else None,
                timed=g in OWN,
                race=g in RACES,
            )
            for g in ALL
        ],
    )
    lines = cartes.shared(
        site.lobby,
        [
            order
            for g in CHOICES
            for order in cartes.maps(g, HALLS(g), site.lobby, number=NUMBER[g["id"]], race=g in RACES, on_page=catalogue.PER_CHOICE)
        ]
        + [places.limit(g, site.lobby, MOST(g)) for g in FEW]
        + [(NUMBER[g["id"]], veille.enter(NS, g["id"])) for g in ALONE]
        + again["orders"],
    )
    tick += ["# Maps", *lines["tick"], "# Play again", *again["tick"]]
    sec += lines["second"] + again["second"]
    charge += lines["load"] + again["load"]
    for g in OPENED:
        salles.rooms(g, HALLS(g), site.lobby, number=NUMBER[g["id"]], teams=len(g["bases"]))
    lines = salles.shared(site.lobby, [(NUMBER[g["id"]], g["id"]) for g in OPENED])
    tick += ["# Rooms", *lines["tick"]]
    sec += lines["second"]
    charge += lines["load"]
    lines = veille.write(
        site.lobby, DIM, [(NUMBER[g["id"]], g["id"], PLAYED_ON[g["id"]], flown(g)) for g in ALL], site.MAP
    )
    tick += ["# Sleeping arenas", *lines["tick"]]
    site.sleep = lines["load"]
    charge += records.write(site.lobby, [g["id"] for g in RACES])
    assert all(
        BASE_OF(g) in {o["id"] for o in MAPPED} for g in RACES
    )  # the choice of a map tells the records
    lines = groupes.write(site.lobby, [(NUMBER[g["id"]], g["id"], *follow(site, g)) for g in ALL])
    W(
        pack / f"data/{NS}/loot_table/tete.json",  # the head of a player holds their name
        J(
            {
                "pools": [
                    {
                        "rolls": 1,
                        "entries": [
                            {
                                "type": "minecraft:item",
                                "name": "minecraft:player_head",
                                "functions": [{"function": "minecraft:fill_player_head", "entity": "this"}],
                            }
                        ],
                    }
                ]
            }
        ),
    )
    tick += ["# Groups", *lines["tick"]]
    sec += lines["second"]
    charge += lines["load"]
    lines = titres.write(
        site.lobby,
        *([NUMBER[g["id"]] for g in ALL if g.get("peaceful") or g not in who] for who in (OWN, ALL)),
    )
    sec += lines["second"]
    charge += lines["load"]
    site.lobby.small = SC
    lines = fondateur.write(
        site.lobby,
        [
            SimpleNamespace(
                number=NUMBER[g["id"]],
                id=g["id"],
                base=BASE_OF(g),
                name=next(o["name"] for o in GAMES if o["id"] == BASE_OF(g)),
                place=SPOT(g),
                icon=next(o["icon"] for o in GAMES if o["id"] == BASE_OF(g)),
                enter=follow(site, g)[0],
                timed=g in OWN,
            )
            for g in ALL
        ],
    )
    tick += ["# The founder", *lines["tick"]]
    sec += lines["second"]
    charge += lines["load"]
    site.lobby.data = lambda path, content: W(pack / f"data/{NS}/{path}", J(content))
    site.profiles = [
        SimpleNamespace(
            id=g["id"],
            name=g["name"],
            icon=g["icon"],
            hexa=g["hexa"],
            races=[(o["map"], o.get("best", "mj_record")) for o in HALLS(g)] if g in RACES else [],
            record=g.get("record"),
            family=g["family"],
            sheet=g,
        )
        for g in GAMES
    ]
    site.played = {
        g["id"]: SimpleNamespace(
            number=NUMBER[g["id"]],
            id=g["id"],
            base=BASE_OF(g),
            placed=placed(g),
            race=g in RACES,
            together=g.get("together"),
            sheet=g,
            offers=offer(g, "profile"),
        )
        for g in ALL
    }
    lines = profil.write(site.lobby, list(site.played.values()), site.profiles)
    tick += ["# Quarters of the lobby", *quartiers.TICK(NS)]
    sec += quartiers.SECOND
    charge += quartiers.LOAD
    tick += ["# Profiles", *lines["tick"]]
    sec += lines["second"]
    charge += lines["load"]
    lines = catalogue.write(site.lobby, lambda g: follow(site, g)[0])
    tick += ["# The menus", *lines["tick"]]
    sec += lines["second"]
    charge += lines["load"]
