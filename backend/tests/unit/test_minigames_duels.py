"""The four duels of a minigames server (BedWars, Rush, The Towers, Hikabrain), their shops
and the compass that lists every game by category (ADR 0062)."""

import io
import json
import random
import re
import struct
import zipfile
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import cache
from operator import eq, ge, gt, le, lt
from typing import Any

import pytest
from test_minigames_create import _data_pack, _players_pack, _settings

from minecontrol.services import minigames
from minecontrol.services.minigames import DATAPACK, minigames_bundle

DUELS = {"bedwars": 4, "rush": 2, "tours": 2, "hikabrain": 2}  # and how many teams
BEDS = ("bedwars", "rush")  # whoever loses their bed does not come back
SHOPS = {
    "boutique_bedwars": "bedwars",
    "ameliorations_bedwars": "bedwars",
    "boutique_rush": "rush",
    "boutique_tours": "tours",
}
COINS = {
    "bronze": "copper_ingot",
    "fer": "iron_ingot",
    "or": "gold_ingot",
    "diamant": "diamond",
    "diamants": "diamond",
    "émeraude": "emerald",
    "émeraudes": "emerald",
}


def _function(name: str) -> str:
    return _data_pack()[f"function/{name}.mcfunction"]


def _window(name: str) -> dict[str, Any]:
    window: dict[str, Any] = _settings(f"zMenu/inventories/mj_{name}.yml")
    return window


def _tag(name: str) -> set[str]:
    values = json.loads(_data_pack()[f"tags/block/{name}.json"])["values"]
    return {value.removeprefix("minecraft:") for value in values}


# --------------------------------------------------------------------------- the blows


def test_blows_need_no_pause_in_a_duel_and_nowhere_else() -> None:
    """The only thing that changes from the current combat: the sword is always ready."""
    pack = _data_pack()
    ready = {path for path, text in pack.items() if "attack_speed base set" in text}
    assert ready == {f"function/{duel}/rejoue.mcfunction" for duel in DUELS}
    for duel in DUELS:
        assert "attribute @s attack_speed base reset" in _function(f"{duel}/oublie")
        assert f"function minijeux:{duel}/oublie" in _function(f"{duel}/sort")


def test_a_sword_only_hits_the_one_in_front() -> None:
    """Without a pause, every blow would sweep all the neighbours."""
    with zipfile.ZipFile(minigames.BUNDLE) as archive:
        tag = archive.read(f"files/{DATAPACK}/data/minecraft/tags/item/swords.json")
    assert json.loads(tag) == {"replace": True, "values": []}


# --------------------------------------------------------------------------- the teams


@cache
def _constants() -> dict[str, int]:
    """The scores that hold a number, to divide by."""
    text = "\n".join(_data_pack().values())
    found = re.findall(r"^scoreboard players set (#\d+) mj_n (\d+)$", text, re.M)
    return {name: int(value) for name, value in found}


