"""The menus of the compass, with real clicks: what each window shows, and where each click leads (ADR 0107).

    python tools/robots/menus.py --data <test profile> --server <id> [--attach] [--what joins,random]

Each scenario only knows what a player sees: the words of a window, the place of its squares, the messages of the chat.
"""

import argparse
import re
import sys
import time
import traceback

from lab import Arena, Lab  # first: it says where the other modules are

from campaign import arguments, open_lab
from jeux.liste import FAMILIES, GAMES
from lobby import catalogue, guides
from moteur import salles
from moteur.arenes import HALLS, MOST, NUMBER, SHOWN
from outils.dessin.bruit import G
from player import Robot
from rendu import feuilles, tableaux

DROP_F = (40, 2)  # a click with the key F: button, mode
SMALL = str.maketrans("ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡʏᴢ", "abcdefghijklmnopqrstuvwyz")
TABS = {family: 9 * k for k, family in enumerate(catalogue.tabbed(), 1)}
CARDS = [9 * row + column for row, column in tableaux.CARDS]  # of the home
LIKED, LAST, PEOPLE = 9 * 4 + 1, 9 * 4 + 5, 9 * 5 + 7  # its buttons: favourite games, recent ones, the players
BACK, CHANCE = (9 * at[0] + at[1] for at in (feuilles.BACK[0], feuilles.CHANCE[0]))
# The home says what it shows with the names of pictures (tableaux.home)
NEW, NOW, LIKES, RECENT = (f"h.tete.{name}" for name in ("decouvre", "moment", "favoris", "recents"))


class Menu:
    """A robot with its compass open."""

    def __init__(self, lab: Lab, robot: Robot | None = None):
        self.lab, self.robot = lab, robot or lab.robot()

    def _after(self, act, seconds: float = 3) -> str:
        before = self.robot.window[0] if self.robot.window else None
        act()
        self.robot.wait(lambda: self.robot.window and self.robot.window[0] != before and self.robot.window[3], seconds)
        time.sleep(0.15)
        return self.text()

    def open(self) -> str:
        self.robot.window = None
        return self._after(lambda: self.robot.command("jeux"))

    def click(self, slot: int, button: int = 0, mode: int = 0, seconds: float = 3) -> str:
        return self._after(lambda: self.robot.click(slot, button, mode), seconds)

    def press(self, slot: int, button: int = 0) -> None:
        """A click that leads out of the window."""
        self.robot.click(slot, button)
        time.sleep(0.6)

    def text(self) -> str:
        """What can be read in the window, its title first."""
        if not self.robot.window:
            return ""
        body = self.robot.window[3].decode("utf-8", "replace").replace("\u00a0", " ")
        return f"{self.robot.window[1]} {body}".translate(SMALL)

    def heard(self, words: str, seconds: float = 3) -> bool:
        return self.robot.wait(lambda: words in str(self.robot.events[-60:]).replace("\\xa0", " "), seconds)

    def at(self) -> int:
        return self.lab.where(self.robot)


def page(lab: Lab, family: str, game: str) -> int:
    """The square of a game on the first page of its family."""
    games = [g["id"] for g in GAMES if g["family"] == family]
    row, column = feuilles.card(games.index(game))
    return 9 * row + column


def newcomer(lab: Lab) -> None:
    """Somebody new: a whole page of games to begin with, those that they can play alone first; empty lists say so."""
    one = Menu(lab)
    seen = one.open()
    assert NEW in seen and "Jump" in seen and "h.nom1.jump" in seen, seen[:300]
    assert "h.nom3.rien" not in seen, "a card is empty"
    assert "Loup-garou" not in seen, "six players are needed"
    assert "retour" not in seen, "the home is where one comes back to"
    assert "h.vide.favoris" in one.click(LIKED)
    assert "h.vide.recents" in one.click(LAST)


def tabs(lab: Lab) -> None:
    """Every family has its tab and all its games; back, and the compass that always opens the home."""
    one = Menu(lab)
    one.open()
    for family, slot in TABS.items():
        seen = one.click(slot)
        for g in GAMES:
            if g["family"] == family:
                assert g["name"].lower() in seen.lower(), (family, g["name"])
        for other in TABS.values():
            assert other % 9 == 0
    *_, before, last = TABS
    assert NEW in one.open(), "the compass opens the home"
    one.click(TABS[before])
    one.click(TABS[last])
    assert FAMILIES[before][0].lower() in one.click(BACK).lower(), "back to the last page"
    assert NEW in one.click(0), "the home has its tab"


