"""The menus of Hanami: the home, the pages of the families, and the orders they send (ADR 0107)."""

import json
import re
import subprocess
import sys
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from minecontrol.services.minigames import minigames_bundle
from support.minigames_games import EXPECTED
from support.minigames_pack import _data_pack, _settings, shipped

ROOT = Path(__file__).resolve().parents[3]
ORDER = re.compile(r"trigger mj_menu set (\S+)")
GAMES = [game.id for game in minigames_bundle().games]
PER_PAGE = 8


def _function(name: str) -> str:
    return _data_pack()[f"function/{name}.mcfunction"]


@cache
def _functions() -> list[str]:
    return [name[9:-11] for name in _data_pack() if name.startswith("function/")]


def _windows() -> dict[str, Any]:
    names = [name for name in shipped().namelist() if "/zMenu/inventories/mj_" in name]
    return {name.rsplit("/", 1)[1][:-4]: _settings(name) for name in names}


def _pages() -> dict[str, Any]:
    return {name: window for name, window in _windows().items() if name.startswith("mj_page_")}


def _cards() -> dict[str, tuple[str, list[dict[str, Any]]]]:
    """Each game: its page, and its three looks (nobody, waiting, under way), not a favourite."""
    return {
        game: (name, [window["items"][f"{game}_{look}_0"] for look in range(3)])
        for name, window in _pages().items()
        for game in GAMES
        if f"{game}_0_0" in window["items"]
    }


def _slots(item: dict[str, Any]) -> list[int]:
    return item.get("slots") or [item["slot"]]


def _orders(what: Any) -> set[str]:
    return set(ORDER.findall(str(what).replace("'", " ").replace("]", " ")))


def _clicks(item: dict[str, Any]) -> dict[str, set[str]]:
    return {
        click: _orders(wanted["success"])
        for wanted in item["click-requirement"].values()
        for click in wanted["clicks"]
    }


def test_each_game_has_one_card_on_a_page_of_its_family() -> None:
    cards = _cards()
    assert set(cards) == set(EXPECTED)
    families = {game.id: game.category for game in minigames_bundle().games}
    for name, window in _pages().items():
        mine = [game for game, (page, _) in cards.items() if page == name]
        assert 1 <= len(mine) <= PER_PAGE
        assert len({families[game] for game in mine}) == 1, name
        places = [cards[game][1][0]["slot"] for game in mine]
        assert len(set(places)) == len(mine)
        for game in mine:
            looks = [item for key, item in window["items"].items() if key.startswith(f"{game}_0")]
            # the picture, the name and the star: the whole card can be clicked
            squares = {slot for item in looks for slot in _slots(item)}
            assert squares == {places[mine.index(game)] + k for k in range(4)}


def test_the_tabs_are_the_same_in_the_home_and_on_every_page() -> None:
    windows = {"mj_jeux": _settings("zMenu/inventories/mj_jeux.yml"), **_pages()}
    seen = []
    for window in windows.values():
        tabs = {k: v for k, v in window["items"].items() if k.startswith("onglet_")}
        seen.append([(_slots(tab), _orders(tab)) for tab in tabs.values()])
    assert all(tabs == seen[0] for tabs in seen)
    assert [slots for slots, _ in seen[0]] == [[9 * k] for k in range(6)]
    assert seen[0][0][1] == {"1"}  # the home
    for _, (order,) in seen[0][1:]:
        assert f"matches {order} run return run function minijeux:menu/page_{order}" in _function(
            "menu/page"
        )


def test_the_card_of_a_game_shows_what_the_data_pack_counts() -> None:
    for game, (page, looks) in _cards().items():
        number = GAMES.index(game) + 1
        for state, look in enumerate(looks):
            rule, star = look["view-requirement"]["requirements"]
            assert star["placeholder"] == f"%zmenu_argument_f{number}%"
            assert rule["placeholder"] == f"%zmenu_argument_e{number}%"
            assert rule["value"] == str(state)
            assert state == 0 or f"%zmenu_argument_n{number}%" in str(look["item"])
        fills = [text for name, text in _data_pack().items() if re.search(r"menu/page_\d+\.", name)]
        (fill,) = [text for text in fills if f"players get #{game}_tout mj_n" in text]
        # the menu plugin remembers the window before: these are always told
        assert f'"n{number}":0' in fill and f'"e{number}":0' in fill and f'"f{number}":0' in fill
        opens = re.findall(r"function minijeux:(menu/page_\d+_ouvre) ", fill)[0]
        assert page in _function(opens)
        for name in ("n", "e", "f"):
            assert f"{name}{number}:$({name}{number})" in _function(opens)


