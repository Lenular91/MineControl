"""The rules of each game, in ``jeux/<game>/regles.py``. What such a module may offer, all of it optional but the first:

``rules(g, kit)``        writes its functions; returns what to run at each « tick » and « second » and at « load », and if
                         need be its « windows » and « commands ». A race is led by ``outils/regles/course.py`` instead,
                         and a game of BattleArena offers ``simple(site, g)``.
``second_line(g, kit)``  the second line of the screen (rendu/barres.py); ``pills(kit, i)`` for the fights between teams.
``profile(g, kit)``      what the profile of a player counts (lobby/profil.py).
``decor(g, kit)``        what stands on the map besides its blocks (lobby/panneaux.py).
``canvases(g)``          its giant canvases, with ``TYPING``: who may type, and what reads it (outils/regles/toile.py).
``shared(kit)``          what does not depend on the arena, for a fight or a race that is led.
"""

from types import SimpleNamespace

from jeux.cles import found
from jeux.liste import GAMES
from moteur.arenes import BASE_OF, DUELS, GUN, LATE_JOIN, NUMBER
from moteur.atelier import FULL, commands
from moteur.commun import BED, DIM, NS, OUT, SC, SNBT, J, W, bar, leave
from moteur.pose import relative
from outils.regles import duels, metal, sculpture, toile

RULES = {name: found(f"jeux.{name}.regles") for name in (g["id"] for g in GAMES)}  # the module of each game


def offer(g, name):
    """What the rules of a game offer under this name, or None."""
    return getattr(RULES[BASE_OF(g)], name, None)


def simples(site):
    """What the games that BattleArena leads add to its rules."""
    for g in GAMES:
        if offer(g, "simple"):
            offer(g, "simple")(site, g)


def regles(site):
    """The rules of each game, then the canvases of those that draw."""
    arena_tick, charge, fn, own_sec, pack, tick = (
        site.arena_tick,
        site.charge,
        site.fn,
        site.own_sec,
        site.pack,
        site.tick,
    )
    for g in LATE_JOIN:
        lines = RULES[BASE_OF(g)].rules(
            g,
            SimpleNamespace(
                W=W,
                MAP=site.MAP,
                fn=fn,
                data=lambda path, content: W(pack / f"data/{NS}/{path}", J(content)),
                structure=site.structure,
                NS=NS,
                SC=SC,
                SNBT=SNBT,
                FULL=FULL,
                bar=bar,
                leave=leave,
                number=NUMBER[g["id"]],
                map=site.blocks[g["id"]],
                commands=commands,
                relative=relative,
                exit=BED,
            ),
        )
        arena_tick[g["id"]] += lines["tick"]
        own_sec[g["id"]] = lines["second"]
        site.windows[g["id"]] = lines.get("windows")
        site.orders[g["id"]] = lines.get("commands", {})
        charge += lines["load"]
    # The canvases of the drawing games, and what their players type. After the rules, which read the button first.
    tools = SimpleNamespace(
        W=W, fn=fn, data=lambda path, content: W(pack / f"data/{NS}/{path}", J(content)), NS=NS, SNBT=SNBT
    )
    painted = [g for g in GAMES if offer(g, "canvases")]
    lines = toile.write(tools, {n: one for g in painted for n, one in offer(g, "canvases")(g).items()})
    tick += ["# Canvases", *lines["tick"]]
    charge += lines["load"]
    charge += toile.spoken(
        tools, [(who, f"{NS}:{reads}") for who, reads in (offer(g, "TYPING") for g in painted)]
    )
    charge += sculpture.LOAD


def combats(site):
    """What the games with fights share, and the two checks that protect their maps."""
    charge, fn, pack, tick = site.charge, site.fn, site.pack, site.tick
    # What the duels share. Their maps never use a block that players place: they could be broken with it.
    drawn = {b.split("[")[0] for g in DUELS for b in site.blocks[g["id"]].values()}
    assert not drawn & set(duels.PLACED), sorted(drawn & set(duels.PLACED))
    tools = SimpleNamespace(
        W=W, fn=fn, data=lambda path, content: W(pack / f"data/{NS}/{path}", J(content)), NS=NS, SNBT=SNBT
    )
    # the balls of fire of the Gun Game spare its map too; what players place elsewhere must still break
    spared = {b.split("[")[0] for g in GUN for b in site.blocks[g["id"]].values()}
    assert not spared & set(duels.PLACED), sorted(spared & set(duels.PLACED))
    lines = duels.shared(tools, drawn | spared)
    for g in DUELS:
        if "of" not in g and offer(g, "shared"):
            offer(g, "shared")(tools)
    metal.shared(tools)
    tick += ["# Duels", *lines["tick"]]
    site.duel_sec = [
        *lines["second"],
        f"execute in {DIM} as @e[type=item,distance=0..] if items entity @s contents {OUT} run kill @s",
    ]
    charge += lines["load"]