def favourites(lab: Lab) -> None:
    """The key F and the star; kept after a disconnection; of one player only; eighteen at most, on three pages."""
    one, other = Menu(lab), Menu(lab)
    one.open()
    one.click(TABS["last"])
    seen = one.click(page(lab, "last", "spleef"), *DROP_F)
    assert "retirer des favoris" in seen
    one.open()
    seen = one.click(LIKED)
    assert LIKES in seen and "h.nom1.spleef" in seen and NEW not in seen, seen[:200]
    assert "TNT" not in seen and seen.count(".rien") >= 5, "a square of the window before stays"
    name = one.robot.name
    one.robot.leave()
    time.sleep(1)
    one = Menu(lab, lab.robot(name))
    one.open()
    assert "Spleef" in one.click(LIKED), "forgotten after a disconnection"
    other.open()
    assert "h.vide.favoris" in other.click(LIKED), "seen by somebody else"
    # its star, in the window at its gate
    lab(f"execute as {name} at {name} run function minijeux:menu/porte {{i:\"spleef\",n:{NUMBER['spleef']}}}")
    one.robot.wait(lambda: "Dans tes favoris" in one.text(), 2)
    assert "Dans tes favoris" in one.text(), one.text()[:200]
    assert "Pas dans tes favoris" in one.click(9 * 5 + 4), "the star takes it away"
    assert "Dans tes favoris" in one.click(9 * 5 + 4), "and gives it back"
    for g in GAMES[2 : 2 + catalogue.FAVOURITES]:
        one.robot.command(f"trigger mj_menu set {catalogue.click(catalogue.LOVE, catalogue.GAME, NUMBER[g['id']])}")
        time.sleep(1.1)
    assert one.heard("retires-en un"), "no more than that"
    one.open()
    liked, size = GAMES[1 : 1 + catalogue.FAVOURITES], len(CARDS)
    seen = one.click(LIKED)
    for n in range(3):
        assert f"{n + 1}sur3" in seen, seen[:200]
        for g in liked[size * n : size * (n + 1)]:
            assert g["name"] in seen, (n, g["name"])
        seen = one.click(8) if n < 2 else one.click(7)
    assert "2sur3" in seen, "the page before"


def numbers(lab: Lab) -> None:
    """What somebody likes stays theirs after a game that numbers its players, as Hide and Seek does."""
    one, other = Menu(lab), Menu(lab)
    one.robot.command(f"trigger mj_menu set {catalogue.click(catalogue.LOVE, catalogue.GAME, NUMBER['spleef'])}")
    other.robot.command(f"trigger mj_menu set {catalogue.click(catalogue.LOVE, catalogue.GAME, NUMBER['jump'])}")
    time.sleep(1.1)
    was = [lab.score(m.robot.name, "mj_num") for m in (one, other)]
    arena, crew = Arena(lab, "hide_seek"), [other.robot, one.robot]
    arena.enter(crew)
    arena.begin(crew)
    time.sleep(1)
    for robot in crew:
        robot.command("hub")
    lab.until(lambda: one.at() == other.at() == 0, 30, "back in the lobby")
    time.sleep(1)
    assert [lab.score(m.robot.name, "mj_num") for m in (one, other)] == was and was[0] != was[1]
    for menu, mine, theirs in ((one, "Spleef", "Jump"), (other, "Jump", "Spleef")):
        menu.open()
        seen = menu.click(LIKED)
        assert LIKES in seen and mine in seen and theirs not in seen, (mine, seen[:200])
    lab.until(lambda: arena.phase == 0, 60, "the map does not open again", 1)


def waiting(lab: Lab) -> None:
    """A game where somebody waits comes first, and a click leads there; a game under way is only watched."""
    first, second, third = (Menu(lab) for _ in range(3))
    arena = Arena(lab, "spleef")
    arena.enter([first.robot])
    time.sleep(1.2)
    seen = second.open()
    assert NOW in seen and "h.carte1.2" in seen and "Il manque 1 joueur" in seen, seen[:300]
    second.press(CARDS[0])
    lab.until(lambda: arena.here(second.robot), 10, "the click does not lead to the arena")
    arena.begin([first.robot, second.robot])
    time.sleep(1.2)
    seen = third.open()
    assert "En jeu" in seen and "Clique pour regarder" in seen, seen[:300]
    third.press(CARDS[0] + 2)  # its name
    lab.until(lambda: arena.watches(third.robot), 10, "the click does not lead to the balcony")
    for one in (first, second, third):
        one.robot.command("hub")