def test_a_card_shows_its_game_plays_watches_and_keeps() -> None:
    """Hanako was entered at once from the compass: its window was only seen at its gate."""
    for game, (_, looks) in _cards().items():
        number = GAMES.index(game) + 1
        for look in looks:
            clicks = _clicks(look)
            assert clicks["LEFT"] == {str(51_000_000 + number)}
            assert clicks["SHIFT_LEFT"] == {str(11_000_000 + number)}
            assert clicks["RIGHT"] == clicks["SHIFT_RIGHT"] == {str(21_000_000 + number)}
            assert clicks["SWAP_OFFHAND"] == {str(31_000_000 + number)}  # a key that plays nothing
        listed = _function("menu/donnees")
        assert re.search(rf'"?i"?: ?"{game}"', listed), game


@cache
def _named(name: str) -> list[str]:
    """« salon/$(a)/compte »: the one of every duel."""
    any_of = re.sub(r"\$\(\w+\)", "[a-z0-9_]+", name)
    return [f for f in _functions() if re.fullmatch(any_of, f)] if "$" in name else [name]


def _reached(name: str) -> set[str]:
    """All that a function may run, the others that it calls included."""
    found, todo = set(), [name]
    while todo:
        if (one := todo.pop()) not in found:
            found.add(one)
            for name in re.findall(r"function minijeux:([a-z0-9_/$()-]+)", _function(one)):
                todo += _named(name)
    return found


def _shown_by() -> dict[str, str]:
    """game -> what opens its window from the compass."""
    given = _function("menu/donnees").split("minijeux:menu jeux set value ", 1)[1].splitlines()[0]
    found = {game["i"]: game["p"] for game in json.loads(given)[1:]}
    assert list(found) == GAMES
    return found


@pytest.mark.parametrize("game", EXPECTED)
def test_looking_at_a_game_wakes_no_map(game: str) -> None:
    """Somebody who leafs through the 25 windows would load 20 maps for nothing."""
    ran = _reached(_shown_by()[game])
    assert not [name for name in ran if name.startswith("veille/") or name.endswith("/prepare")]
    assert "forceload" not in "".join(map(_function, ran))
    shown = [line for name in ran for line in _function(name).splitlines() if "zmenu open" in line]
    assert shown


def test_the_gate_still_makes_the_map_ready() -> None:
    """Who stands there is about to play; and the window tells how many wait."""
    for way in ("interaction", "attack"):
        lines = _function(f"accueil/clic_{way}").splitlines()
        for game in EXPECTED:
            mine = " ".join(line for line in lines if f"[tag=mj_{game}]" in line)
            assert _shown_by()[game] in mine, game
            wakes = f'veille/reveille {{i:"{game}"}}' in mine or f"{game}/prepare" in mine
            assert wakes == ("carte/" not in _shown_by()[game]), game


def test_the_shortcut_never_chooses_a_map_or_a_size_for_the_player() -> None:
    """It joins the only room where somebody waits; else the window asks."""
    lines = _function("menu/presse").splitlines()
    joins = next(k for k, line in enumerate(lines) if "menu/presse_va" in line)
    assert (
        "if data storage minijeux:menu h[0] unless data storage minijeux:menu h[1]" in lines[joins]
    )
    assert lines[-1] == "function minijeux:menu/rouvre with storage minijeux:menu e"
    (mine,) = [line for line in _function("menu/arene_etat").splitlines() if "#mn_jeu" in line]
    for rule in ("#mn_but mj_n matches 3", "#mn_joue mj_n matches 0", "#mn_total mj_n <= #mn_x"):
        assert rule in mine