@dataclass
class Draw:
    """Runs the functions that make the teams: the scores of these players, and nothing else."""

    duel: str
    wishes: list[int]  # the team each player chose, 0 for none
    seed: int = 0
    scores: dict[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.dice = random.Random(self.seed)  # noqa: S311 - a team draw, not a secret
        self.teams = list(self.wishes)
        self.pack = _data_pack()
        self.scores |= _constants()
        self.run("tirage")

    def run(self, name: str, me: int | None = None) -> bool:
        """True when the function stopped at a « return »."""
        lines = self.pack[f"function/{self.duel}/{name}.mcfunction"].splitlines()
        return any(self.command(line, me) for line in lines)

    def players(self, selector: str, me: int | None) -> list[int]:
        if selector == "@s":
            assert me is not None
            return [me]
        assert f"tag=mj_vivant_{self.duel}" in selector, selector
        team = re.search(r"scores=\{mj_eq=(\d+)\}", selector)
        found = [n for n, mine in enumerate(self.teams) if not team or mine == int(team[1])]
        if "sort=random" in selector:
            self.dice.shuffle(found)
        return found[:1] if "limit=1" in selector else found

    def value(self, holder: str, objective: str, me: int | None) -> int:
        if objective == "mj_n":
            return self.scores.get(holder, 0)
        assert (holder, objective) == ("@s", "mj_eq")
        assert me is not None
        return self.teams[me]

    def command(self, line: str, me: int | None) -> bool:
        if line.startswith("execute "):
            return self.execute(line.removeprefix("execute "), me)
        if called := re.fullmatch(rf"function minijeux:{self.duel}/(\w+)", line):
            if re.match(r"excede|compte|range", called[1]):
                self.run(called[1], me)
            return False  # the others open the game: it is drawn by then
        if line.startswith("tellraw "):
            return False
        change = re.fullmatch(r"scoreboard players (set|add|remove) (\S+) (\w+) (-?\d+)", line)
        if change:
            how, holder, objective, value = change[1], change[2], change[3], int(change[4])
        else:
            both = re.fullmatch(r"scoreboard players operation (\S+) (\w+) (\S+) (\S+) (\w+)", line)
            assert both, line
            holder, objective, how = both[1], both[2], both[3]
            value = self.value(both[4], both[5], me)
        if objective == "mj_eq":
            assert how == "set", line
            for player in self.players(holder, me):
                self.teams[player] = value
            return False
        before = self.scores.get(holder, 0)
        self.scores[holder] = {
            "set": lambda: value,
            "=": lambda: value,
            "add": lambda: before + value,
            "+=": lambda: before + value,
            "remove": lambda: before - value,
            "-=": lambda: before - value,
            "/=": lambda: before // value,
            "<": lambda: min(before, value),
            ">": lambda: max(before, value),
        }[how]()
        return False

    def execute(self, line: str, me: int | None) -> bool:
        if line.startswith("run "):
            line = line.removeprefix("run ")
            if line.startswith("return run "):
                self.command(line.removeprefix("return run "), me)
                return True
            return self.command(line, me)
        if step := re.match(r"as (\S+) ", line):
            for player in self.players(step[1], me):
                self.execute(line[step.end() :], player)
            return False
        if step := re.match(r"at @s ", line):
            return self.execute(line[step.end() :], me)
        if step := re.fullmatch(r"store result score (\S+) mj_n if entity (\S+)", line):
            self.scores[step[1]] = len(self.players(step[2], me))
            return False
        if step := re.match(r"(if|unless) score (\S+) (\w+) matches (\d*)(\.\.)?(\d*) ", line):
            value = self.value(step[2], step[3], me)
            low, high = step[4], step[6] if step[5] else step[4]
            held = (not low or value >= int(low)) and (not high or value <= int(high))
        else:
            step = re.match(r"(if|unless) score (\S+) (\w+) (\S+) (\S+) (\w+) ", line)
            assert step, line
            test = {"=": eq, "<": lt, "<=": le, ">": gt, ">=": ge}[step[4]]
            held = test(self.value(step[2], step[3], me), self.value(step[5], step[6], me))
        return held is (step[1] == "if") and self.execute(line[step.end() :], me)


@pytest.mark.parametrize("duel", DUELS)
def test_the_draw_makes_fair_teams_around_those_who_chose(duel: str) -> None:
    dice = random.Random(duel)  # noqa: S311 - always the same draws
    for seed in range(250):
        count = dice.randint(1, 20)
        wish = dice.choice(((0,), (0, 1, 2), (0, 0, 0, 1), tuple(range(DUELS[duel] + 1))))
        wishes = [dice.choice(wish) for _ in range(count)]
        draw = Draw(duel, wishes, seed)
        sizes = Counter(draw.teams)
        assert 0 not in sizes, wishes  # everybody has one
        playing = {n for n in range(1, 5) if draw.scores.get(f"#{duel}_en_{n}")}
        assert playing == set(sizes), wishes  # and no team without a player
        together = count == 1 or (len(set(wishes)) == 1 and wishes[0] > 0)
        assert draw.scores.get(f"#{duel}_seul", 0) == int(together), wishes
        if together:
            assert len(sizes) == 1
            continue
        half = (count + 1) // 2
        assert len(sizes) >= 2, wishes
        assert max(sizes.values()) <= half, wishes
        chosen = Counter(wishes)
        for wished, given in zip(wishes, draw.teams, strict=True):
            assert wished in (0, given) or chosen[wished] > half, wishes  # friends stay together


@pytest.mark.parametrize("duel", DUELS)
def test_each_team_of_the_window_is_the_one_of_the_rules(duel: str) -> None:
    window = _window(f"equipe_{duel}")["items"]
    asked = {
        action["commands"][0]
        for button in window.values()
        for action in button.get("actions", [])
        if action["type"] == "player_command"
    }
    teams = range(1, DUELS[duel] + 1)
    assert {f"trigger mj_eq_v set {number}" for number in teams} < asked
    chosen = _function(f"{duel}/choisit")
    named = re.findall(r"if score @s mj_eq matches (\d) run team join mj_(\w+) @s", chosen)
    assert named == list(zip("1234", ("rouge", "bleu", "vert", "jaune"), strict=True))[: len(teams)]


# --------------------------------------------------------------------------- the beds


@pytest.mark.parametrize("duel", BEDS)
def test_a_bed_is_drawn_whole(duel: str) -> None:
    """The game removes a half that stands alone, even for a moment."""
    for team in range(1, DUELS[duel] + 1):
        foot, head = _function(f"{duel}/lit_{team}").splitlines()
        assert "_bed[part=foot," in foot
        assert "_bed[part=head," in head
        assert foot.endswith(" strict") and head.endswith(" strict")


@pytest.mark.parametrize("duel", BEDS)
def test_nobody_loses_their_bed_by_their_own_hand(duel: str) -> None:
    for team in range(1, DUELS[duel] + 1):
        lines = _function(f"{duel}/casse_{team}").splitlines()
        own = next(k for k, line in enumerate(lines) if f"/garde_{team}" in line)
        assert f"if score @s mj_eq matches {team} run return run" in lines[own]
        assert own < next(k for k, line in enumerate(lines) if f"/perdu_{team}" in line)
        assert f"function minijeux:{duel}/lit_{team}" in _function(f"{duel}/garde_{team}")


@pytest.mark.parametrize("duel", DUELS)
def test_only_a_lost_bed_ends_a_game_for_somebody(duel: str) -> None:
    """In a challenge nobody defends a bed: a death never puts anybody out."""
    out = [line for line in _function(f"{duel}/attend").splitlines() if "/elimine" in line]
    assert len(out) == (DUELS[duel] if duel in BEDS else 0)
    for team, line in enumerate(out, 1):
        assert f"if score #{duel}_seul mj_n matches 0 " in line
        assert f"if score @s mj_eq matches {team} " in line
        assert f"if score #{duel}_lit_{team} mj_n matches 0 " in line


# --------------------------------------------------------------------------- the maps


def _drawn(duel: str) -> Iterator[tuple[list[int], str]]:
    """The boxes of blocks of a map: x1 y1 z1 x2 y2 z2, and what they are made of."""
    for path, text in _data_pack().items():
        if re.fullmatch(rf"function/pose/{duel}_\d+\.mcfunction", path):
            for box, block in re.findall(r"^(?:fill|setblock)((?: -?\d+)+) (.+)$", text, re.M):
                spot = [int(number) for number in box.split()]
                yield (spot if len(spot) == 6 else spot * 2), block


def _name(block: str) -> str:
    return re.split(r"[\[ ]", block)[0]


@pytest.mark.parametrize("duel", DUELS)
def test_nobody_can_harm_the_map(duel: str) -> None:
    """Players only break what they place, and the map is cleaned of it after each game: a map
    made of the same blocks would be full of holes."""
    placed, kept = _tag("posable"), _tag("carte")
    used = {_name(block) for _, block in _drawn(duel)} - {"air"}
    assert len(used) > 20
    if duel == "hikabrain":  # but for its bridge, drawn again for each point
        bridge = used & placed
        assert bridge == {"sandstone", "cut_sandstone", "chiseled_sandstone"}
        assert all(block in _function("hikabrain/repare_ici") for block in bridge)
        used -= bridge
    assert used & placed == set()
    assert used - kept == set()  # what an explosion spares


def test_an_explosion_goes_through_the_air() -> None:
    """It spares what the maps are made of; counted as such, the air would stop it at once."""
    kept, placed = _tag("carte"), _tag("posable")
    assert "air" not in kept
    assert {name for name in placed if "glass" in name} | {"obsidian"} == placed & kept
    for name in ("tnt", "boule"):
        blast = json.loads(_data_pack()[f"enchantment/{name}.json"])["effects"]["minecraft:tick"]
        assert blast[0]["effect"]["immune_blocks"] == "#minijeux:carte"


def test_the_falls_and_the_beacons_of_the_towers_work() -> None:
    """Falling water flows away unless it is placed as it is; a beacon needs its floor of iron."""
    blocks = list(_drawn("tours"))
    falls = [block for _, block in blocks if block.startswith("water[level=")]
    assert len(falls) >= 4
    assert all(block.endswith(" strict") for block in falls)
    iron = [box for box, block in blocks if _name(block) == "iron_block"]
    beacons = [box for box, block in blocks if _name(block) == "beacon"]
    assert len(beacons) == 2
    for x, y, z, *_ in beacons:
        assert [x - 1, y - 1, z - 1, x + 1, y - 1, z + 1] in iron


# --------------------------------------------------------------------------- the shops


@pytest.mark.parametrize(("page", "duel"), SHOPS.items())
def test_a_good_costs_what_the_window_says(page: str, duel: str) -> None:
    """The window only sends a wish: the rules look at the money themselves."""
    window = _window(page)["items"]
    goods = {int(found[1]) for key in window if (found := re.fullmatch(r"bien_(\d+)a", key))}
    assert goods
    for number in goods:
        lines = _function(f"{duel}/bien/{number}").splitlines()
        taken = next(k for k, line in enumerate(lines) if re.match(r"clear @s \w+ [1-9]", line))
        coin, price = lines[taken].split()[2:]
        assert lines[taken - 2 : taken] == [
            f"execute store result score #a mj_n run clear @s {coin} 0",
            f"execute if score #a mj_n matches ..{int(price) - 1} run return run "
            f"function minijeux:{duel}/bien/cher_{number}",
        ]
        for key, how in (("a", "SUPERIOR_OR_EQUAL"), ("b", "LOWER")):
            button = window[f"bien_{number}{key}"]
            told = next(line for line in button["item"]["lore"] if line.startswith("<white>"))
            shown = re.fullmatch(r"<white>(\d+) <#\w+>(\w+)", told)
            assert shown, told
            assert (shown[1], COINS[shown[2]]) == (price, coin)
            assert button["actions"][0]["commands"] == [f"trigger mj_achat set {number}"]
            money = button["view-requirement"]["requirements"][-1]
            assert (money["value"], money["action"]) == (price, how)


@pytest.mark.parametrize(("page", "duel"), SHOPS.items())
def test_teammates_can_talk_to_a_keeper_at_the_same_time(page: str, duel: str) -> None:
    """What they click on only remembers the last of them: each player tells it for themselves."""
    window = page.removesuffix(f"_{duel}")
    talk = json.loads(_data_pack()[f"advancement/etal_{page}.json"])
    (click,) = talk["criteria"].values()
    assert click["trigger"] == "minecraft:player_interacted_with_entity"
    assert f'"mj_{duel}_{window}"' in json.dumps(click["conditions"]).replace('\\"', '"')
    assert talk["rewards"]["function"] == f"minijeux:{duel}/parle_{window}"
    first, last = _function(f"{duel}/parle_{window}").splitlines()
    assert first == f"advancement revoke @s only minijeux:etal_{page}"
    assert last.endswith(f"run function minijeux:{duel}/etal_{window}")
    assert f"tag=mj_{duel},tag=mj_pv,tag=!mj_pv_mort" in last
    assert "interaction on target" not in _function(f"{duel}/marchands")


def test_every_quick_click_buys() -> None:
    """Left alone, the menu plugin ignores a click less than a quarter of a second after another."""
    (menus,) = (p for p in minigames_bundle().patches if p.path == "plugins/zMenu/config.yml")
    changed = {".".join(keys): value for keys, value in menus.set}
    assert changed.get("cooldown-click-milliseconds", 250) <= 100
    for page in SHOPS:
        assert "settings" not in _window(page)  # the plugin does not read them for one window


@pytest.mark.parametrize(("page", "duel"), SHOPS.items())
def test_a_window_opens_again_only_when_it_would_look_different(page: str, duel: str) -> None:
    """A click on its way to a window that has just been replaced is lost."""
    items = _window(page)["items"]
    goods = {int(found[1]) for key in items if (found := re.fullmatch(r"bien_(\d+)a", key))}
    prices: dict[str, set[int]] = {}
    for number in goods:
        money = items[f"bien_{number}a"]["view-requirement"]["requirements"][-1]
        prices.setdefault(money["placeholder"], set()).add(int(money["value"]))
    again = f"function minijeux:{duel}/etal_{page.removesuffix(f'_{duel}')}"
    for number in goods:
        *other, money = items[f"bien_{number}a"]["view-requirement"]["requirements"]
        lines = [li for li in _function(f"{duel}/bien/{number}").splitlines() if li.endswith(again)]
        if other:  # a tool, an armour, an upgrade: the next one takes its place
            assert lines == [again]
            continue
        spans = [
            re.fullmatch(rf"execute if score #avoir mj_n matches (\d+)\.\.(\d+) run {again}", line)
            for line in lines
        ]
        price = int(money["value"])
        for held in range(price, 200):
            changes = any(held - price < other <= held for other in prices[money["placeholder"]])
            assert changes == any(s and int(s[1]) <= held <= int(s[2]) for s in spans), held


def test_a_shop_is_only_open_beside_its_keeper() -> None:
    """The wish is a command anybody can type from anywhere."""
    for duel in set(SHOPS.values()):
        lines = _function(f"{duel}/achat").splitlines()
        close = next(k for k, line in enumerate(lines) if "tag=mj_marchand,distance=.." in line)
        assert "unless entity" in lines[close]
        assert lines[close].endswith("run return 0")
        assert "/achat_n with storage" in lines[-1]
        assert close < len(lines) - 1


# --------------------------------------------------------------------------- the compass


def _looks() -> dict[str, list[dict[str, Any]]]:
    """The three looks of each game: nobody there, a game that starts, a game under way."""
    items = _window("jeux")["items"]
    return {
        game.id: [items[f"{game.id}_{look}"] for look in range(3)]
        for game in minigames_bundle().games
    }


def test_each_row_of_the_compass_is_a_category() -> None:
    bundle = minigames_bundle()
    rows: dict[int, list[str]] = {}
    for game in bundle.by_category():
        (slot,) = {look["slot"] for look in _looks()[game.id]}
        rows.setdefault(slot // 9, []).append(game.category)
    assert [set(names) for names in rows.values()] == [{name} for name in bundle.categories]
    assert list(rows) == sorted(rows)
    every = [look["slot"] for looks in _looks().values() for look in looks[:1]]
    assert len(set(every)) == len(bundle.games) == 13


def test_the_duels_say_that_one_can_play_alone_or_in_coop() -> None:
    """In the compass, and in the app before a server is created."""
    bundle = minigames_bundle()
    duels = [game for game in bundle.games if game.id in DUELS]
    assert [game.min_players for game in duels] == [1, 1, 1, 1]
    items = _window("jeux")["items"]
    for game in duels:
        assert "Seul ou en coop" in game.description
        assert "Seul ou en coop" in " ".join(items[f"{game.id}_0"]["item"]["lore"])


def test_the_compass_shows_who_is_there() -> None:
    """Its numbers are those of the same game in the data pack."""
    told = dict(
        re.findall(r"a\.n(\d+) int 1 run scoreboard players get #(\w+) mj_n", _function("jeux"))
    )
    given = _function("jeux_ouvre")
    for number, game in told.items():
        assert f"n{number}:$(n{number}) e{number}:$(e{number})" in given
        for state, look in enumerate(_looks()[game]):
            (rule,) = look["view-requirement"]["requirements"]
            assert rule["placeholder"] == f"%zmenu_argument_e{number}%"
            assert (rule["value"], rule["action"]) == (str(state), "EQUAL_TO")
            assert state == 0 or f"%zmenu_argument_n{number}%" in str(look["item"])
    assert sorted(told.values()) == sorted(_looks())


def test_a_left_click_plays_and_a_right_click_watches() -> None:
    for game, looks in _looks().items():
        arena = _settings(f"ArenaSpleef/arenas/{game}.yml")["name"].lower()
        for look in looks:
            clicks = {
                click: action["commands"][0]
                for wanted in look["click-requirement"].values()
                for click in wanted["clicks"]
                for action in wanted["success"]
                if action["type"] == "player_command"
            }
            assert clicks["LEFT"] == f"{arena} join"
            assert clicks["RIGHT"].startswith(f"{arena} spectate")


def test_the_compass_and_the_command_open_the_same_window() -> None:
    changed = {
        ".".join(keys): value
        for patch in minigames_bundle().patches
        if patch.path.endswith("Akropolis/config.yml")
        for keys, value in patch.set
    }
    compass = next(value for value in changed.values() if "[COMMAND]" in str(value))
    assert "[COMMAND] jeux" in str(compass)
    command = _settings("zMenu/commands/hub.yml")["commands"]["jeux"]
    assert command["aliases"] == ["menu"]
    assert command["actions"][0] == {
        "type": "console_command",
        "commands": ["execute as %player% at @s run function minijeux:jeux"],
    }


def _windows() -> dict[str, Any]:
    with zipfile.ZipFile(minigames.BUNDLE) as archive:
        names = [name for name in archive.namelist() if "/zMenu/inventories/" in name]
    return {name.rsplit("/", 1)[1]: _settings(name) for name in names}


def test_every_window_has_its_drawing_in_the_players_pack() -> None:
    with zipfile.ZipFile(io.BytesIO(_players_pack())) as archive:
        font = json.loads(archive.read("assets/minijeux/font/fenetre.json"))["providers"]
        drawn: dict[str, str] = {}
        for provider in font:
            if provider["type"] == "bitmap":
                file = provider["file"].removeprefix("minijeux:")
                head = archive.read(f"assets/minijeux/textures/{file}")[:24]
                width, height = struct.unpack(">II", head[16:24])
                assert max(width, height) <= 256, file  # the most a letter can measure
                assert provider["height"] == height, file  # as many dots as on the drawing
                drawn |= dict.fromkeys("".join(provider["chars"]), file)
        held = set(archive.namelist())
    shown: dict[str, str] = {}
    for name, window in _windows().items():
        if letters := re.search(r"<font:minijeux:fenetre>(.+?)</font>", window["name"]):
            picture = [letter for letter in letters[1] if "\ue000" <= letter <= "\uf7ff"]
            assert len(picture) == 1, name
            shown[name] = drawn[picture[0]]
    plain = {name for name in _windows() if name not in shown}
    assert plain == {"mj_quitter.yml", "mj_lg_ferme.yml"} | {
        f"mj_entrer_{game.id}.yml" for game in minigames_bundle().games
    }  # these only pass an order on: nobody ever sees them
    for look in ("background", "frame"):
        assert f"assets/minijeux/textures/gui/sprites/tooltip/hanami_{look}.png" in held
        assert f"assets/minijeux/textures/gui/sprites/tooltip/hanami_{look}.png.mcmeta" in held
    assert "assets/minijeux/items/vide.json" in held


def test_a_new_server_gets_no_sample_menu() -> None:
    """The lobby's plugin writes its own menu when it finds no folder for them."""
    bundle = minigames_bundle()
    assert "plugins/Akropolis/menus" in bundle.folders
    gone = [
        ".".join(keys)
        for patch in bundle.patches
        if patch.path.endswith("Akropolis/commands.yml")
        for keys in patch.remove
    ]
    assert gone == ["custom_commands"]