def joins(lab: Lab) -> None:
    """A player is joined in their very arena, even when the same game is played in others."""
    here, there, me = (Menu(lab) for _ in range(3))
    halls = [Arena(lab, name) for name in ("rush", "rush_s2")]
    here.robot.command(f"trigger mj_mode set {10 * NUMBER['rush'] + 2}")  # 2v2: two places are left
    lab.until(lambda: here.at() > 0, 15, "the first room")
    there.robot.command(f"trigger mj_mode set {10 * NUMBER['rush'] + 3}")  # 3v3: another room
    lab.until(lambda: there.at() > 0, 15, "the second room")
    assert here.at() != there.at(), "two sizes, two rooms"
    time.sleep(1.2)
    seen = me.open()
    assert "joueurs connectés" in seen and "h.bas.2" in seen, seen[:300]
    seen = me.click(PEOPLE)
    assert here.robot.name in seen and there.robot.name in seen
    number = lab.score(there.robot.name, "mj_num")
    me.robot.command(f"trigger mj_menu set {catalogue.click(catalogue.PLAY, catalogue.PLAYER, number)}")
    lab.until(lambda: me.at() == there.at(), 12, "not in the room of the one who was clicked")
    me.robot.command("hub")
    lab.until(lambda: me.at() == 0, 10, "back in the lobby")
    time.sleep(1)
    # they come back to the lobby while the menu is open
    me.open()
    there.robot.command("hub")
    lab.until(lambda: there.at() == 0, 10, "back in the lobby")
    me.robot.command(f"trigger mj_menu set {catalogue.click(catalogue.PLAY, catalogue.PLAYER, number)}")
    assert me.heard("est revenu au hub") and me.at() == 0
    there.robot.leave()
    time.sleep(1)
    me.robot.command(f"trigger mj_menu set {catalogue.click(catalogue.PLAY, catalogue.PLAYER, number)}")
    assert me.heard("plus en ligne") and me.at() == 0
    here.robot.command("hub")
    lab.until(lambda: all(a.phase == 0 for a in halls), 40, "the rooms do not open again", 1)


def full(lab: Lab) -> None:
    """A room that is full, or too small for a whole group: one is told, and stays in the lobby."""
    one, two, me, friend = (Menu(lab) for _ in range(4))
    size = 10 * NUMBER["hikabrain"] + 1
    for robot in (one.robot, two.robot):
        robot.command(f"trigger mj_mode set {size}")
        lab.until(lambda: lab.where(robot) > 0, 15, "a room of 1v1")
        time.sleep(0.5)
    assert one.at() == two.at()
    number = lab.score(one.robot.name, "mj_num")
    join = f"trigger mj_menu set {catalogue.click(catalogue.PLAY, catalogue.PLAYER, number)}"
    me.robot.command(join)
    assert me.heard("est complète") and me.heard("Regarder") and me.at() == 0
    for robot in (one.robot, two.robot):
        robot.command("hub")
    lab.until(lambda: one.at() == two.at() == 0, 15, "back in the lobby")
    me.robot.command(f"party {friend.robot.name}")
    time.sleep(0.5)
    friend.robot.command("party accepter")
    time.sleep(1)
    one.robot.command(f"trigger mj_mode set {size}")
    lab.until(lambda: one.at() > 0, 25, "a room again")
    time.sleep(1)
    me.robot.command(join)
    assert me.heard("pour tout ton groupe") and me.at() == 0
    one.robot.command("hub")
    me.robot.command("party dissoudre")