def test_a_whole_card_says_whether_its_game_is_a_favourite() -> None:
    """Only the last square knew it: the icon and the name still proposed to add it."""
    assert set(_cards()) == set(GAMES)
    for game, (page, _) in _cards().items():
        number = GAMES.index(game) + 1
        items = _pages()[page]["items"]
        for state in range(3):
            for star, hint in enumerate(("ajouter aux favoris", "retirer des favoris")):
                parts = [items[f"{game}_{state}{part}_{star}"] for part in ("", "_nom")]
                assert len({str(part["item"]["lore"]) for part in parts}) == 1, (game, state)
                assert {slot for part in parts for slot in _slots(part)} == set(
                    range(parts[0]["slot"], parts[0]["slot"] + 4)
                )
                assert hint in str(parts[0]["item"]["lore"])
                for part in parts:
                    told = {
                        rule["placeholder"]: rule["value"]
                        for rule in part["view-requirement"]["requirements"]
                    }
                    assert told[f"%zmenu_argument_f{number}%"] == str(star)


def test_no_two_orders_have_the_same_number() -> None:
    """Ten pages a game: the page 11 of Jump was the first one of Hide and Seek."""
    for name, score in (("menu/demande", "mn_q"), ("menu/page", "mn_v"), ("carte/demande", "q")):
        orders = re.findall(rf"if score #{score} mj_n matches (\d+) run", _function(name))
        assert orders and len(set(orders)) == len(orders), name
    code = (
        "from moteur import numeros as n\n"
        "pages = [n.map_page(g, p) for g in range(1, n.MOST + 1) for p in range(1, n.A_GAME)]\n"
        "pages += [n.family_page(f, p) for f in range(1, 6) for p in range(1, n.A_FAMILY)]\n"
        "assert len(set(pages)) == len(pages) and max(pages) < n.CLICKED\n"
        "assert (n.A_GAME - 1) * 6 >= n.MOST\n"
    )
    subprocess.run(  # noqa: S603
        [sys.executable, "-c", code], cwd=ROOT / "tools/minigames", check=True
    )


def test_the_arguments_of_the_home_are_always_all_given() -> None:
    """Else a square of the home of a minute ago, or of another player, would still be there."""
    home = _settings("zMenu/inventories/mj_jeux.yml")
    asked = {
        rule["placeholder"].removeprefix("%zmenu_argument_").removesuffix("%")
        for item in home["items"].values()
        for rule in item.get("view-requirement", {}).get("requirements", [])
    }
    in_title = set(re.findall(r"%zmenu_argument_(\w+)%", home["name"]))
    start = _function("menu/liste").split("minijeux:menu a set value ", 1)[1].splitlines()[0]
    given = set(re.findall(r'"(\w+)":', start))
    assert asked and asked | in_title <= given


def test_a_room_that_has_just_emptied_has_no_card() -> None:
    """Its count is made again there: a card for 0 player would stop the window from opening."""
    lines = _function("menu/arene").splitlines()
    guard = lines.index("execute unless score #mn_ici mj_n matches 1.. run return 0")
    counted = [k for k, line in enumerate(lines) if "menu/reserve" in line or "menu/duel" in line]
    assert len(counted) == 2 and max(counted) < guard
    assert "menu/arene_etat" in lines[guard + 1]


def test_the_marks_of_a_moment_never_stay_on_the_players() -> None:
    """A tag is saved with its player: these only serve while a function runs."""
    for mark, last in (
        ("mj_mn_moi", ("menu/autres",)),
        ("mj_mn_but", ("menu/rejoint", "menu/suit")),
    ):
        for name in last:
            assert f" remove {mark}\n" in _function(name), name
        adds = {name for name, text in _data_pack().items() if f" add {mark}\n" in text}
        own = set(last) | {f"{name}_va" for name in last}
        assert {name[9:-11] for name in adds} <= own


def test_what_a_tooltip_says_fits_beside_the_window() -> None:
    """Six maps on one line went out of the screen."""
    for name, (_, looks) in _cards().items():
        for line in looks[0]["item"]["lore"]:
            assert len(re.sub(r"<[^>]*>", "", line)) <= 56, (name, line)


