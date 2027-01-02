"""The menus of the compass, with real clicks: what each window shows, and where each click leads (ADR 0107).

    python tools/robots/menus.py --data <test profile> --server <id> [--attach] [--what joins,random]

Each scenario only knows what a player sees: the words of a window, the place of its squares, the messages of the chat.
"""

import argparse
import json
import re
import sys
import time
import traceback
import zipfile
from pathlib import Path
from types import SimpleNamespace

from lab import Arena, Lab  # first: it says where the other modules are

from campaign import arguments, open_lab
from jeux.liste import FAMILIES, GAMES
from lobby import catalogue, fondateur, guides, profil
from moteur import salles
from moteur.arenes import HALLS, MOST, NUMBER, SHOWN
from moteur.commun import DIM
from outils.dessin.bruit import G
from player import Robot

ROOT = Path(__file__).resolve().parents[2]
BUNDLE, PACKS = ROOT / "backend/src/minecontrol/assets/minigames.zip", ROOT / "resource-packs"
DROP_F, RIGHT, SHIFT = (40, 2), (1, 0), (0, 1)  # a click with the key F, with the right button, with Shift: button, mode
SMALL = str.maketrans("ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡʏᴢ", "abcdefghijklmnopqrstuvwyz")
TABS = {family: 9 * k for k, family in enumerate(catalogue.tabbed(), 1)}
CARDS = [9 * row + column for row, column in catalogue.PLACES]  # of the home
LIKED, LAST, PEOPLE = 9 * 4 + 1, 9 * 4 + 5, 9 * 5 + 7  # its buttons: favourite games, recent ones, the players
BACK, CHANCE = 9 * 5 + 1, 9 * 5 + 4  # of the page of a family
# The home says what it shows with the names of pictures (lobby/pages.py)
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

    def back(self) -> str:
        """The button « Retour », first of the last row, whatever the height of the window."""
        slots = self.robot.window[3]
        count = slots[0] if slots[0] < 128 else slots[0] - 128 + 128 * slots[1]
        return self.click(count - 36 - 9)

    def press(self, slot: int, button: int = 0) -> None:
        """A click that leads out of the window."""
        self.robot.click(slot, button)
        time.sleep(0.6)

    def leaves(self, slot: int, button: int = 0, mode: int = 0) -> None:
        """The same with another button, or with Shift."""
        self.robot.click(slot, button, mode)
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
    k = games.index(game)
    return 9 * (1 + k // 2) + (1, 5)[k % 2]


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
    assert f"h.{liked[size]['id']}." in one.click(CARDS[0]), "the window of a favourite game"
    assert "2sur3" in one.back(), "back to the page one came from"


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
    assert NOW in seen and re.search(r"h\.plaque\.4x1\.1\.[a-z0-9-]+\.2h", seen) and "Il manque 1 joueur" in seen, seen[:300]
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


def browse(lab: Lab) -> None:
    """The 25 games, one after the other, without playing: no map wakes up, no chunk is loaded, the server works as before."""
    me = Menu(lab)
    me.open()
    awake = lambda: (lab.score("#eveillees", "mj_n"), lab("data get storage minijeux:veille debout").rsplit(":", 1)[-1].strip())
    held = lambda: [re.sub(r"\s+", " ", lab(f"execute in {dim} run forceload query")) for dim in ("minecraft:overworld", DIM)]
    spent = lambda: [float(n) for n in re.findall(r"([\d.]+) ?ms", lab("tick query"))]
    lab.until(lambda: awake() == (0, "[]"), 90, "some maps are still awake", 1)
    before, calm, seen_awake = held(), spent(), set()
    for family, slot in TABS.items():
        at_home = me.click(slot)
        for g in [g for g in GAMES if g["family"] == family]:
            seen = me.click(page(lab, family, g["id"]))
            assert f"h.{g['id']}." in seen, (g["id"], seen[:300])
            seen_awake.add(awake())
            assert me.back()[:60] == at_home[:60], f"{g['id']}: not back to the page one came from"
    time.sleep(3)
    assert seen_awake | {awake()} == {(0, "[]")}, seen_awake
    assert held() == before, "chunks stay loaded"
    print(f"    tick before {calm}, after {spent()} ms; {before[1][:60]}")
    # at the gate, where one is about to play, the map does wake up
    gate = "@e[type=interaction,tag=mj_spleef,limit=1]"
    lab(f"execute at {gate} run tp {me.robot.name} ~ ~ ~2.5 180 0")
    time.sleep(1)
    me._after(lambda: me.robot.click_on(lab.entity(me.robot, gate, "execute in minecraft:overworld run ")))
    lab.until(lambda: "spleef" in awake()[1], 4, "the gate does not wake the map")


def shortcut(lab: Lab) -> None:
    """Shift: at once where nothing has to be chosen; to the only people who wait; else the window, and nobody chooses for the player."""
    me, other, more = (Menu(lab) for _ in range(3))

    def shift(game: str) -> str:
        me.open()
        me.click(TABS[next(g["family"] for g in GAMES if g["id"] == game)])
        return me.click(page(lab, next(g["family"] for g in GAMES if g["id"] == game), game), *SHIFT)

    def back(*menus: Menu) -> None:
        for one in menus:
            one.robot.command("hub")
        lab.until(lambda: not any(one.at() for one in menus), 15, "back in the lobby")
        time.sleep(1.2)

    shift("spleef")
    lab.until(lambda: me.at() == NUMBER["spleef"], 10, "a game with one map is played at once")
    time.sleep(1.2)
    other.open()
    other.click(TABS["last"])
    seen = other.click(page(lab, "last", "spleef"))
    assert "h.presse.1.1" in seen, ("the window does not say that somebody waits", seen[:400])
    other.press(5)  # « Jouer »
    lab.until(lambda: other.at() == me.at(), 10, "the button of the window")
    back(me, other)
    for game in ("hikabrain", "hide_seek"):
        assert f"h.{game}." in shift(game) and me.at() == 0, f"{game}: nobody waits, one chooses"
    other.robot.command(f"trigger mj_mode set {10 * NUMBER['rush'] + 2}")
    lab.until(lambda: other.at() > 0, 15, "a room of 2v2")
    time.sleep(1.2)
    shift("rush")
    lab.until(lambda: me.at() == other.at(), 12, "not with the only one who waits")
    back(me)
    more.robot.command(f"trigger mj_mode set {10 * NUMBER['rush'] + 3}")
    lab.until(lambda: more.at() > 0, 15, "a room of 3v3")
    time.sleep(1.2)
    assert "h.rush." in shift("rush") and me.at() == 0, "two rooms wait: one chooses"
    back(other, more)
    second = HALLS(next(g for g in GAMES if g["id"] == "hide_seek"))[1]["id"]
    other.robot.command(f"trigger mj_carte set {NUMBER[second]}")
    lab.until(lambda: other.at() == NUMBER[second], 20, "the second map")
    time.sleep(1.2)
    shift("hide_seek")
    lab.until(lambda: me.at() == NUMBER[second], 12, "not on the map where somebody waits")
    back(me)
    # a room too small for the whole group is not a place for it
    me.robot.command(f"party {more.robot.name}")
    time.sleep(0.5)
    more.robot.command("party accepter")
    back(other)
    other.robot.command(f"trigger mj_mode set {10 * NUMBER['hikabrain'] + 1}")
    lab.until(lambda: other.at() > 0, 15, "a room of 1v1")
    time.sleep(1.2)
    assert "h.hikabrain." in shift("hikabrain") and me.at() == more.at() == 0, "a group of two in a room with one place"
    me.robot.command("party dissoudre")
    back(other)


def watchers(lab: Lab) -> None:
    """A game under way is watched from its card, with the right button, and from its window."""
    one, two, me = (Menu(lab) for _ in range(3))
    arena = Arena(lab, "tnt_run")
    arena.enter([one.robot, two.robot])
    arena.begin([one.robot, two.robot])
    time.sleep(1.2)
    me.open()
    me.click(TABS["last"])
    me.leaves(page(lab, "last", "tnt_run"), *RIGHT)
    lab.until(lambda: arena.watches(me.robot), 10, "the right button does not lead to the balcony")
    me.robot.command("hub")
    lab.until(lambda: me.at() == 0, 10, "back in the lobby")
    time.sleep(1)
    me.open()
    me.click(TABS["last"])
    seen = me.click(page(lab, "last", "tnt_run"))
    if arena.phase == 2:  # somebody may have fallen already
        assert "h.presse.2." in seen, seen[:400]
        me.press(9 * 2 + 5)
        lab.until(lambda: arena.watches(me.robot), 10, "the button of the window does not lead to the balcony")
    for menu in (one, two, me):
        menu.robot.command("hub")


def founder(lab: Lab) -> None:
    """A player of the list is one click away from their own window; nobody is thrown out without a last question."""
    me, other = Menu(lab), Menu(lab)
    lab(f"scoreboard players set {me.robot.name} mj_titre 1")
    time.sleep(1.5)
    order = lambda value: me._after(lambda: me.robot.command(f"trigger mj_fond set {value}"))
    seen = order(fondateur.PLAYERS)
    assert other.robot.name in seen, seen[:300]
    for button in ((0, 0), RIGHT):
        seen = me.click(9, *button)
        assert "h.fondateur_joueur." in seen and other.robot.name in seen, seen[:300]
        assert "h.fondateur_joueurs." in me.back(), "back to the list"
    me.click(9)
    seen = me.click(9 + 5)
    assert "h.fondateur_expulse." in seen and other.robot.name in seen, seen[:300]
    assert "h.fondateur_joueurs." in me.click(9 + 5), "no: the list again"
    assert other.robot.alive
    me.click(9)
    me.press(9)  # to them
    time.sleep(1)
    assert me.at() == other.at() == 0
    order(fondateur.PLAYERS)
    me.click(9)
    me.click(9 + 5)
    me.press(9)
    lab.until(lambda: other.robot.name not in lab("list"), 5, "still there")
    lab(f"scoreboard players set {me.robot.name} mj_titre 0")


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
    assert "h.attente0.8.1" in seen and re.search(r"h\.plaque\.4x2\.0\.[a-z0-9-]+\.1h", seen) and "h.etoile5.0" in seen, seen[:600]
    assert "h.etoile5.1" in me.click(9 * 5 + 4), "the star"
    me.press(6)  # the board of the duos
    lab.until(lambda: me.at() == here.at(), 12, "not in the room where somebody waits")
    for one in (here, me):
        one.robot.command("hub")
    lab.until(lambda: here.at() == me.at() == 0, 15, "back in the lobby")


def keys(lab: Lab, seen: str) -> set[str]:
    """The pictures that a window asks for: all of them must be in the pack, else the player sees a hole."""
    pack = json.loads(zipfile.ZipFile(BUNDLE).read("manifest.json"))["properties"]["resource-pack"].rsplit("/", 1)[1]
    with zipfile.ZipFile(PACKS / pack) as files:
        known = json.loads(files.read("assets/minijeux/lang/en_us.json"))
    found, text = set(), re.split(r"(?=h\.[a-z_]+[0-9]*\.)", seen.replace("h.titre", " "))  # they follow each other, and « rush. » has one of these h too
    while text:
        key = text.pop(0)
        while text and key not in known and key.startswith("h.") and key + text[0] in known:
            key += text.pop(0)
        if key := re.match(r"h\.[a-z_]+[0-9]*\.[a-z0-9_.-]*", key):
            found.add(key[0])
    # a value without a picture draws nothing, as « locked » on what one has; a board, a name, a reward always have one
    always = ("h.plaque.", "h.nom", "h.recompense.", "h.etoile")
    parts = {key for one in known for key in (one.rsplit(".", 1)[0], one.rsplit(".", 2)[0])}
    meant = lambda key: not key.startswith(always) and key.count(".") > 1 and not parts.isdisjoint({key.rsplit(".", 1)[0], key.rsplit(".", 2)[0]})
    return {key for key in found if key not in known and not meant(key) and not key.endswith((".0", ".-1", ".rien"))}


def own(lab: Lab) -> None:
    """The profile, each of its pages, what one has and what one wears: by clicks, then back."""
    me = Menu(lab)
    name = me.robot.name
    lab(f"advancement grant {name} only minijeux:succes/premiere")
    lab(f"advancement grant {name} only minijeux:succes/habitue")
    lab(f"scoreboard players set {name} mj_pa_jump 57")  # the total is counted again at each opening
    seen = me._after(lambda: me.robot.command("profil"))
    assert "h.recul.2" in seen and "57" in seen and name.lower() in seen.lower(), seen[:400]
    doors = [family for _, family, page, _, _ in profil.stats([SimpleNamespace(id=g["id"], family=g["family"]) for g in GAMES]) if page == 1]
    for k, family in enumerate([*doors, "tous"], 9 - len(doors) - 1):
        seen = me.click(9 * 3 + k)
        for g in GAMES:
            if g["family"] == family and [o["id"] for o in GAMES if o["family"] == family].index(g["id"]) < 5:
                assert g["name"].translate(SMALL).lower() in seen.lower(), (family, g["name"])
        assert not keys(lab, seen), (family, keys(lab, seen))
        assert "h.profil.0" in me.click(9 * (4 if family == "tous" else 5)), "back to the profile"
    me.click(9 * 4)  # the achievements
    seen = me.click(9 + 2)  # the page of the first one
    assert "h.succes_oui.1.1" in seen and "h.avance3.0.57" in seen, seen[:500]
    me.press(9 * 1)  # its title
    seen = me._after(lambda: me.robot.command("trigger mj_prof set 901"))
    assert "h.succes_oui.1.2" in seen, "the title is not worn"
    assert not keys(lab, seen), keys(lab, seen)
    for _ in range(len(profil.success_pages()) - 1):
        seen = me.click(9 * 5 + 5)
        assert not keys(lab, seen), keys(lab, seen)
    seen = me._after(lambda: me.robot.command("trigger mj_prof set 3"))
    assert "h.recompense.petales.1" in seen and "h.recompense.lucioles.1" in seen and "h.recompense.erable.0" in seen, seen[:500]
    me.press(9 + 1)
    seen = me._after(lambda: me.robot.command("trigger mj_prof set 3"))
    assert "h.recompense.petales.2" in seen and "h.porte_t0.1" in seen, "the trail is not worn"
    assert not keys(lab, seen), keys(lab, seen)


def every(lab: Lab) -> None:
    """Each window of the menus opens, and the pack has all that it asks for."""
    me = Menu(lab)
    orders = {f"mj_menu set {order}": "" for order, *_ in catalogue.sheets()}
    orders |= {f"mj_mode set {10 * NUMBER[g['id']] + salles.OPEN}": "" for g in GAMES if "modes" in g}
    orders |= {f"mj_menu set {catalogue.click(catalogue.PRESENT, catalogue.GAME, NUMBER[g['id']])}": "" for g in GAMES}
    for order in orders:
        seen = me._after(lambda: lab(f"execute as {me.robot.name} at {me.robot.name} run trigger {order}"))  # so many typed: kicked
        assert not keys(lab, seen), (order, keys(lab, seen))
        assert "accueil" in seen.lower(), (order, seen[:200])


def profile(lab: Lab) -> None:
    """The summary, all the achievements at once, their filters, a page with their names, a title worn."""
    me = Menu(lab)
    name = me.robot.name
    own = lambda objective, value: lab(f"scoreboard players set {name} {objective} {value}")
    own("mj_pa_spleef", 7)
    own("mj_pa_jump", 30)
    lab(f"advancement revoke {name} only minijeux:succes/habitue")
    lab(f"execute as {name} at {name} run function minijeux:profil/verifie")
    me.robot.window = None
    summary = me._after(lambda: me.robot.command("profil"))
    jump = 1 + [g["id"] for g in GAMES].index("jump")
    assert f"h.profil.jf.{jump}" in summary, summary[:600]
    assert not keys(lab, summary), keys(lab, summary)
    every = me.click(4 * 9)
    assert "h.garde0.0" in every and "h.vue.2.1" in every and "h.vue.5.0" in every, every[:900]
    assert not keys(lab, every), keys(lab, every)
    mine = me.click(2 * 9)  # only those one has
    assert "h.garde1.1" in mine and "h.vue.2.1" in mine and "h.vue.5.3" in mine
    missing = me.click(3 * 9)
    assert "h.garde2.2" in missing and "h.vue.2.3" in missing and "h.vue.5.0" in missing
    me.click(1 * 9)
    me.leaves(9 + 3, 0, 1)  # Shift on the second one: its title
    assert me.heard("Âme du jardin"), me.robot.events[-5:]
    me.robot.window = None
    summary = me._after(lambda: me.robot.command("profil"))
    assert "h.profil.tt.2" in summary, summary[:600]
    me.click(9)  # the line of the title leads there too
    page = me.click(9 + 2 + 5)  # the sixth one: on the second page
    assert "h.succes_non.6" in page or "h.succes_oui.6" in page, page[:600]
    assert "h.garde0.0" in me.back()


def files(lab: Lab) -> None:
    """All the windows of the archive, those of a game under way too: the plugin knows each one, with likely values."""
    me, said = Menu(lab), re.compile(r"%zmenu_argument_(\w+)%")
    with zipfile.ZipFile(BUNDLE) as bundle:
        windows = {name.rsplit("/", 1)[1][:-4]: bundle.read(name).decode() for name in bundle.namelist() if "/zMenu/inventories/mj_" in name}
    opened = 0
    for name, text in windows.items():
        if re.search(r"^items: \{\}", text, re.M) or name.startswith(("mj_entrer_", "mj_voir_", "mj_lancer_")) or name in ("mj_quitter", "mj_jeux", "mj_hasard"):
            continue  # they only pass an order on; the home and the chance name games: other scenarios
        rules = dict(re.findall(r"placeholder: ['\"]?%zmenu_argument_(\w+)%['\"]?\s+value: ['\"]?(\w+)", text))
        given = " ".join(f"{key}:{rules.get(key, 1)}" for key in sorted(set(said.findall(text))))
        me.robot.window = None
        seen = me._after(lambda: lab(f"zmenu open {name} {me.robot.name} false {given}".strip()))
        assert f"h.{name.removeprefix('mj_')}." in seen, (name, given[:200], seen[:200])
        assert not keys(lab, seen), (name, keys(lab, seen))
        opened += 1
    print(f"{opened} windows opened")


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
    values += [21_000_999, 31_000_999, 41_000_000, 51_000_999, 52_000_001, 61_000_001, 14_000_003, 15_000_999, 99_999_999, 2_147_483_647]
    for value in values:
        me.robot.command(f"trigger mj_menu set {value}")
        time.sleep(1.05)
        assert me.at() == 0, value
    assert me.open()


SCENARIOS = {f.__name__: f for f in (newcomer, tabs, favourites, numbers, browse, shortcut, waiting, watchers, founder, joins, full, group_places, random, recent, gate, own, profile, every, files, guided, forged)}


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