def group_places(lab: Lab) -> None:
    """Twelve places, eleven taken: a group of two stays together in the lobby. With two left it takes both at once,
    even if somebody else clicks at the same moment."""
    order = f"trigger mj_carte set {NUMBER['imposteur']}"
    crowd = [Menu(lab) for _ in range(11)]
    me, friend, late = (Menu(lab) for _ in range(3))
    me.robot.command(f"party {friend.robot.name}")
    time.sleep(0.5)
    friend.robot.command("party accepter")
    arena = Arena(lab, "imposteur")
    for one in crowd:
        one.robot.command(order)
    lab.until(lambda: all(one.at() for one in crowd), 30, "eleven in the ship")
    me.robot.command(order)
    assert me.heard("pour tout ton groupe"), "the leader is not told"
    time.sleep(2)
    assert me.at() == friend.at() == 0, "the group was split"
    me.robot.command(f"trigger mj_menu set {catalogue.click(catalogue.PLAY, catalogue.GAME, NUMBER['imposteur'])}")
    time.sleep(2)
    assert me.at() == friend.at() == 0, "split by the menu"
    me.open()
    for _ in range(6):
        assert "L'Imposteur" not in me.click(CHANCE), "chance leads where the group has no place"
        me.open()
    crowd[0].robot.command("hub")
    lab.until(lambda: crowd[0].at() == 0, 10, "one back in the lobby")
    time.sleep(1)
    me.robot.command(order)
    late.robot.command(order)
    time.sleep(3)
    places = [one.at() for one in (me, friend, late)]
    here = NUMBER["imposteur"]
    assert places[0] == places[1], ("the group was split", places)
    assert sum(at == here for at in [*places, *(one.at() for one in crowd)]) <= 12, places
    for one in (*crowd, me, late):
        one.robot.command("hub")
    friend.robot.command("hub")
    lab.until(lambda: arena.phase == 0, 60, "the ship does not open again", 1)
    me.robot.command("party dissoudre")


def random(lab: Lab) -> None:
    """Chance only proposes what as many players can play now: alone, then for a group of three."""
    me, *friends = (Menu(lab) for _ in range(3))
    # every room and map of it: with one of them free, a game can still be proposed
    busy = lambda: {g["id"] for g in GAMES if all(Arena(lab, o["id"]).phase for o in HALLS(g))}

    def draw(many: int, times: int) -> set[str]:
        found = set()
        for _ in range(times):
            seen = me.click(CHANCE) if not found else me.click(9 * 2 + 5)
            (game,) = [g for g in GAMES if f" {g['name']} " in re.sub(r"[^\w' -]", " ", seen)][:1] or [None]
            assert game, seen[:200]
            assert SHOWN(game) <= many <= MOST(game), (game["id"], many)
            found.add(game["id"])
        return found

    others = busy()
    me.open()
    alone = draw(1, 8)
    assert len(alone) > 2, alone
    for friend in friends:
        me.robot.command(f"party {friend.robot.name}")
        time.sleep(0.4)
        friend.robot.command("party accepter")
        time.sleep(0.4)
    me.open()
    assert "Pour ton groupe de 3" in me.click(CHANCE)
    me.open()
    together = draw(3, 12)
    assert any(SHOWN(g) > 1 for g in GAMES if g["id"] in together), together
    assert not (alone | together) & others & busy()
    me.robot.command("party dissoudre")


def recent(lab: Lab) -> None:
    """The last games come first, and each one only once."""
    one, two = Menu(lab), Menu(lab)
    arena = Arena(lab, "tnt_run")
    arena.enter([one.robot, two.robot])
    arena.begin([one.robot, two.robot])
    time.sleep(1.5)
    for menu in (one, two):
        menu.robot.command("hub")
    lab.until(lambda: one.at() == two.at() == 0, 15, "back in the lobby")
    time.sleep(1)
    one.open()
    seen = one.click(LAST)
    assert RECENT in seen and seen.count("h.nom1.tnt_run") == 1 and NEW not in seen, seen[:300]


def gate(lab: Lab) -> None:
    """The window of BedWars: who waits is seen on the board of their size, the star is the one that is clicked."""
    here, me = Menu(lab), Menu(lab)
    here.robot.command(f"trigger mj_mode set {10 * NUMBER['bedwars'] + 2}")
    lab.until(lambda: here.at() > 0, 15, "a room of 2v2v2v2")
    time.sleep(1)
    window = lambda: me._after(lambda: me.robot.command(f"trigger mj_mode set {10 * NUMBER['bedwars'] + salles.OPEN}"))
    seen = window()
    assert "h.attente0.1" in seen and "h.mode0.0" in seen and "h.etoile.0" in seen, seen[:600]
    assert "h.etoile.1" in me.click(9 * 5 + 4), "the star"
    me.press(6)  # the board of the duos
    lab.until(lambda: me.at() == here.at(), 12, "not in the room where somebody waits")
    for one in (here, me):
        one.robot.command("hub")
    lab.until(lambda: here.at() == me.at() == 0, 15, "back in the lobby")


