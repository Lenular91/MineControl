"""The duels of a minigames server (BedWars, Rush, Shiro, Hikabrain, The Towers), their shops
and the compass that lists every game by category (ADR 0062)."""

import io
import json
import math
import random
import re
import struct
import zipfile
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import cache
from itertools import product
from operator import eq, ge, gt, le, lt
from typing import Any

import pytest
from test_minigames_create import _data_pack, _players_pack, _settings, drawing, structure

from minecontrol.services import minigames
from minecontrol.services.minigames import DATAPACK, minigames_bundle

DUELS = {
    "bedwars": 4,
    "rush": 2,
    "tours": 2,
    "hikabrain": 2,
    "towers": 2,
    "peinture": 2,
    "banniere": 2,
}  # and how many teams
MODES = {
    "bedwars": 4,
    "rush": 4,
    "tours": 4,
    "hikabrain": 3,
    "towers": 4,
    "peinture": 4,
    "banniere": 4,
}  # the most in a team
ROOMS = {
    "bedwars": 2,
    "rush": 3,
    "tours": 3,
    "hikabrain": 5,
    "towers": 3,
    "peinture": 3,
    "banniere": 3,
}  # games at the same time
HALLS = [
    *DUELS,
    *(f"{duel}_s{k}" for duel, count in ROOMS.items() for k in range(2, count + 1)),
]  # each room is an arena of its own, in this order
MAPS = {
    "jump": 3,
    "hide_seek": 3,
    "dropper": 6,
    "bateaux": 6,
    "elytres": 6,
}  # games on several maps, each an arena too
BEDS = ("bedwars", "rush")  # whoever loses their bed does not come back
SHOPS = {
    "boutique_bedwars": "bedwars",
    "ameliorations_bedwars": "bedwars",
    "batisseur_rush": "rush",
    "artificier_rush": "rush",
    "tavernier_rush": "rush",
    "armurier_rush": "rush",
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
    assert ready == {f"function/{duel}/rejoue.mcfunction" for duel in (*HALLS, "gun_game")}
    for duel in (*HALLS, "gun_game"):
        assert "attribute @s attack_speed base reset" in _function(f"{duel}/oublie")
        assert f"function minijeux:{duel}/oublie" in _function(f"{duel}/sort")


def test_blows_push_as_before_in_every_duel() -> None:
    """Before 1.9 a blow while running pushed harder, and lifted who was already in the air."""
    for duel in HALLS:
        found = re.search(r"attack_knockback base set ([\d.]+)", _function(f"{duel}/rejoue"))
        # today: half of the 0.4 of the blow, 0.5 for the run, half of ours; before: 0.4 + 0.5
        assert found and 0.4 / 2 + 0.5 + float(found[1]) / 2 == pytest.approx(0.9)
        lines = _function(f"{duel}/revient").splitlines()
        worn = next(k for k, line in enumerate(lines) if '"minijeux:recul":1' in line)
        # refused by the game without the first of these two
        assert 'armor.body with stick[equippable={slot:"body"},' in lines[worn]
        assert worn > next(k for k, line in enumerate(lines) if "/dote" in line)  # it clears all
        gone = _function(f"{duel}/oublie")
        assert "attribute @s attack_knockback base reset" in gone
        assert "item replace entity @s armor.body with air" in gone
    lift_all = json.loads(_data_pack()["enchantment/recul.json"])
    assert lift_all["slots"] == ["body"]
    lifts = lift_all["effects"]["minecraft:post_attack"]
    for lift in lifts:
        assert (lift["enchanted"], lift["affected"]) == ("victim", "victim")
        blow, air = lift["requirements"]["terms"]
        assert blow["predicate"]["is_direct"] is True  # neither an arrow nor a blast
        assert air["predicate"]["flags"] == {"is_on_ground": False}
        assert "damage_type" not in lift["effect"] and lift["effect"]["block_interaction"] == "none"
        # nobody else is lifted: the one who strikes is further than this
        assert 2 * lift["effect"]["radius"] < 1
    for tick in range(1, 12):  # of a jump: the speed it leaves is close to the one of before
        speed = 0.42
        for _ in range(tick):
            speed = (speed - 0.08) * 0.98
        pushes = [
            lift["effect"]["knockback_multiplier"] * 0.905
            for lift in lifts
            for y in [lift["requirements"]["terms"][1]["predicate"]["movement"]["y"]]
            if y.get("min", -99) <= speed * 20 < y.get("max", 99)
        ]
        assert len(pushes) <= 1
        assert speed + sum(pushes) == pytest.approx(min(0.4, 0.4 + speed / 2), abs=0.1)


def test_a_blow_that_nearly_misses_still_counts() -> None:
    """The game ignores the clicks of the half second that follows a miss."""
    pack = _data_pack()
    weapons = [
        weapon
        for path, text in pack.items()
        if path.startswith(tuple(f"function/{duel}/" for duel in HALLS))
        for weapon in re.findall(r"(?:with|@s) (?:minecraft:)?\w+_(?:sword|axe)\[.*", text)
    ]
    assert len(weapons) > 20
    for weapon in weapons:
        found = re.search(r"attack_range=\{max_reach:3f,hitbox_margin:([\d.]+)f\}", weapon)
        assert found and 0.1 <= float(found[1]) <= 0.3, weapon
    for metal in ("iron", "diamond"):  # those one makes
        with zipfile.ZipFile(minigames.BUNDLE) as archive:
            [path] = [n for n in archive.namelist() if n.endswith(f"/recipe/{metal}_sword.json")]
            made = json.loads(archive.read(path))["result"]["components"]
        assert made["minecraft:attack_range"] == {"max_reach": 3.0, "hitbox_margin": 0.2}


def _swords() -> list[tuple[str, str]]:
    """Every sword a duel gives, with all it carries."""
    return [
        (path, sword)
        for path, text in _data_pack().items()
        if path.startswith(tuple(f"function/{duel}/" for duel in HALLS))
        for sword in re.findall(r"(?:with|@s) (?:minecraft:)?(\w+_sword\[.*)", text)
    ]


BLOCK = {
    "block_delay_seconds": 0.0,
    "disable_cooldown_scale": 0.0,
    "damage_reductions": [],  # with one, the game would not push who blocks
    "item_damage": {"threshold": 0.0, "base": 0.0, "factor": 0.0},
    "bypassed_by": "#minecraft:bypasses_shield",
}


def _crafted_sword(metal: str) -> Any:
    return _vanilla(f"recipe/{metal}_sword")["result"]["components"]


def test_a_sword_blocks_with_a_right_click() -> None:
    """As before 1.9: at once, and from every side."""
    swords = _swords()
    assert len(swords) > 15
    for path, sword in swords:
        found = re.search(r'blocks_attacks=(\{.*?_shield"\})', sword)
        assert found, (path, sword)
        text = re.sub(r"([{,])(\w+):", r'\1"\2":', found[1])
        assert json.loads(re.sub(r"(-?[\d.]+)f", r"\1", text)) == BLOCK
    for metal in ("iron", "diamond"):
        assert _crafted_sword(metal)["minecraft:blocks_attacks"] == BLOCK


def test_who_blocks_takes_half_of_the_blow_and_all_of_the_push() -> None:
    pack = _data_pack()
    worn = json.loads(pack["enchantment/recul.json"])["effects"]
    (guard,) = worn["minecraft:damage_protection"]
    assert guard["effect"]["value"] * 4 == 50  # percent
    asked = {k["condition"]: k for k in guard["requirements"]["terms"]}
    assert asked["minecraft:entity_scores"]["scores"] == {"mj_pare": {"min": 1}}
    spared = asked["minecraft:damage_source_properties"]["predicate"]["tags"]
    assert spared == [{"id": "minecraft:bypasses_armor", "expected": False}]  # a fall still hurts
    held = json.loads(pack["advancement/pare.json"])
    assert held["criteria"]["epee"]["trigger"] == "minecraft:using_item"
    assert held["rewards"]["function"] == "minijeux:duel/pare"
    # told again at each tick, and forgotten as soon as the sword is down
    assert "advancement revoke @s only minijeux:pare" in _function("duel/pare")
    assert "players set @s mj_pare 2" in _function("duel/pare")
    assert "players remove @a[scores={mj_pare=1..}] mj_pare 1" in _function("duel/tick")


def test_clicks_on_somebody_too_far_are_not_a_miss() -> None:
    """After a click in the air, the game ignores the next half second: seen from further, they
    are no longer « the air ». The blow itself still stops at three blocks."""
    for _, sword in _swords():
        far = re.search(
            r'type:"minecraft:entity_interaction_range",id:"minijeux:loin",amount:(\d+),'
            r'operation:"add_value",slot:"mainhand"',
            sword,
        )
        assert far and 3 <= int(far[1]) <= 6
        metal = sword.split("_")[0]
        assert f'id:"minecraft:base_attack_damage",amount:{SWORDS[metal]},' in sword
        assert "attack_range={max_reach:3f" in sword
    for metal in ("iron", "diamond"):
        kinds = {
            m["type"]: m["amount"] for m in _crafted_sword(metal)["minecraft:attribute_modifiers"]
        }
        assert kinds["minecraft:attack_damage"] == SWORDS[metal]
        assert kinds["minecraft:entity_interaction_range"] >= 3


def test_a_bare_hand_adds_what_it_should() -> None:
    """The arena puts it back to two, one too many: every weapon hit harder than written on it."""
    for duel in (*HALLS, "gun_game"):
        assert "attribute @s attack_damage base set 1\n" in _function(f"{duel}/rejoue"), duel


def test_a_blow_while_falling_and_running_is_critical() -> None:
    """Today only those who stopped running get one; before, a jump was enough."""
    falls = json.loads(_data_pack()["predicate/plonge.json"])["predicate"]
    assert falls["flags"] == {"is_on_ground": False, "is_sprinting": True}
    assert falls["movement"]["fall_distance"]["min"] > 0
    tick = _function("duel/tick")
    assert "as @a[tag=mj_pv,tag=!mj_pv_critique,predicate=minijeux:plonge]" in tick
    assert "as @a[tag=mj_pv_critique,predicate=!minijeux:plonge]" in tick
    assert "attack_damage modifier add minijeux:critique 0.5 add_multiplied_total" in _function(
        "duel/critique"
    )
    end = "attack_damage modifier remove minijeux:critique"
    assert end in _function("duel/critique_fin")
    for duel in (*HALLS, "gun_game"):
        assert "function minijeux:duel/critique_fin" in _function(f"{duel}/oublie")


def test_blows_sound_as_before() -> None:
    """Only the cry of who is hit: the other sounds came with the pause between two blows."""
    with zipfile.ZipFile(io.BytesIO(_players_pack())) as archive:
        sounds = json.loads(archive.read("assets/minecraft/sounds.json"))
    for name in ("strong", "weak", "nodamage", "knockback", "crit"):
        assert sounds[f"entity.player.attack.{name}"] == {"replace": True, "sounds": []}
    for path, text in _data_pack().items():  # nothing of ours may have lost its voice
        assert not [name for name in sounds if f"playsound {name} " in text], path


def test_a_sword_only_hits_the_one_in_front() -> None:
    """Without a pause, every blow would sweep all the neighbours."""
    with zipfile.ZipFile(minigames.BUNDLE) as archive:
        tag = archive.read(f"files/{DATAPACK}/data/minecraft/tags/item/swords.json")
    assert json.loads(tag) == {"replace": True, "values": []}


# What a weapon of the game adds to the single point of a bare hand
SWORDS = {"wooden": 4, "stone": 5, "iron": 6, "diamond": 7}


def test_an_axe_never_beats_the_sword_of_the_same_metal() -> None:
    """Their long pause balances them: without it, they would be the best weapons."""
    pack = _data_pack()
    harm: dict[str, set[float]] = {}
    for path, text in pack.items():
        if not re.match(r"function/bedwars(_s\d+)?/outil_hac_", path):
            continue
        for metal, rest in re.findall(r"(\w+)_axe\[(.+)\]", text):
            hit = re.search(
                r'type:"minecraft:attack_damage",id:"minecraft:base_attack_damage",amount:([\d.]+)',
                rest,
            )
            assert hit, metal  # else the one of the game: 6 to 8
            harm.setdefault(metal, set()).add(float(hit[1]))
    assert harm.keys() == SWORDS.keys()
    assert all(max(harm[metal]) < SWORDS[metal] for metal in SWORDS)


def test_only_the_towers_teach_a_recipe_and_take_it_back() -> None:
    """Elsewhere metals buy things: nobody may turn them into a sword."""
    assert "execute in minijeux:arenes run gamerule limited_crafting true" in _function(
        "construire"
    )
    taught = {path for path, text in _data_pack().items() if "recipe give" in text}
    assert taught == {f"function/{room}/neuf.mcfunction" for room in HALLS if "towers" in room}
    known = re.findall(r"^recipe give @s (\S+)$", _function("towers/neuf"), re.M)
    assert "minecraft:iron_sword" in known
    given_back = re.findall(r"^recipe take @s (\S+)$", _function("towers/rend"), re.M)
    assert given_back == known
    assert "function minijeux:towers/rend" in _function("towers/oublie")


def _vanilla(path: str) -> Any:
    """A file of the data pack over the game's own."""
    with zipfile.ZipFile(minigames.BUNDLE) as archive:
        return json.loads(archive.read(f"files/{DATAPACK}/data/minecraft/{path}.json"))


def test_what_is_crafted_in_the_towers_can_be_used() -> None:
    """In adventure mode, a pickaxe without its marks would break nothing."""
    known = re.findall(r"^recipe give @s minecraft:(\S+)$", _function("towers/neuf"), re.M)
    assert len(known) == len(set(known)) > 10
    for name in known:
        result = _vanilla(f"recipe/{name}")["result"]
        assert result["id"] == f"minecraft:{name}"
        assert result["components"]["minecraft:can_break"] == [{"blocks": "#minijeux:posable"}]
    # without a pause between two blows, it would beat the sword of the same metal
    assert not [name for name in known if name.endswith("_axe")]


def test_a_sword_can_still_be_enchanted() -> None:
    """The tag of the swords is empty, and the enchanting table looks for them there."""
    for kind in ("melee_weapon", "durability"):
        tag = _vanilla(f"tags/item/enchantable/{kind}")
        assert "#minijeux:epees" in tag["values"]
        assert not tag.get("replace")


def test_the_light_of_a_vine_comes_back() -> None:
    """A right click picks its berries, even where nothing can be broken."""
    pack = _data_pack()
    assert "berries=true" in pack["function/hikabrain/repare_ici.mcfunction"]
    # where they are many they are structures, laid from the middle of each room
    for duel in ("bedwars", "rush", "towers", "banniere"):
        mended = pack[f"function/{duel}/repare_ici.mcfunction"]
        assert len(mended.splitlines()) < 600
        lit = 0
        drawn = {tuple(box[:3]) for box, block in _drawn(duel) if "berries=true" in block}
        for name, x, y, z in re.findall(
            r"^place template minijeux:(repare/\w+) ~(\S*) (\S+) (\S+) none none 1.0 0 strict$",
            mended,
            re.M,
        ):
            piece = structure(name)
            berries = [
                k
                for k, state in enumerate(piece["palette"])
                if state.get("Properties", {}).get("berries") == "true"
            ]
            corner = int(x or 0), int(y), int(z)
            for block in piece["blocks"]:
                if block["state"] in berries:
                    lit += 1
                    at = tuple(p + q for p, q in zip(corner, block["pos"], strict=True))
                    assert at in drawn, (duel, at)
        assert lit > 40, duel
    # those of the lobby are a structure: 3,500 commands would stay in memory for them
    laid = re.search(
        r"place template minijeux:(vignes) (\S+) (\S+) (\S+) none none 1.0 0 strict$",
        _function("vignes"),
        re.M,
    )
    assert laid
    held = structure(laid[1])
    assert len(held["blocks"]) > 3000
    assert all(entry["Properties"]["berries"] == "true" for entry in held["palette"])
    assert "function minijeux:vignes" in _function("sons")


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
    size: int  # of the teams they came for
    seed: int = 0
    evening: bool = False  # everybody plays, whatever the size
    scores: dict[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.dice = random.Random(self.seed)  # noqa: S311 - a team draw, not a secret
        self.teams = list(self.wishes)
        self.pack = _data_pack()
        self.scores |= _constants()
        self.scores |= {f"#{self.duel}_mode": self.size, f"#{self.duel}_libre": int(self.evening)}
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
            "*=": lambda: before * value,
            "/=": lambda: before // value,
            "%=": lambda: before % value,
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
    for seed in range(400):
        size, evening = dice.randint(1, MODES[duel]), dice.random() < 0.3
        count = dice.randint(1, 20 if evening else size * DUELS[duel])
        wish = dice.choice(((0,), (0, 1, 2), (0, 0, 0, 1), tuple(range(DUELS[duel] + 1))))
        wishes = [dice.choice(wish) for _ in range(count)]
        draw = Draw(duel, wishes, size, seed, evening)
        sizes = Counter(draw.teams)
        assert 0 not in sizes, wishes  # everybody has one
        playing = {n for n in range(1, 5) if draw.scores.get(f"#{duel}_en_{n}")}
        assert playing == set(sizes), wishes  # and no team without a player
        friends = len(set(wishes)) == 1 and wishes[0] > 0
        together = count == 1 or (friends and not evening and count <= size)
        assert draw.scores.get(f"#{duel}_seul", 0) == int(together), wishes
        if together:
            assert len(sizes) == 1
            continue
        half = (count + 1) // 2 if evening else min((count + 1) // 2, size)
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


# --------------------------------------------------------------------------- the rooms


def test_a_room_has_the_number_the_app_knows() -> None:
    """The console says « Bob has 14 [mj_lieu] »: both sides must mean the same place."""
    bundle = minigames_bundle()
    arenas = [*(game.id for game in bundle.games), *(room for room, _ in bundle.rooms)]
    assert [game for _, game in bundle.rooms] == [
        *(duel for duel in DUELS for _ in range(ROOMS[duel] - 1)),
        *(game for game in MAPS for _ in range(MAPS[game] - 1)),
    ]
    assert [arena for arena in arenas if arena in HALLS] == HALLS
    places = set()
    for number, arena in enumerate(arenas, 1):
        events = _settings(f"ArenaSpleef/arenas/{arena}.yml")["events"]
        assert f"scoreboard players set %player% mj_lieu {number};" in str(events["on-join"])
        assert f"scoreboard players set %player% mj_lieu {100 + number};" in str(
            events["on-spectate"]
        )
        places.add(re.findall(r"tp @s (\S+)", _function("spectre/rappel"))[number - 1])
    assert len(places) == len(arenas)


def test_the_rooms_of_a_game_only_differ_by_their_place() -> None:
    """The same rules everywhere: nothing of a room may point at another one."""
    pack = _data_pack()
    middle = {
        hall: int(found[1])
        for hall in HALLS
        if (found := re.search(r"positioned (\d+|-\d+) 0 0 run", _function(f"{hall}/repare")))
    }
    numbers = re.compile(r"(?<![\w.#])-?\d+(?:\.\d+)?")
    for hall in HALLS:
        base = hall.split("_s")[0]
        if hall == base:
            continue
        names = {path.split("/", 2)[2] for path in pack if path.startswith(f"function/{base}/")}
        others = {path.split("/", 2)[2] for path in pack if path.startswith(f"function/{hall}/")}
        assert names - others == {"repare_ici.mcfunction"}
        assert others <= names
        for name in others:
            first = re.sub(r"mj_lieu=\d+", "", pack[f"function/{base}/{name}"])
            mine = re.sub(r"mj_lieu=\d+", "", pack[f"function/{hall}/{name}"]).replace(hall, base)
            assert numbers.sub("", first) == numbers.sub("", mine), (hall, name)
            for a, b in zip(numbers.findall(first), numbers.findall(mine), strict=True):
                moved = round(float(b) - float(a), 3)
                assert moved in (0, middle[hall] - middle[base]), (hall, name, a, b)


@pytest.mark.parametrize("duel", DUELS)
def test_each_size_of_the_window_leads_to_a_room(duel: str) -> None:
    number = [game.id for game in minigames_bundle().games].index(duel) + 1
    asked = {
        int(order[1])
        for button in _window(duel)["items"].values()
        for order in [re.search(r"trigger mj_mode set (\d+)", str(button))]
        if order
    }
    sizes = range(1, MODES[duel] + 1)
    assert asked == {10 * number + what for what in (*sizes, 9)}
    assert (
        f"if score #r mj_n matches {number} run function minijeux:salon/{duel}/demande"
        in _function("salon/demande")
    )
    halls = [hall for hall in HALLS if hall.split("_s")[0] == duel]
    for size in sizes:
        looked = _function(f"salon/{duel}/joue_{size}")
        assert all(f"function minijeux:salon/{duel}/va_{hall}" in looked for hall in halls)
        for hall in halls:
            assert f"scoreboard players set #{hall}_cap mj_n {size * DUELS[duel]}" in _function(
                f"{hall}/mode_{size}"
            )


@pytest.mark.parametrize("duel", DUELS)
def test_an_evening_seats_everybody(duel: str) -> None:
    """Up to a full server, with teams as small as the rooms allow."""
    lines = [
        line
        for line in _function(f"salon/{duel}/repartit").splitlines()
        if line.startswith(("scoreboard players", "execute if score")) and " function " not in line
    ]
    for count in range(1, 21):
        draw = Draw(duel, [0], 1)
        draw.scores["#rep_n"] = count
        for line in lines:
            if not line.startswith("execute if score #rep_n mj_n matches 0"):
                draw.command(line, None)
        rooms, size = draw.scores["#rep_k"], draw.scores["#rep_z"]
        assert 1 <= rooms <= ROOMS[duel]
        assert 1 <= size <= MODES[duel]
        assert rooms * size * DUELS[duel] >= count, (count, rooms, size)
        assert count == 1 or count // rooms >= 2, (count, rooms)  # nobody alone in a room


class Forge(Draw):
    """Runs the forge of a team, second after second: what falls, and where."""

    def __init__(self, hall: str, team: int) -> None:
        self.duel, self.team, self.teams = hall, team, []
        self.pack, self.scores = _data_pack(), dict(_constants())
        self.fallen: Counter[tuple[str, tuple[float, ...]]] = Counter()
        self.floor: dict[tuple[int, ...], str] = {}

    def seconds(
        self, count: int, players: int, size: int | None = None, level: int = 0
    ) -> dict[str, dict[Any, int]]:
        """What falls meanwhile: for each metal, how many at each place. size: of the teams of a
        real game, else it is a training."""
        self.fallen.clear()
        self.scores[f"#{self.duel}_seul"] = int(size is None)
        self.scores[f"#{self.duel}_taille"] = size or 4
        self.scores[f"#{self.duel}_nb_{self.team}"] = players
        self.scores[f"#{self.duel}_fo_{self.team}"] = level
        for _ in range(count):
            self.run(f"forge_{self.team}")
        found: dict[str, dict[Any, int]] = {}
        for (coin, spot), number in self.fallen.items():
            found.setdefault(coin, {})[spot] = number
        return found

    def command(self, line: str, me: int | None) -> bool:
        if called := re.fullmatch(rf"function minijeux:{self.duel}/(\w+)", line):
            self.run(called[1])
            return False
        return super().command(line, me)

    def execute(self, line: str, me: int | None) -> bool:
        place = r"in minijeux:arenes positioned (\S+) (\S+) (\S+) run function minijeux:duel/pile "
        if fall := re.match(place + r'\{tag:"mj_pile_(\w+)"', line):
            x, y, z = (float(fall[k]) for k in (1, 2, 3))
            self.fallen[fall[4], (x, y, z)] += self.scores["#k"]
            self.scores["#k"] = 0  # the pile uses it up
            return False
        if block := re.match(r"in minijeux:arenes run setblock (\S+) (\S+) (\S+) (\S+)", line):
            self.floor[int(block[1]), int(block[2]), int(block[3])] = block[4]
            return False
        return super().execute(line, me)


FORGES = {  # what a pile gives in a minute
    "bedwars": {"fer": 60, "or": 10},
    "rush": {"bronze": 60, "fer": 6, "or": 1},
    "tours": {"fer": 30, "or": 4},
}


@pytest.mark.parametrize("hall", [hall for hall in HALLS if hall.split("_s")[0] in FORGES])
def test_there_is_iron_and_gold_for_each_player_of_a_full_team(hall: str) -> None:
    """As many piles as players, far enough for nobody to take from two, each as fast as alone."""
    game = hall.split("_s")[0]
    near = float(re.findall(r"distance=\.\.([\d.]+)", _function("duel/pile"))[0])
    zones = [
        [int(v) for v in zone.split()]
        for zone in re.findall(r"^fill (.+) air replace", _function(f"{hall}/degage"), re.M)
    ]
    for team in range(1, DUELS[game] + 1):
        everywhere: set[tuple[float, float, float]] = set()
        for players in range(1, 6):
            forge = Forge(hall, team)
            fell = forge.seconds(60, players, players)
            assert {coin: set(there.values()) for coin, there in fell.items()} == {
                coin: {number} for coin, number in FORGES[game].items()
            }
            [spots] = {frozenset(there) for there in fell.values()}
            assert len(spots) == players
            for a, b in product(spots, spots):
                assert a == b or math.dist(a, b) > 2  # one takes from 1.4 blocks around
            marked = {k for k, block in forge.floor.items() if block == "raw_gold_block"}
            assert marked == {(int(x // 1), int(y) - 1, int(z // 1)) for x, y, z in spots}
            everywhere |= spots
        for x, y, z in everywhere:  # nobody walls up the one of a friend
            assert any(
                a <= x < d + 1 and b <= y <= e and c <= z < f + 1 for a, b, c, d, e, f in zones
            )
        for a, b in product(everywhere, everywhere):  # a pile never feeds the one of another layout
            assert a == b or math.dist(a, b) > near


@pytest.mark.parametrize("duel", FORGES)
def test_the_ground_of_a_forge_comes_back_when_its_piles_move(duel: str) -> None:
    drawn = {
        (x, y, z): _name(block)
        for (x1, y1, z1, x2, y2, z2), block in _drawn(duel)
        for x in range(x1, x2 + 1)
        for y in range(y1, y2 + 1)
        for z in range(z1, z2 + 1)
    }
    middle = int(re.findall(r"positioned (-?\d+) 0 0 run", _function(f"{duel}/repare"))[0])
    for team in range(1, DUELS[duel] + 1):
        for x, y, z, block in re.findall(
            r"^execute in minijeux:arenes run setblock (\S+) (\S+) (\S+) (\S+)$",
            _function(f"{duel}/tas_{team}"),
            re.M,
        ):
            assert _name(block) == drawn[int(x) - middle, int(y), int(z)], (x, y, z)


@pytest.mark.parametrize("duel", FORGES)
def test_every_base_gives_as_much_whoever_plays_there(duel: str) -> None:
    """Else a player alone against four could never catch up with who takes the four piles."""
    for size in range(1, 5):
        for players in range(1, size + 1):
            fell = Forge(duel, 1).seconds(60, players, size)
            assert {coin: list(there.values()) for coin, there in fell.items()} == {
                coin: [number] * size for coin, number in FORGES[duel].items()
            }
    fell = Forge(duel, 1).seconds(60, 8, 8)
    assert {len(there) for there in fell.values()} == {5}  # an evening: there is no more room
    assert f"scoreboard players set #{duel}_tas_1 mj_n 0" in _function(f"{duel}/remise")


def test_what_the_smith_sells_is_for_every_pile() -> None:
    better = Forge("bedwars", 1).seconds(10, 1, 4, level=2)["fer"]
    assert list(better.values()) == [20] * 4


@pytest.mark.parametrize("duel", FORGES)
def test_a_training_counts_its_players(duel: str) -> None:
    """A best time may not depend on the size of the room one trains in."""
    forge = Forge(duel, 1)
    for players in (1, 3):
        assert {len(there) for there in forge.seconds(60, players).values()} == {players}


def test_an_explosion_never_reaches_another_room() -> None:
    """Cleaning a room leaves the powder of the others alone, and no two players share a number."""
    for hall in HALLS:
        kills = [line for line in _function(f"{hall}/nettoie").splitlines() if "run kill" in line]
        assert kills and all(re.search(r"[\[,]x=-?\d+,", line) for line in kills)
        assert "scoreboard players add #pv_id mj_n 1" in _function(f"{hall}/neuf")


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
    return drawing(duel)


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
        assert bridge == {"sandstone"}
        assert all(block in _function("hikabrain/repare_ici") for block in bridge)
        used -= bridge
    assert used & placed == set()
    assert used - kept == set()  # what an explosion spares


def test_nobody_passes_under_the_bridge_of_hikabrain() -> None:
    """As on the maps of old: a full wall, down to where one is lost."""
    drawn = list(_drawn("hikabrain"))
    for (x1, y1, z1, x2, y2, z2), block in drawn:  # and nothing to land on beside it
        if block != "air" and y1 < 99 and x1 <= 14 and x2 >= -14 and z1 <= 6 and z2 >= -6:
            assert z1 == z2 == 0, (x1, y1, z1, x2, y2, z2, block)
    solid = {
        (x, y): _name(block)
        for (x1, y1, z1, x2, y2, z2), block in drawn
        if z1 <= 0 <= z2 and _solid(block)
        for x in range(max(x1, -21), min(x2, 21) + 1)
        for y in range(max(y1, 88), min(y2, 99) + 1)
    }
    assert [(x, y) for x in range(-21, 22) for y in range(88, 100) if (x, y) not in solid] == []
    assert {solid[x, y] for x in range(-14, 15) for y in range(88, 99)} == {"sandstone"}


def test_the_bridge_of_hikabrain_is_a_single_straight_line() -> None:
    """One block wide from one side to the other: no platform where to rest in the middle."""
    way = {
        (x, z): _name(block)
        for (x1, y, z1, x2, top, z2), block in _drawn("hikabrain")
        if y == top == 99
        and max(abs(x1), abs(x2)) <= 16
        and max(abs(z1), abs(z2)) < 7  # between the walls
        for x in range(x1, x2 + 1)
        for z in range(z1, z2 + 1)
    }
    assert set(way) == {(x, 0) for x in range(-16, 17)}
    middle = way.pop((0, 0))
    assert set(way.values()) == {"sandstone"}
    assert middle not in _tag("posable")  # a mark that always stays, as the obsidian of old


@pytest.mark.parametrize(
    "hall", [hall for hall in HALLS if not hall.startswith(("peinture", "banniere"))]
)
def test_a_block_placed_where_nothing_may_stand_goes_at_once(hall: str) -> None:
    """On the next tick, not with the cleaning of each second, and its owner has it back."""
    told = json.loads(_data_pack()["advancement/pose.json"])
    (placed,) = told["criteria"].values()
    assert placed["trigger"] == "minecraft:placed_block"
    assert told["rewards"]["function"] == "minijeux:duel/pose"
    noted = _function("duel/pose")
    assert "advancement revoke @s only minijeux:pose" in noted
    assert "scoreboard players set @s mj_pose 1" in noted
    calls = [
        line
        for line in _function("tick").splitlines()
        if line.endswith(f"run function minijeux:{hall}/pose")
    ]
    assert len(calls) == 1
    assert "scores={mj_pose=1..}" in calls[0]
    zones = re.findall(r"^fill (.+) air replace", _function(f"{hall}/degage"), re.M)
    assert zones
    lines = _function(f"{hall}/pose").splitlines()
    for zone in zones:  # the same places as the cleaning
        assert any(f'/reprend {{ou:"{zone}",' in line for line in lines), zone
    back = _function("duel/reprend")
    for block in _tag("posable"):
        assert f"$execute store result score #a mj_n run fill $(ou) air replace {block}" in back
        assert re.search(
            rf"^\$execute if score #a mj_n matches 1\.\. run give @s {block}\[", back, re.M
        )
    # the cleaning waits for it: else, once a second, it would take the block and give nothing back
    waits = [
        line
        for line in "\n".join(_data_pack().values()).splitlines()
        if line.endswith(f"in minijeux:arenes run function minijeux:{hall}/degage")
    ]
    assert len(waits) == 1
    assert f"unless entity @a[tag=mj_{hall},scores={{mj_pose=1..}}]" in waits[0]


def test_a_lit_tnt_only_harms_where_it_belongs() -> None:
    """The arenas let TNT be lit for Rush: anywhere else, a lit one is taken away."""
    lit = _function("duel/allume").splitlines()
    owner = next(k for k, line in enumerate(lit) if "on origin" in line)
    gone = next(k for k, line in enumerate(lit) if line.endswith("run return run kill @s"))
    assert owner < gone < lit.index("tag @s add mj_brise")
    tick = _function("tick")
    assert "as @e[type=tnt,tag=!mj_mine] at @s run function minijeux:duel/allume" in tick


def test_only_tnt_takes_a_bed_in_rush() -> None:
    for team in (1, 2):
        blown = _function(f"rush/saute_lit_{team}")
        assert f"function minijeux:rush/casse_{team}" in blown  # whoever lit it gets the credit
    beds = {name for name in _tag("cassable") if name.endswith("_bed")}
    assert beds
    assert not beds & (_tag("posable") | _tag("carte_sans_lits"))
    for path, text in _data_pack().items():
        if re.match(r"function/rush(_s\d+)?/", path):
            assert "#minijeux:cassable" not in text, path  # no hand can break a bed there


def test_a_pool_takes_nobody_just_after_a_point() -> None:
    for team, other in ((1, 2), (2, 1)):
        lines = _function(f"towers/plonge_{team}").splitlines()
        closed = next(k for k, line in enumerate(lines) if f"#towers_clos_{other} mj_n" in line)
        assert lines[closed].endswith("run return 0")
        assert closed < lines.index(f"function minijeux:towers/point_{team}")
        assert any(line.endswith(f"function minijeux:towers/ferme_{other}") for line in lines)
    assert "function minijeux:towers/bassins" in _function("towers/horloge")


def test_the_chests_of_the_towers_are_the_same_on_both_sides() -> None:
    """And they only get what is missing."""
    found = re.findall(
        r"unless items block (\S+ \S+ \S+) (container\.\d+) \* run item replace block (\S+ \S+ \S+)"
        r" (container\.\d+) with (.+)$",
        _function("towers/coffres"),
        re.M,
    )
    chests: dict[str, list[tuple[str, str]]] = {}
    for spot, slot, same_spot, same_slot, thing in found:
        assert (spot, slot) == (same_spot, same_slot)
        chests.setdefault(spot, []).append((slot, thing))
    sides = list(chests.values())
    assert len(sides) == 8
    assert sides[:4] == sides[4:]


def test_the_towers_hold_enough_for_a_whole_team() -> None:
    """As much for each two players of a team, in the chests and in the pagodas."""
    for size, players, share in (
        (1, 2, 1),
        (2, 4, 1),
        (3, 6, 2),
        (4, 5, 2),
        (5, 10, 3),
        (9, 18, 3),
    ):
        for training in (False, True):
            forge = Forge("towers", 1)
            forge.scores |= {"#towers_taille": size, "#towers_seul": int(training), "#n": players}
            forge.run("doses")
            wanted = min(3, (players + 1) // 2) if training else share
            assert forge.scores["#towers_doses"] == wanted, (size, players, training)
    lines = re.findall(
        r"^execute (?:if score #towers_doses mj_n matches (\d)\.\. )?in minijeux:arenes"
        r" unless items block (\S+ \S+ \S+) container\.(\d+) \* run .* with (.+) (\d+)$",
        _function("towers/coffres"),
        re.M,
    )
    assert len(lines) == len(_function("towers/coffres").splitlines()) - 1
    slots = [(spot, slot) for _, spot, slot, _, _ in lines]
    assert len(set(slots)) == len(slots) and all(0 <= int(slot) < 27 for _, slot in slots)
    stock: dict[int, Counter[str]] = {1: Counter(), 2: Counter(), 3: Counter()}
    for dose, _, _, thing, count in lines:
        stock[int(dose or 1)][thing] += int(count)
    assert stock[1] == stock[2] == stock[3]
    opening = _function("towers/ouverture").splitlines()
    assert opening.index("function minijeux:towers/doses") < opening.index(
        "function minijeux:towers/coffres"
    )
    for coin in ("fer", "lapis", "xp", "or", "diamant"):
        falls = _function(f"towers/tombe_{coin}")
        assert "scoreboard players operation #k mj_n = #towers_doses mj_n" in falls
        assert "scoreboard players set #k mj_n 1\n" not in falls


def _solid(block: str) -> tuple[float, float] | None:
    """From where to where a block stops a player, in its cube; rather too much than too little."""
    name = _name(block)
    soft = ("petals", "grass", "fern", "banner", "carpet", "vines", "roots", "candle", "lightning")
    if name in ("air", "water") or (name != "grass_block" and any(word in name for word in soft)):
        return None
    if name.endswith(("fence", "_wall")):
        return 0, 1.5
    if name.endswith("_slab"):
        return (0.5, 1) if "type=top" in block else (0, 0.5)
    if name == "lantern":
        return (0, 0.625) if "hanging=true" in block else (0, 0.5625)
    return (0, 0.875) if name == "chest" else (0, 1)


def _walked(duel: str, start: tuple[int, float, int]) -> set[tuple[int, float, int]]:
    """Where a player of 1.8 blocks goes from there without a jump, a fall nor a block placed."""
    blocks: dict[tuple[int, int, int], str] = {}
    for (x1, y1, z1, x2, y2, z2), block in _drawn(duel):
        for x in range(x1, x2 + 1):
            for y in range(y1, y2 + 1):
                for z in range(z1, z2 + 1):
                    blocks[x, y, z] = block

    @cache
    def solid(x: int, y: int, z: int) -> tuple[float, float] | None:
        return _solid(blocks.get((x, y, z), "air"))

    def free(x: int, z: int, feet: float) -> bool:
        return not any(
            (part := solid(x, y, z)) and y + part[0] < feet + 1.8 and y + part[1] > feet
            for y in range(int(feet) - 1, int(feet) + 3)
        )

    seen, todo = {start}, [start]
    while todo:
        x, feet, z = todo.pop()
        for to_x, to_z in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
            for y in range(int(feet) - 2, int(feet) + 1):
                part = solid(to_x, y, to_z)
                spot = (to_x, y + part[1] if part else 0, to_z)
                if not part or spot in seen or abs(spot[1] - feet) > 0.6:
                    continue
                high = max(feet, spot[1])  # astride both, on the higher one
                if free(x, z, high) and free(to_x, to_z, high):
                    seen.add(spot)
                    todo.append(spot)
    return seen


def test_one_walks_everywhere_in_the_towers() -> None:
    """Every floor of each pagoda, up and down the ramps, and all of each base, down to its pool."""
    for z in (-24, 0, 24):
        floors = [(0, y, z) for y in (96, 101, 106)]
        reached = _walked("towers", floors[0])
        assert [spot for spot in floors if spot not in reached] == []
    for side in (-1, 1):
        reached = _walked("towers", (side * 76, 101, 0))
        assert any(abs(x - side * 98) == 3 and feet == 101 for x, feet, _ in reached)
        for z in (-24, 0, 24):  # the end of the three piers
            assert (side * 30, 101 - side * -5 * ((z > 0) - (z < 0)), z) in reached


def test_players_build_the_bridges_of_the_towers() -> None:
    """Nothing links a base to a pagoda, and what one holds after a death is enough to cross."""
    for side in (-1, 1):
        reached = _walked("towers", (side * 76, 101, 0))
        assert min(abs(x) for x, _, _ in reached) == 30
    full = {
        x
        for (x1, y1, z1, x2, y2, z2), _ in _drawn("towers")
        if y1 <= 100 <= y2 and z1 <= 0 <= z2
        for x in range(x1, x2 + 1)
    }
    gap = [x for x in range(-30, 0) if x not in full]
    assert gap == list(range(gap[0], gap[-1] + 1))
    [held] = {
        int(k) for k in re.findall(r"stained_glass\[.*\] (\d+)$", _function("towers/dote"), re.M)
    }
    assert 15 <= len(gap) <= held - 5


def test_the_way_of_hikabrain_is_closed_on_both_sides() -> None:
    """Walls higher than one can jump from the last block allowed, and nothing holds behind them."""
    wall: set[tuple[int, int, int]] = set()
    for (x1, y1, z1, x2, y2, z2), block in _drawn("hikabrain"):
        if _solid(block):
            wall |= {
                (x, y, z)
                for z in (-7, 7)
                if z1 <= z <= z2
                for x in range(max(x1, -20), min(x2, 20) + 1)
                for y in range(max(y1, 99), min(y2, 107) + 1)
            }
    assert len(wall) == 2 * 41 * 9
    zones = re.findall(r"^fill (.+) air replace", _function("hikabrain/degage"), re.M)
    boxes = [tuple(map(int, zone.split())) for zone in zones if "~" not in zone]
    middle = (min(box[0] for box in boxes) + max(box[3] for box in boxes)) // 2
    for z in (-8, 8):
        assert any(
            x1 <= middle - 20 and x2 >= middle + 20 and y1 <= 88 and y2 >= 105 and z1 <= z <= z2
            for x1, y1, z1, x2, y2, z2 in boxes
        )


def test_an_explosion_goes_through_the_air() -> None:
    """It spares what the maps are made of; counted as such, the air would stop it at once."""
    kept, placed = _tag("carte"), _tag("posable")
    assert "air" not in kept
    assert {name for name in placed if "glass" in name} | {"obsidian"} == placed & kept
    assert kept - _tag("carte_sans_lits") == {name for name in kept if name.endswith("_bed")}
    for name, spared in (("tnt", "carte"), ("boule", "carte"), ("tnt_brise", "carte_sans_lits")):
        blast = json.loads(_data_pack()[f"enchantment/{name}.json"])["effects"]["minecraft:tick"]
        assert blast[0]["effect"]["immune_blocks"] == f"#minijeux:{spared}"


def test_the_falls_and_the_beacons_of_the_castles_work() -> None:
    """Falling water flows away unless it is placed as it is; a beacon needs its floor of iron."""
    blocks = list(_drawn("tours"))
    falls = [block for _, block in blocks if block.startswith("water[level=")]
    assert len(falls) >= 4
    assert all(block.endswith(" strict") for block in falls)
    iron = {
        (x, y, z)
        for (x1, y1, z1, x2, y2, z2), block in blocks
        if _name(block) == "iron_block"
        for x, y, z in product(range(x1, x2 + 1), range(y1, y2 + 1), range(z1, z2 + 1))
    }
    beacons = [box for box, block in blocks if _name(block) == "beacon"]
    assert len(beacons) == 2
    for x, y, z, *_ in beacons:
        assert {(x + a, y - 1, z + b) for a in (-1, 0, 1) for b in (-1, 0, 1)} <= iron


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
    assert all(len(set(names)) == 1 for names in rows.values())  # two rows for many games
    assert list(dict.fromkeys(names[0] for names in rows.values())) == list(bundle.categories)
    assert list(rows) == sorted(rows)
    every = [look["slot"] for looks in _looks().values() for look in looks[:1]]
    assert len(set(every)) == len(bundle.games) == 25


def test_the_compass_is_one_straight_grid() -> None:
    """The games of a category start under those of the one above, their name beside them."""
    items = _window("jeux")["items"]
    names = [item["slots"] for key, item in items.items() if key.startswith("quartier_")]
    assert len(names) == 5
    used: set[int] = set()
    for spans, category in zip(names, minigames_bundle().categories, strict=True):
        lines = sorted({slot // 9 for slot in spans})
        assert sorted(spans) == [9 * line + k for line in lines for k in range(3)]
        slots = sorted(
            looks[0]["slot"]
            for game, looks in _looks().items()
            if next(g for g in minigames_bundle().games if g.id == game).category == category
        )
        assert sorted({slot // 9 for slot in slots}) == lines
        used.update(lines)
        rows = [[slot % 9 for slot in slots if slot // 9 == line] for line in lines]
        assert all(row == list(range(3, 3 + len(row))) for row in rows)
        assert len(rows[0]) - len(rows[-1]) <= 1  # shared between two rows, never a tail
    assert used == set(range(6))


def test_the_compass_says_how_many_a_side() -> None:
    items = _window("jeux")["items"]
    for duel, teams in DUELS.items():
        lore = " ".join(items[f"{duel}_0"]["item"]["lore"])
        for size in range(1, MODES[duel] + 1):
            assert "v".join([str(size)] * teams) in lore
    for game in minigames_bundle().games:
        assert "coop" not in game.description


def test_the_compass_shows_who_is_there() -> None:
    """Its numbers are those of the same game in the data pack."""
    told = dict(
        re.findall(
            r"a\.n(\d+) int 1 run scoreboard players get #(\w+)_tout mj_n", _function("jeux")
        )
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
            if game in DUELS:  # first how many a side
                number = [game.id for game in minigames_bundle().games].index(game) + 1
                assert clicks["LEFT"] == f"trigger mj_mode set {number}8"
                assert clicks["RIGHT"] == f"trigger mj_mode set {number}9"
                continue
            if game in MAPS:  # first the map
                number = [game.id for game in minigames_bundle().games].index(game) + 1
                assert clicks["LEFT"] == f"trigger mj_carte set {200 + number}"
                assert clicks["RIGHT"] == f"trigger mj_carte set {300 + number}"
                continue
            if game in ("hanako", "kamikakushi", "telephone", "imposteur"):  # first the places left
                number = [game.id for game in minigames_bundle().games].index(game) + 1
                assert clicks["LEFT"] == f"trigger mj_carte set {number}"
            else:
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
    bundle = minigames_bundle()
    arenas = [*(game.id for game in bundle.games), *(room for room, _ in bundle.rooms)]
    assert plain == {"mj_quitter.yml", "mj_lg_ferme.yml"} | {
        *(f"mj_entrer_{arena}.yml" for arena in arenas),
        *(f"mj_voir_{arena}.yml" for arena in arenas),
        *(f"mj_lancer_{arena}.yml" for arena in arenas),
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


def _characters() -> list[str]:
    """What the lobby and the shops summon."""
    lines = {
        line[line.index("summon mannequin") :]
        for name, text in _data_pack().items()
        if name.endswith(".mcfunction")
        for line in text.splitlines()
        if "summon mannequin" in line
        # a victim, a winner: a player's own look; a dummy; the games that frighten: other tests
        and not re.search("mj_mu_ent|mj_im_ent|mj_podium_|mj_gg_paille|mj_hn_ent|mj_km_ent", line)
    }
    return sorted(lines)


def test_each_character_wears_what_the_players_pack_holds() -> None:
    """A missing picture would show a pink and black character."""
    pack = _players_pack()
    assert len(pack) < 3_500_000  # what the guide and the creation page promise
    with zipfile.ZipFile(io.BytesIO(pack)) as archive:
        held = set(archive.namelist())
        characters = _characters()
        assert characters
        for line in characters:
            skin = re.search(r'texture:"minijeux:([^"]+)"', line)
            assert skin, line
            path = f"assets/minijeux/textures/{skin[1]}.png"
            width, height = struct.unpack(">II", archive.read(path)[16:24])
            assert (width, height) == (64, 64), path  # the size of a skin
            for item in re.findall(r'"minecraft:item_model":"minijeux:([^"]+)"', line):
                look = json.loads(archive.read(f"assets/minijeux/items/{item}.json"))
                model = look["model"]["model"].removeprefix("minijeux:")
                assert f"assets/minijeux/models/{model}.json" in held


def test_a_character_looks_at_who_comes_near_and_turns_back() -> None:
    assert all("mj_pnj" in line and "Invulnerable:1b" in line for line in _characters())
    look = _function("pnj/regarde")
    assert "distance=..6" in look
    assert "pnj/suit" in look
    assert "pnj/repos" in look
    assert "rotate @s" in _function("pnj/suit")
    assert "mj_yaw" in _function("pnj/repos")


def test_a_duel_has_no_second_hand() -> None:
    """A right click blocks with a sword, so blocks held in the other hand could not be placed.
    There was no such hand before 1.9: whatever comes in it goes back to the inventory."""
    (rule,) = [line for line in _function("duel/tick").splitlines() if "offhand" in line]
    assert "@a[tag=mj_pv,tag=!mj_gg_cible]" in rule  # the rockets of Gun Game are held there
    assert rule.endswith("if items entity @s weapon.offhand * run function minijeux:duel/gauche")
    *_, taken = _function("duel/gauche_vers").splitlines()
    assert taken == "item replace entity @s weapon.offhand with air"
    back = _function("duel/gauche").splitlines()
    assert all(re.match(r"execute unless items entity @s \S+ \* run return run ", x) for x in back)
    assert "weapon.mainhand" in back[0]  # just swapped: at once in the hand again
    slots = [
        int(k)
        for line in back
        for k in re.findall(r"unless items entity @s container\.(\d+)", line)
    ]
    assert sorted(slots) == list(range(36))
    for hall in HALLS:
        kit = _data_pack().get(f"function/{hall}/dote.mcfunction", "")
        assert "weapon.offhand" not in kit, hall
    assert "inventory.0 with minecraft:sandstone" in _function("hikabrain/dote").replace(
        "with sandstone", "with minecraft:sandstone"
    )