def test_every_order_of_a_window_leads_somewhere() -> None:
    dispatch = _function("menu/demande")
    pages = set(re.findall(r"matches (\d+) run return", _function("menu/page")))
    for name, window in _windows().items():
        for order in _orders(window):
            if not order.isdigit():
                assert "zmenu_argument" in order, (name, order)
                continue
            number = int(order)
            if 6 <= number <= 12:  # a page of the home, of the favourites, of the recent games
                assert "matches 6..12 run return run function minijeux:menu/liste" in dispatch
                listed = _function("menu/liste")
                assert f"#mn_v mj_n matches {number} run" in listed, (name, order)
            elif number < 1000:
                assert f"matches {number} run return run" in dispatch, (name, order)
            elif number < 20_000:
                assert order in pages, (name, order)
            elif number >= 10_000_000:
                gesture, kind = number // 10_000_000, number // 1_000_000 % 10
                assert gesture in (1, 2, 3, 4, 5) and kind in (1, 2, 3, 4, 5), (name, order)


def test_an_order_can_be_sent_again_and_is_read_before_anything() -> None:
    """Anybody can type it: the value is taken, then the trigger is given back at once."""
    lines = _function("menu/demande").splitlines()
    assert lines[:3] == [
        "scoreboard players operation #mn_q mj_n = @s mj_menu",
        "scoreboard players set @s mj_menu 0",
        "scoreboard players enable @s mj_menu",
    ]
    assert any("mj_menu=1.." in line for line in _function("tick").splitlines())


def test_the_back_button_leads_to_the_last_page_seen() -> None:
    windows = _windows()
    for game in EXPECTED:
        window = windows.get(f"mj_{game}")
        if window is None:
            continue
        assert _orders(window["items"]["retour"]) == {"2"}, game
        assert _orders(window["items"]["accueil"]) == {"1"}, game
    for name in ("mj_joueurs", "mj_hasard"):
        assert {"1"} == _orders(windows[name]["items"]["accueil"]), name
    assert "mj_pg" in _function("menu/revient")


def test_what_a_player_likes_is_kept_for_this_player() -> None:
    """In a storage, which the world saves, by the number of the player: it outlives everything."""
    writes = {
        name
        for name, text in _data_pack().items()
        if re.search(r"data (modify|remove) storage minijeux:joueurs p\$\(\w+\)", text)
    }
    assert writes
    wiped = re.compile(
        r"data remove storage minijeux:joueurs (p|\{)|storage minijeux:joueurs \{\} set"
    )
    for name, text in _data_pack().items():
        for line in text.splitlines():
            if "minijeux:joueurs" in line and wiped.search(line):
                assert "$(" in line, (name, line)  # never everybody at once


def test_the_number_of_a_player_is_written_once_and_by_nobody_else() -> None:
    """Hide and Seek gave « mj_id » again to its players from 1, and Hanako wrote over the counter:
    a new player then had the favourites of somebody else."""
    writes = re.compile(
        r"scoreboard players (?:set|add|remove|reset|operation) \S+ mj_num\b"
        r"|store (?:result|success) score \S+ mj_num\b"
    )
    writers = {
        name: writes.findall(text) for name, text in _data_pack().items() if writes.search(text)
    }
    assert list(writers) == ["function/groupe/numero.mcfunction"]
    assert "minijeux:menu/neuf" in _function("groupe/numero")
    for name in ("menu/liste", "menu/recent", "menu/aimes"):
        assert "mj_id" not in _function(name) and "mj_num" in _function(name), name


def test_nobody_is_told_to_try_again_later_when_the_door_waits() -> None:
    gate = _function("menu/entre").splitlines()
    assert any("_p mj_n matches 3.. run return run" in line for line in gate)


def test_the_states_are_read_only_when_somebody_looks() -> None:
    """Nothing of the menus runs each second for every game: fifty of them cost what one costs."""
    for loop in ("tick", "seconde", "accueil/seconde"):
        for line in _function(loop).splitlines():
            assert "menu/etats" not in line and "menu/cases" not in line, loop
    assert "minijeux:veille debout" in _function("menu/etats")  # the arenas that are awake only
    second = _function("accueil/seconde")
    assert not [game for game in EXPECTED if f"#{game}_tout" in second]
    every = _function("accueil/portes")  # all the titles: once, when something asks for it
    assert every.startswith("scoreboard players set #portes mj_n 0\n")
    asks = {name for name, text in _data_pack().items() if "set #portes mj_n 1" in text}
    assert asks == {f"function/{k}.mcfunction" for k in ("charge", "deco", "veille/seule")}