def guided(lab: Lab) -> None:
    """A guide opens the page of its family and counts its players, its case opens the window of the game it shows."""
    me, other = Menu(lab), Menu(lab)
    one = lambda tag: f"@e[type=interaction,tag={tag},limit=1]"
    here = "execute in minecraft:overworld run "
    for family in catalogue.tabbed():
        x, z = guides.GUIDES[family][0][:2]
        lab(f"{here}tp {me.robot.name} {x + (2.2 if x < 0 else -2.2)} {G + 1} {z} 0 0")
        time.sleep(1)
        entity = lab.entity(me.robot, one(f"mj_guide_{family}"), here)
        assert entity, f"no guide for {family}"
        seen = me._after(lambda: me.robot.click_on(entity))
        assert FAMILIES[family][0].lower() in seen.lower(), seen[:200]
        me.robot.close()
    lab(f"{here}tp {me.robot.name} -7.5 {G + 1} -40 0 0")
    time.sleep(guides.TURNS + 2)
    shown = lab(f"{here}data get entity @e[type=text_display,tag=mj_vitrine_t_last,limit=1] text").translate(SMALL).lower()
    assert any(g["name"].lower() in shown for g in GAMES if g["family"] == "last"), shown
    entity = lab.entity(me.robot, one("mj_case_last"), here)
    seen = me._after(lambda: me.robot.click_on(entity))
    assert "regarder" in seen.lower() and "accueil" in seen.lower(), seen[:200]
    arena = Arena(lab, "spleef")
    arena.enter([other.robot])
    count = lambda: lab(f"{here}data get entity @e[type=text_display,tag=mj_guide_t_last,limit=1] text.extra[1].text")
    lab.until(lambda: lab.score("#gd_n_last", "mj_n") == 1, 6, "the guide does not count")
    lab.until(lambda: '"1"' in count(), 3, "the guide does not say how many they are")
    other.robot.command("hub")
    lab.until(lambda: lab.score("#gd_n_last", "mj_n") == 0, 8, "the guide still counts who left")


def forged(lab: Lab) -> None:
    """Whatever a client sends, nobody leaves the lobby by a door that the menus do not have, and nothing breaks."""
    me = Menu(lab)
    values = [-1, 0, 6, 10, 12, 13, 999, 1000, 1199, 1601, 19999, 20001, 29999, 5_000_000, 11_000_000, 11_000_999, 12_000_999, 13_000_999]
    values += [21_000_999, 31_000_999, 41_000_000, 51_000_001, 14_000_003, 15_000_999, 99_999_999, 2_147_483_647]
    for value in values:
        me.robot.command(f"trigger mj_menu set {value}")
        time.sleep(1.05)
        assert me.at() == 0, value
    assert me.open()


SCENARIOS = {f.__name__: f for f in (newcomer, tabs, favourites, numbers, waiting, joins, full, group_places, random, recent, gate, guided, forged)}


def main() -> int:
    parser = arguments(argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter))
    parser.add_argument("--what", default="", help="only these scenarios")
    args = parser.parse_args()
    lab, bad = open_lab(args), 0
    try:
        for name in [n for n in args.what.split(",") if n] or list(SCENARIOS):
            start = time.time()
            try:
                SCENARIOS[name](lab)
                print(f"ok  {name} {time.time() - start:.1f} s", flush=True)
            except Exception:  # noqa: BLE001
                bad += 1
                print(f"BAD {name}\n{traceback.format_exc(limit=-2)[-900:]}", flush=True)
            finally:
                for robot in lab.robots:
                    if robot.alive:
                        robot.command("hub")
                time.sleep(0.5)
                lab.dismiss()
        troubles = lab.troubles()
        print(f"{bad} with problems, {len(troubles)} errors in the log", *troubles[:10], sep="\n  ")
    finally:
        if not args.attach:
            lab.stop()
    return int(bool(bad or troubles))


if __name__ == "__main__":
    sys.exit(main())