# ------------------------------------------------------------------ more games than today


def _ask(folder: Path, *more: str) -> dict[str, Any]:
    """A catalogue that does not exist, drawn aside by tools/dev/catalogue.py."""
    made = subprocess.run(  # noqa: S603
        [sys.executable, "-X", "utf8", str(ROOT / "tools/dev/catalogue.py"), str(folder), *more],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert made.returncode == 0, made.stderr[-800:]
    code = (
        "import build, json\n"
        "from types import SimpleNamespace\n"
        "from jeux.liste import GAMES\n"
        "from lobby import catalogue, hub, profil\n"
        "from moteur.arenes import HALLS\n"
        "ALL = [SimpleNamespace(**g) for g in GAMES]\n"
        "print(json.dumps(dict(pages=[[a, b, c, d, [g['id'] for g in e]] for a, b, c, d, e in"
        " catalogue.sheets()], tabs=catalogue.tabbed(), gates=len(hub.settle(GAMES)),"
        " games=[g['id'] for g in GAMES], profile=len(profil.pages(GAMES)),"
        " mine=[[a, b, c, d, [g.id for g in e]] for a, b, c, d, e in profil.stats(ALL)],"
        " orders=[order for order, _ in profil.answers(ALL)],"
        " maps=[len(p) for p in catalogue.card_pages(HALLS(next(g for g in GAMES if g['id'] =="
        " 'dropper')))])))"
    )
    asked = subprocess.run(  # noqa: S603
        [sys.executable, "-X", "utf8", "-c", code],
        cwd=folder / "tools/minigames",
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert asked.returncode == 0, asked.stderr[-800:]
    return dict(json.loads(asked.stdout.splitlines()[-1]))


@pytest.mark.parametrize(
    ("more", "games", "tabs", "maps"),
    [
        (("--games", "50"), 50, 5, [6]),
        (("--games", "100"), 100, 5, [6]),
        (("--games", "60", "--only", "craft"), 60, 5, [6]),
        (("--games", "63", "--only", "duel"), 63, 5, [6]),  # 46 duels: ten pages in the profile
        (("--games", "400", "--only", "secret"), 400, 5, [6]),
        (("--games", "80", "--only", "last", "--without", "last"), 80, 4, [6]),
        (("--without", "craft"), 25, 4, [6]),
        (("--maps", "9"), 25, 5, [6, 6, 3]),
    ],
)
def test_there_is_room_for_more(
    tmp_path: Path, more: tuple[str, ...], games: int, tabs: int, maps: list[int]
) -> None:
    """Fifty games, a hundred, a family with nearly all, an empty one, a game of fifteen maps."""
    told = _ask(tmp_path / "copy", *more)
    assert len(told["games"]) == games and len(told["tabs"]) == tabs
    shown = [game for *_, page in told["pages"] for game in page]
    assert sorted(shown) == sorted(told["games"])  # every game on one page, once
    assert all(1 <= len(page) <= PER_PAGE for *_, page in told["pages"])
    orders = [order for order, *_ in told["pages"]]
    assert len(set(orders)) == len(orders) and all(1000 < order < 20_000 for order in orders)
    for family in told["tabs"]:
        mine = [(n, count) for _, name, n, count, _ in told["pages"] if name == family]
        assert mine == [(k, len(mine)) for k in range(1, len(mine) + 1)]
    assert told["gates"] <= 28  # the places of the lobby: the other games have a guide and a case
    assert told["profile"] == -(-games // 27)
    assert told["maps"] == maps
    # the profile: the games of each family, five a page, and no number asked for two things
    assert sorted(game for *_, page in told["mine"] for game in page) == sorted(told["games"])
    for family in told["tabs"]:
        sheets = [
            (n, count, len(page)) for _, name, n, count, page in told["mine"] if name == family
        ]
        assert [n for n, *_ in sheets] == list(range(1, len(sheets) + 1))
        assert all(count == len(sheets) for _, count, _ in sheets)
        assert all(held == 5 for *_, held in sheets[:-1]) and 1 <= sheets[-1][2] <= 5
    assert len(set(told["orders"])) == len(told["orders"])
    assert {order for order, *_ in told["mine"]} <= set(told["orders"])
