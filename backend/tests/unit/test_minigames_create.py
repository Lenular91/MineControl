"""Creating a minigames server: Paper, five pinned plugins, their settings and
the data pack that draws the lobby (ADR 0053)."""

import gzip
import io
import json
import math
import re
import shutil
import struct
import zipfile
from collections import Counter
from collections.abc import Iterator
from dataclasses import replace
from functools import cache
from itertools import groupby, product
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient
from test_mod_install import Modrinth
from test_mod_install import created as created  # fixtures
from test_mod_install import modrinth as modrinth
from test_performance_mods import _published
from test_plugin_install import _plugin_bytes
from test_processes import World
from test_server_create_api import Setup, _create, _wait
from test_server_create_api import setup as setup
from test_server_export import _backup
from test_server_import import _import, _package
from test_worlds import LEVEL

from minecontrol.api.deps import get_lifecycle
from minecontrol.db.models import InstalledPlugin
from minecontrol.services import minigames, minigames_evening
from minecontrol.services.downloads import rename_with_retry
from minecontrol.services.errors import ConflictError
from minecontrol.services.lifecycle import ServerStatus, StatusView
from minecontrol.services.minigames import (
    DATAPACK,
    MinigamesBundle,
    SettingsPatch,
    minigames_bundle,
    patch_settings,
)
from minecontrol.services.server_import import ImportPhase
from minecontrol.services.server_package import PackageSettings
from minecontrol.services.server_properties import read_properties, update_properties


def _shipped(bundle: MinigamesBundle, project_id: str) -> dict[str, str]:
    """Settings files holding every parent the bundle's changes expect."""
    files: dict[str, str] = {}
    for patch in bundle.patches:
        if patch.project_id != project_id:
            continue
        settings: dict[str, Any] = {"kept": "by the plugin"}
        for keys in [*(keys for keys, _ in patch.set), *patch.remove]:
            node = settings
            for key in keys[:-1]:
                node = node.setdefault(key, {})
            node[keys[-1]] = "default"
        files[patch.member] = yaml.safe_dump(settings)
    return files


@pytest.fixture
def games(created: Modrinth, monkeypatch: pytest.MonkeyPatch) -> Modrinth:
    """The five plugins on Modrinth, each with a newer version than the tested one."""
    bundle = replace(minigames_bundle(), minecraft_version="26.3")  # the catalogue fake's
    monkeypatch.setattr(minigames, "minigames_bundle", lambda: bundle)
    for plugin in bundle.plugins:
        entries = {"plugin.yml": f"name: {plugin.name}\nversion: 1\n"}
        jar = _plugin_bytes(plugin.name, entries | _shipped(bundle, plugin.project_id))
        version, url = _published(plugin.project_id, plugin.name, jar)
        newer = {**version, "id": "newer001", "date_published": "2026-12-01T10:00:00Z"}
        created.files[url] = jar
        created.documents[f"/v2/project/{plugin.project_id}/version"] = [
            newer,
            {**version, "id": plugin.version_id},
        ]
    return created


def _minigames(client: TestClient, **overrides: Any) -> Any:
    return _create(client, **{"software": "paper", "minigames": True, **overrides})


def test_the_games_are_listed(client: TestClient) -> None:
    body = client.get("/api/v1/minigames").json()
    assert body["minecraft_version"] == "26.1.2"
    games = {game["id"]: game["min_players"] for game in body["games"]}
    assert games == {
        "tnt_run": 2,
        "spleef": 2,
        "jump": 1,
        "hide_seek": 2,
        "murder": 4,
        "loup_garou": 6,
        "build_battle": 3,
        "dropper": 1,
        "de_a_coudre": 2,
        "bedwars": 2,  # alone, a training against the clock
        "rush": 2,
        "tours": 2,
        "hikabrain": 2,
        "towers": 2,
        "hanako": 1,
        "kamikakushi": 1,
        "bateaux": 1,
        "elytres": 1,
        "block_party": 2,
        "gun_game": 2,
        "peinture": 2,
        "banniere": 2,
        "pictionary": 2,
        "telephone": 3,
        "imposteur": 4,
    }
    assert body["plugins"] == ["BattleArena", "ArenaSpleef", "Akropolis", "zMenu", "TAB"]


def test_the_games_are_listed_by_category_as_on_the_compass(client: TestClient) -> None:
    listed = client.get("/api/v1/minigames").json()["games"]
    groups = [(name, [game["name"] for game in games]) for name, games in groupby(listed, _kind)]
    assert groups == [
        (
            "PvP",
            [
                "BedWars",
                "Rush",
                "Shiro",
                "Hikabrain",
                "The Towers",
                "Gun Game",
                "Bataille de peinture",
                "Vol de bannière",
            ],
        ),
        ("Élimination", ["TNT Run", "Spleef", "Dé à coudre", "Block Party"]),
        ("Parcours", ["Jump", "Dropper", "Course de bateaux", "Course en élytres"]),
        (
            "Mystère",
            ["Hide and Seek", "Murder", "Loup-garou", "Hanako", "Kamikakushi", "L'imposteur"],
        ),
        ("Création", ["Build Battle", "Pictionary", "Téléphone dessiné"]),
    ]


def _kind(game: dict[str, Any]) -> str:
    return str(game["category"])


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"software": "fabric"}, "minigames_needs_paper"),
        ({"minecraft_version": "26.2"}, "minigames_version"),
        (
            {"fallen_kingdom": {"combat": "modern", "expected_players": 10}},
            "minigames_exclusive",
        ),
    ],
)
def test_refused(
    client: TestClient, setup: Setup, games: Modrinth, change: dict[str, Any], code: str
) -> None:
    response = _minigames(client, **change)
    assert (response.status_code, response.json()["error"]["code"]) == (422, code)


def test_everything_is_set_up(client: TestClient, setup: Setup, games: Modrinth) -> None:
    created = _minigames(client, gamemode="survival", difficulty="hard", pregen=True).json()
    assert (created["minigames"], created["gamemode"], created["difficulty"]) == (
        True,
        "adventure",
        "peaceful",
    )
    job = _wait(client, created["id"])
    assert job["phase"] == "done", job
    folder = setup.servers_dir / created["id"]

    plugins = client.get(f"/api/v1/servers/{created['id']}/plugins").json()["items"]
    pinned = {plugin.version_id for plugin in minigames_bundle().plugins}
    assert {item["origin"]["version_id"] for item in plugins} == pinned  # not the newer ones

    hub = yaml.safe_load((folder / "plugins/Akropolis/config.yml").read_text("utf-8"))
    assert hub["join_settings"]["clear_inventory"] is True
    assert list(hub["custom_join_items"]["items"]) == ["boussole", "groupe", "profil"]
    assert hub["kept"] == "by the plugin"
    # The lobby plugin refuses the double jump to operators: they fly instead, each time they come
    assert hub["fly"]["force_on_join"] is True
    # Nor does it protect the lobby from operators, who broke it by accident in creative mode
    # (this group of permissions, read before the plugins, replaces the one of the lobby plugin)
    rights = yaml.safe_load((folder / "permissions.yml").read_text("utf-8"))
    assert rights["akropolis.block.*"]["default"] is True
    assert rights["akropolis.block.*"]["children"] == {
        "akropolis.block.break": False,
        "akropolis.block.place": False,
        "akropolis.block.interact": False,
    }
    # They could also hit the others there
    assert rights["akropolis.player.*"]["default"] is True
    assert rights["akropolis.player.*"]["children"] == {"akropolis.player.pvp": False}
    assert (folder / "plugins/BattleArena/arenas").is_dir()
    assert (folder / "plugins/ArenaSpleef/arenas/tnt_run.yml").is_file()
    assert (folder / DATAPACK / "pack.mcmeta").is_file()
    assert not (folder / ".minigames.part").exists()

    properties = read_properties(folder / "server.properties")
    assert properties["level-type"] == "minecraft:flat"
    assert properties["resource-pack"].startswith("https://raw.githubusercontent.com/")
    assert properties["gamemode"] == "2"


def test_a_failure_can_be_tried_again(client: TestClient, setup: Setup, games: Modrinth) -> None:
    last = minigames_bundle().plugins[-1]
    path = f"/v2/project/{last.project_id}/version"
    published = games.documents[path]
    games.documents[path] = []
    server_id = _minigames(client).json()["id"]
    job = _wait(client, server_id)
    assert (job["phase"], job["error_code"]) == ("failed", "minigames_plugin_unavailable")
    folder = setup.servers_dir / server_id
    assert not list((folder / "plugins").glob("*.jar"))

    games.documents[path] = published
    client.post(f"/api/v1/servers/{server_id}/install")
    job = _wait(client, server_id)
    assert job["phase"] == "done", job


def test_installing_again_keeps_the_settings(
    client: TestClient, setup: Setup, games: Modrinth
) -> None:
    server_id = _minigames(client).json()["id"]
    assert _wait(client, server_id)["phase"] == "done"
    settings = setup.servers_dir / server_id / "plugins/Akropolis/config.yml"
    settings.write_text("changed: by hand\n", encoding="utf-8")

    client.post(f"/api/v1/servers/{server_id}/install")

    assert _wait(client, server_id)["phase"] == "done"
    assert settings.read_text("utf-8") == "changed: by hand\n"


def test_a_plugin_with_other_settings_fails(
    client: TestClient, setup: Setup, games: Modrinth
) -> None:
    plugin = next(p for p in minigames_bundle().plugins if p.name == "Akropolis")
    jar = _plugin_bytes(plugin.name)  # no settings inside
    version, url = _published(plugin.project_id, plugin.name, jar)
    games.files[url] = jar
    games.documents[f"/v2/project/{plugin.project_id}/version"] = [
        {**version, "id": plugin.version_id}
    ]
    job = _wait(client, _minigames(client).json()["id"])
    assert (job["phase"], job["error_code"]) == ("failed", "package_invalid")


def test_patch_sets_and_removes() -> None:
    patch = SettingsPatch("p", "x", "m", [(["a", "b"], 2), (["new"], {})], [["a", "gone"]])
    assert patch_settings({"a": {"b": 1, "gone": 1, "c": 3}}, patch) == {
        "a": {"b": 2, "c": 3},
        "new": {},
    }
    with pytest.raises(KeyError):
        patch_settings({}, patch)


def test_the_bundle_holds_no_plugin_and_stays_in_the_server_folder() -> None:
    with zipfile.ZipFile(minigames.BUNDLE) as archive:
        names = archive.namelist()
    assert not [name for name in names if name.endswith((".jar", ".class"))]
    for name in names:
        assert not Path(name).is_absolute() and ".." not in Path(name).parts


@cache
def _settings(end: str) -> Any:
    """The settings file of a plugin, as the bundle ships it."""
    with zipfile.ZipFile(minigames.BUNDLE) as archive:
        name = next(name for name in archive.namelist() if name.endswith(end))
        return yaml.safe_load(archive.read(name))


SHARED = re.compile(
    r'function minijeux:partage/([a-z0-9_]+)/([a-z0-9_/-]+) \{i:"([a-z0-9_]+)"([^}]*)\}$', re.M
)


@cache
def _data_pack() -> dict[str, str]:
    """The data pack as the game plays it: what the arenas of a game share is written once, as
    macros that take its name and its own numbers (ADR 0100). Here each arena has its own again."""
    pack = {k: v for k, v in _packed().items() if not k.startswith("function/partage/")}
    todo = [call for text in pack.values() for call in SHARED.findall(text)]
    for game, path, arena, more in todo:  # grows meanwhile: a shared function calls others
        given = {"i": arena, **dict(re.findall(r'([a-z]+):"([^"]*)"', more))}
        name = f"function/{path.replace('-', arena)}.mcfunction"
        if name not in pack:
            pack[name] = "".join(
                re.sub(r"\$\((\w+)\)", lambda m: given[m[1]], line[1:])  # noqa: B023
                if line.startswith("$")
                else line
                for line in _packed()[f"function/partage/{game}/{path}.mcfunction"].splitlines(True)
            )
            todo += SHARED.findall(pack[name])
    return {
        name: SHARED.sub(lambda call: f"function minijeux:{call[2].replace('-', call[3])}", text)
        for name, text in pack.items()
    }


@cache
def _packed() -> dict[str, str]:
    """The text files of the data pack, by their path in our namespace."""
    root = f"files/{DATAPACK}/data/minijeux/"
    with zipfile.ZipFile(minigames.BUNDLE) as archive:
        return {
            name.removeprefix(root): archive.read(name).decode("utf-8")
            for name in archive.namelist()
            if name.startswith(root) and name.endswith((".mcfunction", ".json"))
        }


@cache
def structure(name: str) -> dict[str, Any]:
    """What a structure of the data pack holds: NBT, compressed as the game writes it."""
    with zipfile.ZipFile(minigames.BUNDLE) as archive:
        packed = archive.read(f"files/{DATAPACK}/data/minijeux/structure/{name}.nbt")
    data = io.BytesIO(gzip.decompress(packed))

    def number(form: str) -> int:
        return int(struct.unpack(f">{form}", data.read(struct.calcsize(form)))[0])

    def text() -> str:
        return data.read(number("H")).decode("utf-8")

    def records(count: int) -> list[dict[str, Any]]:
        """{pos: [x, y, z], state: n}, « count » times."""
        read = struct.Struct(">11s3i8sic")
        packed = data.read(read.size * count)
        heads = {(one[0], one[4], one[6]) for one in read.iter_unpack(packed)}
        assert heads == {(b"\x09\x00\x03pos\x03\x00\x00\x00\x03", b"\x03\x00\x05state", b"\x00")}
        return [{"pos": [*one[1:4]], "state": one[5]} for one in read.iter_unpack(packed)]

    def value(kind: int) -> Any:
        if kind == 3:
            return number("i")
        if kind == 8:
            return text()
        if kind == 9:
            child, count = number("b"), number("i")
            blocks = bytes(data.getbuffer()[data.tell() : data.tell() + 6]) == b"\x09\x00\x03pos"
            if child == 10 and blocks:  # all written alike: read at once, for speed
                return records(count)
            return [value(child) for _ in range(count)]
        assert kind == 10, kind
        fields = {}
        while child := number("b"):
            key = text()
            fields[key] = value(child)
        return fields

    assert number("b") == 10 and text() == ""
    found: dict[str, Any] = value(10)
    assert data.read() == b""
    return found


def drawing(name: str) -> Iterator[tuple[list[int], str]]:
    """The boxes of blocks of a map, x1 y1 z1 x2 y2 z2, in the order they are laid."""
    pack = _data_pack()
    parts = [n for n in pack if re.fullmatch(rf"function/pose/{name}_\d+\.mcfunction", n)]
    for part in sorted(parts, key=lambda n: int(re.findall(r"\d+", n)[-1])):
        for line in pack[part].splitlines():
            order, *words = line.split(" ")
            if order == "place":
                piece = words[1].removeprefix("minijeux:")
                assert re.fullmatch(rf"decor/{name}(/\d+)?", piece)
                corner = [int(n.lstrip("~") or 0) for n in words[2:5]]
                held = structure(piece)
                states = [
                    entry["Name"].removeprefix("minecraft:")
                    + (
                        f"[{','.join(f'{k}={v}' for k, v in entry['Properties'].items())}]"
                        if "Properties" in entry
                        else ""
                    )
                    for entry in held["palette"]
                ]
                for block in held["blocks"]:
                    spot = [low + n for low, n in zip(corner, block["pos"], strict=True)]
                    yield spot * 2, states[block["state"]]
            elif order in ("fill", "setblock"):
                count = 6 if order == "fill" else 3
                spot = [int(n.lstrip("~") or 0) for n in words[:count]]  # from the middle of a room
                yield (spot if count == 6 else spot * 2), " ".join(words[count:])


def _players_pack() -> bytes:
    name = minigames_bundle().properties["resource-pack"].rsplit("/", 1)[-1]
    return (Path(__file__).resolve().parents[3] / "resource-packs" / name).read_bytes()


@pytest.mark.parametrize(
    "game",
    [
        "jump",
        "hide_seek",
        "murder",
        "loup_garou",
        "dropper",
        "de_a_coudre",
        "hanako",
        "kamikakushi",
        "imposteur",
    ],
)
def test_nobody_flies_in_our_own_games(game: str) -> None:
    """The lobby's double jump is a right to fly: only a real change of game mode takes it away."""
    start = _settings(f"ArenaSpleef/arenas/{game}.yml")["phases"]["ingame"]["events"]["on-start"]
    survival = start.index("change-gamemode{gamemode=survival}")
    assert start[survival + 1] == "change-gamemode{gamemode=adventure}"


@pytest.mark.parametrize("game", ["tnt_run", "spleef"])
def test_who_is_out_watches_as_a_spectator(game: str) -> None:
    out = _settings(f"ArenaSpleef/arenas/{game}.yml")["events"]["on-death"]
    modes = [action for action in out if action.startswith("change-gamemode")]
    assert modes == ["change-gamemode{gamemode=spectator}"]


def test_a_spectator_always_knows_the_way_out() -> None:
    """Items do not work in spectator mode: two keys are held instead, and the screen names them."""
    pack = _data_pack()
    term = json.loads(pack["predicate/partir.json"])
    keys = term["predicate"]["type_specific"]["input"]
    assert keys == {"sneak": True, "jump": True}  # up and down: the player stays where they are
    shown = set(re.findall(r'"keybind": "key\.(\w+)"', pack["function/spectre/aide.mcfunction"]))
    assert shown == set(keys)
    assert "function minijeux:spectre/aide" in pack["function/seconde.mcfunction"]
    held = pack["function/spectre/tick.mcfunction"]
    assert "predicate minijeux:partir" in held
    assert 'menu:"mj_quitter"' in held


def test_the_way_out_stops_when_it_is_put_away() -> None:
    """One notch of the wheel too far while the button is held, and a player left their game three
    seconds later, long after they had their weapon back in hand."""
    pack = _data_pack()
    first = pack["function/retour/tick.mcfunction"].splitlines()[0]
    assert first == (
        'execute unless items entity @s weapon.* paper[custom_data~{mj:"quitter"}]'
        " run return run function minijeux:retour/annule"
    )
    assert "scoreboard players reset @s mj_retour" in pack["function/retour/annule.mcfunction"]


def test_an_operator_who_watches_never_falls() -> None:
    """The lobby gives operators the right to fly, and its plugin takes it back once they left:
    in spectator mode they then fell out of the map."""
    pack = _data_pack()
    flying = json.loads(pack["predicate/vole.json"])
    assert flying["predicate"] == {"flags": {"is_flying": True}}
    lines = pack["function/tick.mcfunction"].splitlines()
    (held,) = [line for line in lines if "unless predicate minijeux:vole " in line]
    # also who waits to come back in a duel, so without any other condition
    assert "as @a[distance=0..,gamemode=spectator,scores={mj_lieu=1..}] unless" in held
    again = pack["function/spectre/vole.mcfunction"].splitlines()
    assert again == ["gamemode adventure @s", "gamemode spectator @s"]


def test_who_watches_is_not_counted_among_the_players() -> None:
    each = [v for k, v in _data_pack().items() if re.fullmatch(r"function/arene/\w+_sec\..*", k)]
    second = "\n".join(each)
    counts = re.findall(r"store result score #(\w+) mj_n if entity (@a\[tag=mj_\1.*)", second)
    rooms = [*(g.id for g in minigames_bundle().games), *(r for r, _ in minigames_bundle().rooms)]
    assert dict(counts) == {
        arena: f"@a[tag=mj_{arena},scores={{mj_lieu={k}}}]" for k, arena in enumerate(rooms, 1)
    }


def balconies() -> list[dict[str, Any]]:
    """What the server knows of each arena, in the order of their numbers: its id (i), the balcony
    (b), and the box its spectators stay in (x, y, z, l wide and h high)."""
    (names,) = re.findall(
        r"^data modify storage minijeux:veille noms set value (.*)$",
        _data_pack()["function/veille/remise.mcfunction"],
        re.M,
    )
    known: list[dict[str, Any]]
    nobody, *known = json.loads(names)
    assert nobody == {}  # 0 is the lobby
    return known


def test_a_spectator_stays_around_their_game() -> None:
    """The game itself takes them to the lobby with the player whose eyes they borrow, or from
    its own menu: they come back to the balcony, only the two keys lead out."""
    pack = _data_pack()
    lines = pack["function/tick.mcfunction"].splitlines()
    lobby = [line for line in lines if "minecraft:overworld" in line and "spectator" in line]
    assert len(lobby) == 1
    assert lobby[0].endswith(" in minijeux:arenes run function minijeux:spectre/rappel")
    leaves = next(k for k, line in enumerate(lines) if "minijeux:sort" in line)
    assert lines.index(lobby[0]) < leaves
    # whatever the number of arenas, a spectator only costs what their own arena does
    each = pack["function/spectre/tick.mcfunction"].splitlines()
    assert len(each) < 25
    assert 'data modify storage minijeux:veille q.f set value "minijeux:spectre/tient"' in each
    assert "scoreboard players operation #a mj_n = @s mj_lieu" in each
    assert "scoreboard players operation #a mj_n %= #balcon mj_n" in each  # from a balcony too
    again = pack["function/spectre/rappel.mcfunction"]
    assert '"minijeux:spectre/place"' in again
    assert pack["function/spectre/place.mcfunction"] == "$tp @s $(b)\n"
    assert pack["function/spectre/tient.mcfunction"] == (
        "$execute unless entity @s[x=$(x),y=$(y),z=$(z),dx=$(l),dy=$(h),dz=$(l)] run tp @s $(b)\n"
    )
    assert (
        "$function $(f) with storage minijeux:veille noms[$(n)]"
        in (pack["function/veille/de.mcfunction"])
    )


def test_every_balcony_is_inside_the_place_its_spectators_may_fly_in() -> None:
    """Brought back to a balcony outside of it, they were held there: nobody could move."""
    known = balconies()
    assert len(known) > 50
    for arena in known:
        at = [float(v) for v in arena["b"].split()[:3]]
        corner = [arena[k] for k in "xyz"]
        for start, wide, place in zip(corner, [arena[k] for k in "lhl"], at, strict=True):
            assert start < place < start + wide - 2, arena["i"]


def _last_minute(arrived: int, climbing: int) -> bool:
    """Runs the rule's own commands with these players in the race."""
    score = {"#jump_a": arrived, "#100": 100}
    for line in _data_pack()["function/jump/part.mcfunction"].splitlines():
        if line.startswith("execute store result score #n mj_n if entity "):
            assert line.endswith("@a[tag=mj_vivant_jump,tag=!mj_arrive]")
            score["#n"] = climbing
        elif step := re.fullmatch(
            r"scoreboard players operation (\S+) mj_n (\S+) (\S+) mj_n", line
        ):
            to, sign, value = step[1], step[2], score[step[3]]
            before = score.get(to, 0)
            score[to] = {
                "=": value,
                "+=": before + value,
                "*=": before * value,
                "/=": before // value,
            }[sign]
        elif test := re.fullmatch(
            r"execute if score (\S+) mj_n matches (\d+)\.\. run function minijeux:jump/derniere",
            line,
        ):
            return score[test[1]] >= int(test[2])
        else:
            raise AssertionError(line)
    return False


@pytest.mark.parametrize(
    ("players", "needed"), [(2, 1), (3, 1), (4, 2), (6, 2), (7, 3), (10, 3), (11, 4), (20, 6)]
)
def test_the_last_minute_starts_at_thirty_percent(players: int, needed: int) -> None:
    started = [n for n in range(1, players) if _last_minute(n, players - n)]
    assert started == list(range(needed, players))


def test_the_race_is_over_after_the_last_minute() -> None:
    pack = _data_pack()
    assert "set #jump_f mj_n 1200" in pack["function/jump/derniere.mcfunction"]
    end = pack["function/jump/compte.mcfunction"].splitlines()[-1]
    assert end == "execute if score #jump_f mj_n matches ..0 run function minijeux:jump/termine"
    # whoever is still climbing: brought to a safe place, there is nothing to catch them any more
    assert "minijeux:jump/perdu" in pack["function/phase/jump_3.mcfunction"]
    assert "tp @s " in pack["function/jump/perdu.mcfunction"]


def test_the_data_pack_only_calls_what_it_holds() -> None:
    """The game skips a missing function without a word: a rule would just not apply."""
    files = _data_pack()
    kinds = {
        r'\bfunction"?:? "?minijeux:([\w/]+)(?![\w/$])': "function/{}.mcfunction",
        r"\bpredicate minijeux:([\w/]+)": "predicate/{}.json",
        r"#minijeux:([\w/]+)": "tags/{}.json",
    }
    held = {re.sub(r"^tags/(block|item|entity_type|function)/", "tags/", path) for path in files}
    called = {
        path.format(name)
        for text in files.values()
        for pattern, path in kinds.items()
        for name in re.findall(pattern, text)
    }
    assert len(called) > 100
    for path, text in files.items():  # nor a macro without a variable: the whole file is refused
        if path.endswith(".mcfunction"):
            for line in text.splitlines():
                assert line.startswith("$") == bool(re.search(r"\$\(\w+\)", line)), (path, line)
    assert called - held == set()


def test_each_object_of_the_window_gives_its_disguise() -> None:
    """The window and the rules number the objects each on their own side."""
    window = _settings("zMenu/inventories/mj_deguise.yml")["items"]
    pack = _data_pack()
    forms = pack["function/charge.mcfunction"].split("minijeux:cache formes set value ")[1]
    objects = re.findall(r'bloc:"(\w+).*?nom:"([^"]+)"', forms.splitlines()[0])
    assert len(objects) == len(window) == 18
    for number, (block, name) in enumerate(objects, 1):
        entry = window[f"objet_{number}"]
        assert entry["item"]["material"] == block.upper()
        assert name.split(" ", 1)[1].capitalize() in entry["item"]["name"]
        assert entry["actions"][1]["commands"] == [f"trigger mj_choix set {number}"]
    assert "matches 1..18 run return 0" in pack["function/hide_seek/choisit.mcfunction"]


def test_each_sound_of_the_window_is_played() -> None:
    window = _settings("zMenu/inventories/mj_bruit.yml")["items"]
    rules = _data_pack()["function/hide_seek/bruit.mcfunction"]
    played = re.findall(
        r"if score #c mj_n matches (\d+) run playsound (\S+) master @a\[tag=mj_hs_cherche\]", rules
    )
    assert [int(number) for number, _ in played] == list(range(1, len(window) + 1))
    assert len({sound for _, sound in played}) == len(played) >= 6
    for number, _ in played:
        entry = window[f"objet_{number}"]
        assert entry["actions"][1]["commands"] == [f"trigger mj_son set {number}"]
        assert "sound" not in entry  # a click heard on top of the chosen sound
    assert f"unless score #c mj_n matches 1..{len(played)} run return 0" in rules


def test_the_seekers_hear_every_sound_from_anywhere() -> None:
    """A sound reaches 16 blocks for each point of volume; the village is 140 wide."""
    pack = _data_pack()
    for name, count in (("bruit", 9), ("indice_25", 1), ("indice_10", 1)):
        text = pack[f"function/hide_seek/{name}.mcfunction"]
        loud = re.findall(r"playsound \S+ master @a\[tag=mj_hs_cherche\] ~ ~ ~ (\d+) 1", text)
        assert len(loud) == count
        assert min(int(volume) for volume in loud) * 16 >= 2 * 140 * 2**0.5


def test_a_right_click_with_the_spleef_shovel_throws_a_snowball() -> None:
    pack = _data_pack()
    shovel = pack["function/spleef/pelle.mcfunction"]
    assert "give @s goat_horn[" in shovel  # a click counts, digging does not: it is no tool
    assert "tool=" not in shovel
    assert "minecraft:block_break_speed" in shovel
    # clicking as fast as one can: the horn itself only rests for one tick
    assert "use_cooldown" not in shovel
    assert "use_duration:0.05f" in shovel
    assert (
        "scores={mj_tir=1..}] at @s run function minijeux:spleef/lance"
        in pack["function/arene/spleef_tic.mcfunction"]
    )
    assert "Owner set from entity @s UUID" in pack["function/spleef/lance.mcfunction"]
    changed = [change for patch in minigames_bundle().patches for change in patch.set]
    assert (["projectiles-break-blocks"], True) in changed
    start = _settings("ArenaSpleef/arenas/spleef.yml")["phases"]["ingame"]["events"]["on-start"]
    assert any("minijeux:spleef/pelle" in action for action in start)


def test_the_ceiling_of_a_build_room_lets_go() -> None:
    """Put back exactly on the limit, a player still counts as above it, and never comes down."""
    lines = _data_pack()["function/build_battle/parcelle/pres_1.mcfunction"].splitlines()
    [limit] = [line for line in lines if "dy=9998," in line and "y=-999," not in line]
    found = re.search(r"y=(-?[\d.]+),.*dy=9998,.* run tp @s ~ ([\d.]+) ~", limit)
    assert found
    # the box of a selector is one block larger than its size
    assert float(found[2]) < float(found[1]) + 9998 + 1


def test_the_player_list_says_where_everybody_is() -> None:
    pack = _data_pack()
    assert "scoreboard objectives setdisplay list mj_tab" in pack["function/charge.mcfunction"]
    assert "execute as @a run function minijeux:statut" in pack["function/seconde.mcfunction"]
    status = pack["function/arene/tnt_run_statut.mcfunction"]
    for phase, words in (("0..1", "en attente"), ("2..3", "en jeu")):
        assert re.search(
            r"if score #tnt_run_p mj_n matches "
            + re.escape(phase)
            + rf" run return run .* fixed .*TNT Run.*{words}",
            status,
        )
    first = status.splitlines()[0]  # from the balcony
    assert "if score @s mj_lieu matches 1001.. run return run" in first and "regarde" in first
    assert "au hub" in pack["function/statut.mcfunction"].splitlines()[1]


@pytest.mark.parametrize("every", [25, 10])
def test_who_makes_no_noise_still_meows(every: int) -> None:
    """The automatic sound only waits for those who used the item a moment ago."""
    last = _data_pack()[f"function/hide_seek/indice_{every}.mcfunction"].splitlines()[-1]
    assert f"unless score @s mj_bruit matches ..{every - 1} run playsound" in last


def test_a_found_player_keeps_nothing_of_the_hidden_ones() -> None:
    pack = _data_pack()
    given = re.findall(r'custom_data={mj:"(\w+)"}', pack["function/hide_seek/cache_toi.mcfunction"])
    taken = re.findall(
        r'clear @s \w+\[custom_data~{mj:"(\w+)"}\]', pack["function/hide_seek/oublie.mcfunction"]
    )
    assert sorted(given) == sorted(taken) == ["bruit", "deguise"]


def test_a_friend_can_enter_while_somebody_visits_alone() -> None:
    """The game then starts again: the arena's own limit leaves room for a visit and a game,
    and at the end nobody stays behind, not even who came in at the last second."""
    arena = _settings("ArenaSpleef/arenas/hide_seek.yml")
    assert arena["phases"]["ingame"]["allow-join"] is True
    assert arena["victory-conditions"]["time-limit"]["time-limit"] == "12m"
    assert "mj_vivant" not in _data_pack()["function/hide_seek/sortie.mcfunction"]


def test_a_block_that_leaves_the_game_stays_in_the_lobby() -> None:
    """The arena moves the player first, then the block is put away: only a player who is
    still beside it goes back to its cell."""
    lines = _data_pack()["function/hide_seek/range.mcfunction"].splitlines()
    moves = [line for line in lines if " run tp " in line]
    assert len(moves) == 1
    assert "distance=.." in moves[0]


def _dropper(name: str) -> str:
    return _data_pack()[f"function/dropper/{name}.mcfunction"]


def test_the_water_of_a_well_leads_to_the_next_one() -> None:
    lines = _dropper("joueur").splitlines()
    water = [line for line in lines if "if score #eau mj_n matches 1 " in line]
    assert [line.rsplit("/", 1)[1] for line in water] == [
        *(f"suite_{number}" for number in range(1, 6)),
        "arrivee",
    ]
    for number in range(1, 6):
        assert f"dropper/retour_{number}" in _dropper(f"suite_{number}")  # its top
        assert f"set @s mj_etape {number}\n" in _dropper(f"etape_{number}")


def test_a_foot_in_the_water_counts() -> None:
    """Landing on the edge of the pool with half of the body over the water."""
    lines = _dropper("joueur").splitlines()
    assert lines[0] == "scoreboard players set #eau mj_n 0"
    corners = re.findall(r"if block (~\S+) ~-\.5 (~\S+) water run", "\n".join(lines))
    assert set(corners) == set(product(("~0.3", "~-0.3"), repeat=2))


def test_a_miss_is_said_and_never_sounds_like_water() -> None:
    """The user took the same well coming back for a bug."""
    for number in range(6):
        text = _dropper(f"rate_{number}")
        assert f"tu recommences le puits {number + 1} sur 6" in text
        assert "splash" not in text


def test_a_missed_well_starts_again_from_its_own_top() -> None:
    lines = _dropper("joueur").splitlines()
    missed = [line for line in lines if "dropper/rate_" in line]
    assert all("is_on_ground:true" in line for line in missed)
    assert len(missed) == 6
    tops = set()
    for number, line in enumerate(missed):
        assert f"mj_etape matches {number} " in line
        assert line.endswith(f"dropper/rate_{number}")
        top = re.findall(r"tp @s .*", _dropper(f"rate_{number}"))
        assert top == re.findall(r"tp @s .*", _dropper(f"retour_{number}"))
        tops.add(top[0])
    assert len(tops) == 6


def test_the_wells_keep_their_own_best_times() -> None:
    """The records of the Jump are older: a time in the wells must never replace one."""
    pack = _data_pack()
    wells = "".join(text for path, text in pack.items() if "/dropper/" in path)
    assert "mj_record_puits" in wells
    assert not re.search(r"\bmj_record\b", wells)
    assert "mj_record_puits" not in pack["function/jump/perso.mcfunction"]


def test_times_made_in_the_first_easier_wells_are_forgotten() -> None:
    """Nobody could ever beat them. The Jump did not change: its own times stay."""
    pack = _data_pack()
    forget = pack["function/oublie_puits.mcfunction"]
    assert "scoreboard players reset * mj_record_puits\n" in forget
    assert "reset #dropper_record mj_n" in forget
    assert not re.search(r"\* mj_record\n|jump", forget)
    done = pack["function/fini.mcfunction"].splitlines()
    limits = {
        name: int(number)
        for number, name in re.findall(
            r"unless score #carte mj_n matches (\d+)\.\. run function minijeux:(oublie_\w+)",
            "\n".join(done),
        )
    }
    assert limits == {"oublie_records": 3, "oublie_puits": 11}
    drawn = next(k for k, line in enumerate(done) if re.search(r"set #carte mj_n \d+$", line))
    assert drawn > max(k for k, line in enumerate(done) if ":oublie_" in line)  # only then


def _pool(name: str) -> str:
    return _data_pack()[f"function/de_a_coudre/{name}.mcfunction"]


def test_everybody_has_a_single_life() -> None:
    assert re.findall(r".* mj_dc_vies \d+", _pool("tirage")) == [
        "scoreboard players set @a[tag=mj_dc_joue] mj_dc_vies 1"
    ]
    lost = _pool("perd")
    assert "remove @s mj_dc_vies 1" in lost
    assert "mj_dc_vies matches ..0 run function minijeux:de_a_coudre/dehors" in lost


def test_each_pool_is_smaller_and_its_cells_are_counted() -> None:
    """A wrong count would leave somebody above a pool without water, or refill it too soon."""
    counts = []
    for number in range(5):
        text = _pool(f"bassin_{number}")
        cells = {
            (x, int(z))
            for x1, z, x2 in re.findall(r"fill (\d+) \d+ (-?\d+) (\d+) \d+ -?\d+ water", text)
            for x in range(int(x1), int(x2) + 1)
        }
        assert f"set #de_a_coudre_libre mj_n {len(cells)}\n" in text
        counts.append(len(cells))
    assert counts == sorted(set(counts), reverse=True)
    assert counts[-1] >= 20  # one jump each, even at twenty


def test_a_hole_of_one_block_gives_a_life() -> None:
    lines = _pool("pose").splitlines()
    around = next(line for line in lines if line.count("unless block") == 4)
    assert set(re.findall(r"unless block (\S+ \S+ \S+) water", around)) == {
        "~1 ~ ~",
        "~-1 ~ ~",
        "~ ~ ~1",
        "~ ~ ~-1",
    }
    colours = [k for k, line in enumerate(lines) if "if score @s mj_dc_id matches" in line]
    assert len(colours) == 20
    assert lines.index(around) < colours[0]
    stop = next(k for k, line in enumerate(lines) if "#de mj_n matches 0 run return" in line)
    won = next(k for k, line in enumerate(lines) if "add @s mj_dc_vies 1" in line)
    assert stop < won
    assert "matches ..4 run" in lines[won]  # five at most


def test_who_leaves_in_the_middle_of_a_jump_does_not_stop_the_game() -> None:
    lines = _pool("partie").splitlines()
    gone = next(k for k, line in enumerate(lines) if "de_a_coudre/absent" in line)
    jump = next(k for k, line in enumerate(lines) if "de_a_coudre/saut" in line)
    assert gone < jump
    assert "unless entity @a[tag=mj_dc_saute]" in lines[gone]


def test_the_last_one_alive_wins_and_alone_it_is_a_training() -> None:
    lines = _pool("passe").splitlines()
    assert "matches 0 run return run function minijeux:de_a_coudre/bilan" in lines[1]
    assert "if score #de_a_coudre_seul mj_n matches 0 if score #n mj_n matches 1 " in lines[2]
    assert lines[2].endswith("de_a_coudre/gagne")
    # a training gives no point: nobody is ranked by it
    assert "mj_dc_classe" not in _pool("bilan")


def _murder(name: str) -> str:
    return _data_pack()[f"function/murder/{name}.mcfunction"]


def test_a_murder_needs_four_players() -> None:
    """Below, it is a visit: the draw waits, and a fourth player makes the game start again."""
    draw = _murder("tirage").splitlines()
    visit = next(k for k, line in enumerate(draw) if "murder/visites" in line)
    assert "if score #n mj_n matches ..3 run return run" in draw[visit]
    assert min(k for k, line in enumerate(draw) if "murder/designe" in line) > visit
    assert "matches 4.. run return run function minijeux:murder/reprise" in _murder("rejoint")
    arena = _settings("ArenaSpleef/arenas/murder.yml")
    assert arena["phases"]["ingame"]["allow-join"] is True
    assert arena["team-options"]["team-amount"] == "1+"


def test_nothing_gives_the_roles_away_before_the_end() -> None:
    """Whatever everybody reads must not name a player by their role."""
    pack = _data_pack()
    told = {
        path.rsplit("/", 1)[-1].removesuffix(".mcfunction")
        for path, text in pack.items()
        if path.startswith("function/murder/")
        for line in text.splitlines()
        if re.search(r'"selector": "@a\[[^"]*mj_mu_(tueur|detective|heros)', line)
    }
    assert told == {"revele"}
    assert "murder/revele" in _murder("fin")
    assert pack["function/charge.mcfunction"].count("mj_mystere nametagVisibility never") == 1


def test_the_bow_fires_at_once_then_reloads() -> None:
    """One click, no drawing: the horn below the bow only gives the click and its pause."""
    bow = next(line for line in _murder("arc").splitlines() if 'item_model="minecraft:bow"' in line)
    assert "goat_horn[" in bow
    reload = re.search(r"use_duration:([\d.]+)f", bow)
    assert reload and 2 <= float(reload[1]) <= 6
    assert "mj_tir=1.." in _murder("partie")
    assert "murder/tire" in _murder("clic")


def test_ten_ingots_make_a_bow_with_one_arrow() -> None:
    won = _murder("gagne_or")
    assert "if entity @s[tag=!mj_mu_tueur,tag=!mj_mu_arc] if score @s mj_or matches 10.." in won
    made = _murder("fabrique")
    assert "scoreboard players remove @s mj_or 10" in made
    assert "scoreboard players add @s mj_fleches 1" in made
    shot = _murder("tire")
    assert "scoreboard players remove @s mj_fleches 1" in shot
    assert "if score @s mj_fleches matches ..0 run clear @s" in shot


def test_who_shoots_an_innocent_dies_too() -> None:
    kill = _murder("tue").splitlines()
    wrong = [line for line in kill if "murder/faute" in line]
    assert len(wrong) == 1
    assert "if score #arme mj_n matches 2" in wrong[0]  # the bow, never the knife
    assert "if score #coupable mj_n matches 0" in wrong[0]
    assert "murder/mort" in _murder("faute")


def test_the_knife_strikes_on_a_left_click() -> None:
    """The arena stops every real blow: an enchantment of ours tells the click."""
    pack = _data_pack()
    effects = json.loads(pack["enchantment/lame.json"])["effects"]
    (effect,) = effects["minecraft:post_piercing_attack"]
    assert effect["effect"]["function"] == "minijeux:murder/frappe"
    knife = _murder("couteau")
    assert "piercing_weapon=" in knife
    assert '"minijeux:lame":1' in knife


def test_the_detective_bow_is_never_lost() -> None:
    assert "murder/pose_arc" in _murder("mort")
    assert "murder/pose_arc" in _murder("juge")  # its bearer left the game


def _wolves(name: str) -> str:
    return _data_pack()[f"function/loup_garou/{name}.mcfunction"]


def test_the_plugins_are_only_called_by_macros() -> None:
    """Their commands are unknown while functions are loaded: the whole function would be lost."""
    for path, text in _data_pack().items():
        assert not re.search(r"^(?!\$|#).*\bzmenu open", text, re.M), path


def test_a_hamlet_needs_six_players() -> None:
    """Below, it is a visit; a sixth player makes the game start."""
    draw = _wolves("tirage").splitlines()
    visit = next(k for k, line in enumerate(draw) if "loup_garou/visites" in line)
    assert "if score #n mj_n matches ..5 run return run" in draw[visit]
    assert min(k for k, line in enumerate(draw) if "/des_loups" in line or "/est_" in line) > visit
    assert "matches 6.. run return run function minijeux:loup_garou/reprise" in _wolves("rejoint")


def test_roles_join_with_the_number_of_players() -> None:
    least = {
        role: int(count)
        for count, role in re.findall(
            r"if score #n mj_n matches (\d+)\.\. as .* run function minijeux:loup_garou/est_(\w+)",
            _wolves("tirage"),
        )
    }
    assert least == {"voyante": 0, "sorciere": 0, "chasseur": 8, "cupidon": 10, "petite": 12}
    # one wolf for four players
    assert "set #4 mj_n 4" in _wolves("tirage")
    assert "operation #lu mj_n /= #4 mj_n" in _wolves("tirage")


def test_the_wolves_only_talk_among_themselves() -> None:
    """The little girl reads them without a name; those who sleep read nothing."""
    pack, girl, dead = _wolves("dit_meute").splitlines()
    assert pack.startswith("tellraw @a[tag=mj_lg_loup,tag=mj_lg_vivant] ")
    girl, dead = sorted((girl, dead), key=lambda line: "mj_lg_petite" not in line)
    assert girl.startswith("tellraw @a[tag=mj_lg_petite,tag=mj_lg_vivant] ")
    assert "selector" not in girl
    assert dead.startswith("tellraw @a[tag=mj_loup_garou,gamemode=spectator] ")
    allowed = next(line for line in _wolves("dit").splitlines() if "dit_meute" in line)
    assert "if score #loup_garou_e mj_n matches 3 " in allowed  # only while the wolves are up
    assert "if entity @s[tag=mj_lg_vivant,tag=mj_lg_loup]" in allowed


def test_a_message_of_the_pack_never_becomes_a_command() -> None:
    """It goes to a storage, that the data pack repeats; a quote makes the game refuse the line."""
    action = _settings("zMenu/commands/loup.yml")["commands"]["loup"]["actions"][0]
    holding = [line for line in action["commands"] if "%message%" in line]
    assert holding == ['data modify storage minijeux:loup dit set value "%message%"']
    assert action["commands"][0] == "data remove storage minijeux:loup dit"
    assert "unless data storage minijeux:loup dit run return run" in _wolves("dit").splitlines()[0]


def test_a_tie_eliminates_nobody() -> None:
    lines = _wolves("fin_8").splitlines()
    tie = next(k for k, line in enumerate(lines) if "#ex mj_n matches 2.. run return run" in line)
    assert next(k for k, line in enumerate(lines) if "add mj_lg_meurt" in line) > tie


def test_the_lovers_win_before_the_wolves() -> None:
    """A wolf and a villager left alone would otherwise be a victory of the wolves."""
    ends = re.findall(r"loup_garou/gagne_(\w+)", _wolves("juge"))
    assert ends == ["personne", "amour", "village", "loups"]


def test_a_window_left_open_closes_with_its_moment() -> None:
    """It would hide the dawn, and a late click would count for the vote."""
    for state in range(1, 9):
        assert "loup_garou/ferme" in _wolves(f"etat_{state}")
    assert "loup_garou/ferme" in _wolves("fin")
    closing = _settings("zMenu/inventories/mj_lg_ferme.yml")["open-requirement"]
    assert closing["deny"] == [{"type": "close"}]


def _garden(name: str) -> str:
    return _data_pack()[f"function/build_battle/{name}.mcfunction"]


def test_a_garden_needs_three_players() -> None:
    """Below, it is a free workshop; the third player makes the game start."""
    draw = _garden("tirage").splitlines()
    visit = next(k for k, line in enumerate(draw) if "build_battle/visites" in line)
    assert "if score #n mj_n matches ..2 run return run" in draw[visit]
    assert next(k for k, line in enumerate(draw) if "build_battle/theme" in line) > visit
    assert "matches 3.. run return run function minijeux:build_battle/reprise" in _garden("rejoint")


def test_building_is_only_allowed_during_the_game() -> None:
    phases = _settings("ArenaSpleef/arenas/build_battle.yml")["phases"]
    allowed = {
        name
        for name, phase in phases.items()
        if any(option.startswith("block-place") for option in phase.get("options", []))
    }
    assert allowed == {"ingame"}


def test_hands_are_tied_out_of_the_building_time() -> None:
    """In creative mode, a visitor would break what they came to look at."""
    assert "build_battle/libre" in _garden("etat_2")
    assert "build_battle/lie" in _garden("installe")
    assert "build_battle/lie" in _garden("etat_3")
    assert "build_battle/libre" in _garden("sort")


def test_nobody_marks_their_own_building() -> None:
    assert "if entity @s[tag=mj_bb_auteur] run return 0" in _garden("clic")
    assert "tag=!mj_bb_auteur" in next(
        line for line in _garden("fin_4").splitlines() if "build_battle/compte" in line
    )


def test_each_builder_goes_to_their_plot_of_the_arenas() -> None:
    """The tick function runs in the lobby's world: without a dimension, they would land there."""
    moves = [line for line in _garden("installe").splitlines() if " run tp @s " in line]
    assert len(moves) == 20
    assert all(" in minijeux:arenes run tp @s " in line for line in moves)
    places = [re.findall(r"tp @s (\S+) \S+ (\S+)", line)[0] for line in moves]
    spots = [(float(x), float(z)) for x, z in places]
    gaps = [max(abs(a - c), abs(b - d)) for a, b in spots for c, d in spots if (a, b) != (c, d)]
    assert min(gaps) >= 32  # 23 blocks for a plot, then the paths and the wall


def _lobby() -> tuple[dict[tuple[int, int, int], str], list[tuple[int, int]]]:
    """The last block drawn at each place around the stands, and where the stands are."""
    pack = _data_pack()
    icons = re.findall(
        r"^summon interaction (\S+) \S+ (\S+) \{Tags:\[mj_deco,mj_",
        pack["function/deco.mcfunction"],
        re.M,
    )
    stands = [(int(float(x) // 1), int(float(z) // 1)) for x, z in icons]
    blocks: dict[tuple[int, int, int], str] = {}
    steps = [n for n in pack if re.fullmatch(r"function/etape/\d+\.mcfunction", n)]
    for step in sorted(steps, key=lambda n: int(re.findall(r"\d+", n)[0])):
        world, part = re.findall(
            r"^execute in (\S+)(?: positioned \S+ 0 0)? run function minijeux:(\S+)$",
            pack[step],
            re.M,
        )[0]
        if world != "minecraft:overworld":
            continue
        for (x1, y1, z1, x2, y2, z2), block in drawing(re.sub(r"^pose/|_\d+$", "", part)):
            if y2 <= 100 or (block == "air" and not blocks):
                continue
            for x, y, z in product(range(x1, x2 + 1), range(y1, y2 + 1), range(z1, z2 + 1)):
                blocks[x, y, z] = block
    return blocks, stands


def test_nothing_of_an_older_lobby_stays() -> None:
    """The lobby is drawn over the old one: a tree that moved must not stay where it was, nor an
    islet that hung under the new ground."""
    pack = _data_pack()
    steps = list(drawing("vide_hub"))
    assert steps
    assert all(block == "air" for _, block in steps)
    land = re.search(
        r"forceload add (-?\d+) (-?\d+) (-?\d+) (-?\d+)\n", pack["function/construire.mcfunction"]
    )
    assert land
    west, north, east, south = map(int, land.groups())
    assert ((east >> 4) - (west >> 4) + 1) * ((south >> 4) - (north >> 4) + 1) <= 256  # one order
    # layer after layer, from the top: nothing is left hanging, no water left falling
    tops = [box[4] for box, _ in steps]
    assert tops == sorted(tops, reverse=True)
    covered = Counter[int]()
    for (x1, y1, z1, x2, y2, z2), _ in steps:
        for y in range(y1, y2 + 1):
            covered[y] += (x2 - x1 + 1) * (z2 - z1 + 1)
        # who stands on the plaza meanwhile keeps the ground under their feet
        if y2 >= 97 and y1 <= 100:
            assert not (x1 <= 20 and x2 >= -20 and z1 <= 20 and z2 >= -20)
    blocks = [box for box, block in drawing("hub") if block != "air"]
    whole = (east - west + 1) * (south - north + 1)
    for y in range(min(box[1] for box in blocks), max(box[4] for box in blocks) + 1):
        assert covered[y] == (whole - 41 * 41 if 97 <= y <= 100 else whole), y
    for x1, _, z1, x2, _, z2 in blocks:
        assert west <= x1 <= x2 <= east
        assert north <= z1 <= z2 <= south


# Where the games of each family stand around the square: each has its side. A game added later must
# stay with its family.
QUARTERS = {
    "PvP": {(-40, z) for z in (0, -11, 11, -22, 22, -33, 33)} | {(-33, 45)},  # at the corner
    "Mystère": {(40, z) for z in (0, -11, 11, -22, 22, -33)},
    "Élimination": {(x, -45) for x in (-11, 0, -22, -33)},
    "Création": {(x, -45) for x in (11, 22, 33)},
    "Parcours": {(x, 45) for x in (-22, -11, 11, 0)},
}
# Places without a game yet: a small garden, ready for the next one.
FREE = {(40, 33)} | {
    *((x, 45) for x in (22, 33)),
}
# Those with a building of their own; the others have a gate, whose back is away from the square.
HOUSES = {(-40, 22), (40, 0), (40, -11), (-11, 45), (11, 45)}
GATES = {
    (x, z): ((x > 0) - (x < 0), 0) if abs(x) == 40 else (0, (z > 0) - (z < 0))
    for x, z in set().union(*QUARTERS.values()) - HOUSES
}


def test_the_games_of_a_family_stand_together() -> None:
    _, stands = _lobby()
    families = {game.id: game.category for game in minigames_bundle().games}
    names = re.findall(
        r"^summon interaction \S+ \S+ \S+ \{Tags:\[mj_deco,mj_(\w+)\]",
        _data_pack()["function/deco.mcfunction"],
        re.M,
    )
    found: dict[str, set[tuple[int, int]]] = {}
    for name, spot in zip(names, stands, strict=True):
        found.setdefault(families[name], set()).add(spot)
    assert found == QUARTERS


def test_a_new_game_finds_a_place_already_drawn() -> None:
    blocks, stands = _lobby()
    assert not FREE & set(stands)
    for x, z in FREE:
        assert blocks.get((x, 101, z), "air") != "air", (x, z)  # a garden, not an empty lot
        benches = [blocks.get((x + a, 101, z + b), "air") for a in (-1, 0, 1) for b in (-3, 3)]
        assert all(block.startswith("dark_oak_stairs") for block in benches), (x, z)


def test_the_compass_leads_to_each_quarter() -> None:
    pack = _data_pack()
    blocks, _ = _lobby()
    lines = pack["function/quartier/demande.mcfunction"].splitlines()
    assert any(line.startswith("execute unless dimension minecraft:overworld") for line in lines)
    moves = [re.search(r"matches (\d) run tp @s (\S+) (\S+) (\S+) ", line) for line in lines]
    spots = {int(m[1]): tuple(int(float(n) // 1) for n in m.groups()[1:]) for m in moves if m}
    assert sorted(spots) == [1, 2, 3, 4, 5]
    for x, y, z in spots.values():
        assert blocks.get((x, y, z), "air") == blocks.get((x, y + 1, z), "air") == "air", (x, z)
    assert any("mj_quartier=1.." in line for line in pack["function/tick.mcfunction"].splitlines())
    window = _settings("zMenu/inventories/mj_jeux.yml")["items"]
    labels = [item for name, item in window.items() if name.startswith("quartier_")]
    orders = [item["actions"][1]["commands"] for item in labels]
    assert orders == [[f"trigger mj_quartier set {k}"] for k in range(1, 6)]
    used = [slot for item in labels for slot in item["slots"]]
    games = [item["slot"] for name, item in window.items() if name.endswith("_0")]
    assert len(set(used)) == len(used)
    assert not set(used) & set(games)


def test_the_gates_of_the_lobby_are_whole() -> None:
    """Neighbours stand close: none may cut the next one, and no tree may grow through."""
    blocks, stands = _lobby()
    assert len(stands) == 25
    assert set(GATES) <= set(stands)
    for (x, z), turned in GATES.items():

        def at(
            side: int, up: int, back: int, x: int = x, z: int = z, t: tuple[int, int] = turned
        ) -> str:
            return blocks.get(
                (x + t[0] * back - t[1] * side, 100 + up, z + t[1] * back + t[0] * side), "air"
            )

        for side in (-3, 3):
            for up in range(2, 8):
                assert at(side, up, 3).startswith("stripped_mangrove"), (x, z, side, up)
        for side in range(-6, 7):  # the roof, up to its ends
            assert "deepslate_tile" in at(side, 9, 3) + at(side, 10, 3), (x, z, side)
        for side, up, back in product(range(-2, 3), range(1, 6), range(-3, 4)):
            assert not at(side, up, back).startswith("cherry"), (x, z, side, up, back)
        for side, up in product(range(-2, 3), range(1, 6)):
            assert at(side, up, 3).endswith("_stained_glass"), (x, z, side, up)


def test_every_place_is_seen_from_the_middle_of_the_square() -> None:
    """One arrives in the middle: turning around must be enough to find a game."""
    blocks, _ = _lobby()
    for x, z in set().union(*QUARTERS.values()) | FREE:
        far = math.hypot(x, z)
        for step in range(5 * 2, int(far - 5) * 2):  # from the fountain to the foot of the place
            spot = [int((v * step / 2 / far + 0.5) // 1) for v in (x, z)]
            for y in (102, 103):
                assert blocks.get((spot[0], y, spot[1]), "air") == "air", ((x, z), spot, y)


def _walls() -> list[tuple[list[int], str]]:
    """The boxes of blocks of the drawing of the rooms."""
    return list(drawing("build_battle"))


def test_nobody_sees_the_others_build() -> None:
    """Walls without a hole, thicker than an arm is long and higher than anybody flies."""
    moves = _garden("installe").splitlines()
    spots = [re.findall(r"tp @s (\S+) (\S+) (\S+)", line)[0] for line in moves if " tp @s " in line]
    x, floor, z = (
        int(float(n) // 1) for n in spots[0]
    )  # the room in the middle has four neighbours
    walls = [
        box
        for box, block in _walls()
        if "air" not in block
        and max(box[0] - x, x - box[3], box[2] - z, z - box[5]) <= 20  # around this room
    ]
    low, tall = re.findall(r"y=(\d+),.*?dy=(\d+)", _garden("bornes"))[0]
    highest = int(low) + int(tall) + 1  # their feet
    for side in (1, -1):
        for depth in range(13, 20):
            for along in range(-12, 13):
                for y in (floor, floor + 9, highest, highest + 6):
                    spot = (x + side * depth, y, z + along)
                    assert any(
                        all(box[k] <= spot[k] <= box[k + 3] for k in range(3)) for box in walls
                    ), spot


def test_names_do_not_show_through_the_walls() -> None:
    hide, show = (f"team modify mj_batir nametagVisibility {when}" for when in ("never", "always"))
    assert hide in _garden("depart")
    assert show in _garden("etat_3")


def test_walls_are_not_repaired_while_the_map_is_drawn() -> None:
    """Their copy is still the one of the previous map: it would erase the new walls."""
    assert re.match(
        r"execute unless score #carte mj_n matches \d+ run return 0\n", _garden("repare")
    )
    assert _garden("nettoie").startswith("execute unless score #carte mj_n matches ")


def test_texts_kept_in_a_storage_are_shown_without_quotes() -> None:
    for path, text in _data_pack().items():
        for line in text.splitlines():
            if line.startswith(("tellraw", "execute", "title")) and '"nbt"' in line:
                assert '"interpret": true' in line, path


def test_the_lobby_only_names_the_games_somebody_plays() -> None:
    """With every game, the line would not fit on the screen."""
    pack = _data_pack()
    named = re.findall(
        r"if score #(\w+)_tout mj_n matches 1\.\. run function minijeux:hud/(\w+)_hub",
        pack["function/accueil/seconde.mcfunction"],
    )
    assert len(named) == 25
    assert all(score == game for score, game in named)
    assert "bossbar set minijeux:hub_2 visible false" in pack["function/hud/hub.mcfunction"]


def test_the_lobby_has_a_place_for_the_rankings_it_is_told() -> None:
    """MineControl looks for the function, then sends both rankings in one command."""
    pack = _data_pack()
    told = pack[minigames_evening._BOARDS.relative_to("data/minijeux").as_posix()]
    assert set(re.findall(r"\$\((\w+)\)", told)) == {"soiree", "general"}
    # The signs are put again after an update: they find what was told in the storage
    signs = [k for k in pack["function/deco.mcfunction"].splitlines() if "_tout_vu" not in k]
    assert signs[-1] == "function minijeux:classement/affiche"
    for board in ("soiree", "general"):
        lines = pack[f"function/classement/{board}.mcfunction"]
        shown = re.findall(
            rf"^execute if data \S+ \S+ {board}\[(\d+)\] run \S+ \S+/ligne ", lines, re.M
        )
        blank = re.findall(
            rf"^execute unless data \S+ \S+ {board}\[(\d+)\] run \S+ \S+/blanc$", lines, re.M
        )
        assert shown == blank == [str(n) for n in range(minigames_evening.SHOWN_IN_LOBBY)]


def test_both_rankings_stand_together_on_the_great_square() -> None:
    """The one of all the rounds was only on a floor of the pagoda, where nobody climbs."""
    pack = _data_pack()
    signs: dict[str, list[tuple[float, ...]]] = {}
    for name in ("soiree", "general"):
        for column in ("noms", "points", "vide"):
            mark = f"mj_cl_{name}_{column}"
            put = re.findall(
                rf"summon text_display (\S+) (\S+) (\S+) \S*{mark}\b",
                pack["function/deco.mcfunction"],
            )
            signs[mark] = [tuple(map(float, spot)) for spot in put]
            # every place of a ranking is written, not only the first one found
            written = pack[f"function/classement/{name}.mcfunction"]
            who = f"@e[type=text_display,tag={mark}]"
            assert f"as {who} run data modify entity @s text set " in written
    (evening,) = signs["mj_cl_soiree_noms"]
    square, pagoda = signs["mj_cl_general_noms"]
    assert (square[0], square[2]) == (evening[0], evening[2])
    assert square[1] - evening[1] == 5  # over its title and its ten lines
    assert max(abs(square[0]), abs(square[2])) < 28  # on the lawn, inside the street
    assert pagoda[1] > square[1] + 5
    # a place that is not loaded yet has no sign to write on
    waits = pack["function/classement/affiche.mcfunction"]
    for x, y, z in (evening, square, pagoda):
        assert f"unless loaded {int(x // 1)} {int(y)} {int(z // 1)} run" in waits


def test_a_ranking_is_never_given_a_line_of_its_own() -> None:
    """« soiree[] » and « soiree[{rang:3}] » create an element when there is none."""
    writes = [
        line
        for name, text in _data_pack().items()
        if name.startswith("function/classement/")
        for line in text.splitlines()
        if re.search(r"data modify \S+ \S+ \w+\[(?:\]|\{)", line)
    ]
    assert len(writes) == 8
    for line in writes:
        path = re.findall(r"run data modify storage (\S+ \w+\[(?:\{rang:\d\})?)", line)[0]
        assert re.match(rf"execute if data storage {re.escape(path)}(?:0\]|\]) run ", line), line


def test_characters_lose_their_name_before_they_go() -> None:
    """The console tells the death of whoever has one: 17 lines for nothing at each update."""
    pack = _data_pack()
    away = "function minijeux:efface"
    for name in ("deco", "deco/retire"):  # those of the lobby, and those of an arena
        gone = re.search(
            r"as @e\[tag=mj_deco,\S+ at @s run (.+)$", pack[f"function/{name}.mcfunction"], re.M
        )
        assert gone and gone[1] == away
    assert away in pack["function/classement/part.mcfunction"].splitlines()
    lines = pack["function/efface.mcfunction"].splitlines()
    unnamed = lines.index("data remove entity @s CustomName")
    assert unnamed < next(k for k, line in enumerate(lines) if "efface_loin" in line)


def test_the_other_arenas_get_their_evening_back() -> None:
    assert "loup_garou/pret" in _data_pack()["function/phase/loup_garou_0.mcfunction"]
    assert "minijeux:arenes run time set 13000" in _wolves("pret")


def test_nobody_sees_what_a_hidden_player_holds() -> None:
    """An invisible player still shows the item in their hand to the seekers."""
    models = set(re.findall(r'item_model="minijeux:(\w+)"', "".join(_data_pack().values())))
    toile = ("pinceau_fin", "pinceau", "pinceau_large", "seau", "gomme", "annuler", "effacer")
    asleep = "nuit"  # worn by those who sleep in the hamlet: it only darkens their own screen
    # the wings of the founder: only put on in the lobby, and taken off in the tick that leaves it
    lobby = "ailes"
    tick = _data_pack()["function/tick.mcfunction"].splitlines()
    (trail,) = (k for k, line in enumerate(tick) if line.endswith("profil/trainee"))
    assert "unless score @s mj_lieu matches 1.. " in tick[trail]
    (off,) = (k for k, line in enumerate(tick) if line.endswith("profil/replie"))
    assert trail < off
    puts_on = [path for path, text in _data_pack().items() if 'item_model="minijeux:ailes"' in text]
    assert puts_on == ["function/profil/ailes.mcfunction"]
    models.remove(lobby)
    # the weapons of the Gun Game, where nobody hides
    for weapon in ("arquebuse", "kunai", "eventail"):
        held = [k for k, v in _data_pack().items() if f'item_model="minijeux:{weapon}"' in v]
        assert held and all(path.startswith("function/gun_game/") for path in held)
        models.remove(weapon)
    # the brushes and the other tools of the games where one draws
    for tool in (*toile, "mot", "fini", "coup_de_coeur"):
        held = [k for k, v in _data_pack().items() if f'item_model="minijeux:{tool}"' in v]
        drawn = ("function/toile/", "function/pictionary/", "function/telephone/")
        assert held and all(path.startswith(drawn) for path in held)
        models.remove(tool)
    # the blade, the mask and the map of the impostor game: only drawn for the player who holds them
    with zipfile.ZipFile(io.BytesIO(_players_pack())) as archive:
        for secret in ("lame_ombre", "esprit", "carte"):
            model = json.loads(archive.read(f"assets/minijeux/items/{secret}.json"))["model"]
            shown = {view for case in model["cases"] for view in case["when"]}
            assert shown == {"gui", "firstperson_righthand", "firstperson_lefthand"}
            assert model["fallback"] == {"type": "minecraft:empty"}
            models.remove(secret)
    assert models == {"lit", "masque", "clochette", asleep}
    with zipfile.ZipFile(io.BytesIO(_players_pack())) as archive:
        assert json.loads(archive.read(f"assets/minijeux/items/{asleep}.json"))["model"] == {
            "type": "minecraft:empty"
        }
        for name in models - {asleep}:
            model = json.loads(archive.read(f"assets/minijeux/items/{name}.json"))["model"]
            assert model["property"] == "minecraft:display_context"
            assert model["cases"] == [
                {
                    "when": ["thirdperson_lefthand", "thirdperson_righthand"],
                    "model": {"type": "minecraft:empty"},
                }
            ]


def test_hitboxes_do_not_show_who_is_a_block() -> None:
    """F3+B draws an arrow for every entity that is not invisible, even inside a block."""
    summoned = [
        line
        for line in _data_pack()["function/hide_seek/pose.mcfunction"].splitlines()
        if line.startswith("summon ") and not line.startswith("summon marker ")  # never sent
    ]
    assert summoned
    assert all('"Bukkit.invisible":1b' in line for line in summoned)


def test_the_players_pack_is_the_published_one() -> None:
    """The game refuses a pack whose checksum differs from the server's settings."""
    import hashlib

    data = _players_pack()
    digest = hashlib.sha1(data, usedforsecurity=False).hexdigest()
    assert digest == minigames_bundle().properties["resource-pack-sha1"]
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert "pack.mcmeta" in archive.namelist()


def test_older_versions_read_the_export_of_other_servers() -> None:
    assert PackageSettings.model_fields["minigames"].default is False


def test_a_transferred_server_stays_a_minigames_server(
    client: TestClient, setup: Setup, games: Modrinth, tmp_path: Path
) -> None:
    world = World(client, setup)
    try:
        original = _minigames(client).json()["id"]
        assert _wait(client, original)["phase"] == "done"
        settings = setup.servers_dir / original / "plugins/Akropolis/config.yml"
        settings.write_text("changed: by hand\n", encoding="utf-8")
        _backup(world, original)
        package = _package(world, original, tmp_path)
        games.documents.clear()  # the import takes everything from the file

        job = _import(world, package)

        assert job.phase is ImportPhase.DONE, job.error_message
        assert client.get(f"/api/v1/servers/{job.server_id}").json()["minigames"] is True
        copied = setup.servers_dir / str(job.server_id) / "plugins/Akropolis/config.yml"
        assert copied.read_text("utf-8") == "changed: by hand\n"
    finally:
        world.manager.shutdown(timeout=2)


def test_only_a_world_holding_the_games_can_be_chosen(
    client: TestClient, setup: Setup, games: Modrinth
) -> None:
    server_id = _minigames(client).json()["id"]
    assert _wait(client, server_id)["phase"] == "done"
    folder = setup.servers_dir / server_id
    for name in ("Survie", "Copie"):
        (folder / name).mkdir()
        (folder / name / "level.dat").write_bytes(LEVEL)
    (folder / "Copie" / Path(DATAPACK).relative_to("world")).mkdir(parents=True)

    def choose(name: str) -> tuple[int, str]:
        response = client.put(
            f"/api/v1/servers/{server_id}/worlds/current",
            json={"name": name, "expected_current": "world"},
        )
        return response.status_code, response.json()["error"]["code"] if response.content else ""

    assert choose("Survie") == (409, "minigames_world")
    refused = client.put(
        f"/api/v1/servers/{server_id}/properties", json={"changes": {"level-name": "Nouveau"}}
    )
    assert refused.json()["error"]["code"] == "minigames_world"
    assert choose("Copie") == (204, "")


# --------------------------------------------------------------------------- update (ADR 0054)


def _older(client: TestClient, setup: Setup) -> tuple[str, Path]:
    """A server made before the evening panel, with settings of its own."""
    server_id = _minigames(client).json()["id"]
    assert _wait(client, server_id)["phase"] == "done"
    folder = setup.servers_dir / server_id
    (folder / DATAPACK / "minecontrol.json").unlink()
    (folder / DATAPACK / "old.txt").write_text("old", encoding="utf-8")
    (folder / "plugins/Akropolis/config.yml").write_text("changed: by hand\n", encoding="utf-8")
    (folder / "spigot.yml").write_text("changed: by hand\n", encoding="utf-8")
    update_properties(folder, {"view-distance": "7", "resource-pack-sha1": "old"})
    return server_id, folder


def _update(client: TestClient, server_id: str) -> Any:
    return client.post(f"/api/v1/servers/{server_id}/minigames/update")


def test_an_older_server_is_updated(client: TestClient, setup: Setup, games: Modrinth) -> None:
    server_id, folder = _older(client, setup)
    view = client.get(f"/api/v1/servers/{server_id}/minigames").json()
    assert view["update_available"] is True

    response = _update(client, server_id)

    assert response.status_code == 200, response.text
    assert response.json()["update_available"] is False
    assert not (folder / DATAPACK / "old.txt").exists()
    hub = yaml.safe_load((folder / "plugins/Akropolis/config.yml").read_text("utf-8"))
    assert hub["kept"] == "by the plugin"
    properties = read_properties(folder / "server.properties")
    assert properties["view-distance"] == "7"  # the user's
    assert properties["resource-pack-sha1"] == minigames_bundle().properties["resource-pack-sha1"]
    assert (folder / "spigot.yml").read_text("utf-8") == "changed: by hand\n"
    kept = folder / "minigames-previous"
    assert (kept / DATAPACK / "old.txt").read_text("utf-8") == "old"
    assert (kept / "plugins/Akropolis/config.yml").read_text("utf-8") == "changed: by hand\n"
    assert "old" in (kept / "server.properties").read_text("utf-8")
    assert not (folder / ".minigames.part").exists()

    assert _update(client, server_id).status_code == 200  # again: same result


def _chat_setting(folder: Path) -> Any:
    settings = yaml.safe_load((folder / "config/paper-world-defaults.yml").read_text("utf-8"))
    return settings["scoreboards"]["use-vanilla-world-scoreboard-name-coloring"]


def test_the_chat_shows_the_titles(client: TestClient, setup: Setup, games: Modrinth) -> None:
    """Paper leaves the teams, hence the titles, out of the chat unless told."""
    server_id, folder = _older(client, setup)
    assert _chat_setting(folder) is True  # a new server; Paper writes the rest of the file

    path = folder / "config/paper-world-defaults.yml"
    path.write_text(  # as Paper writes it, with its comments and the user's settings
        "# Paper\n_version: 31\nscoreboards:\n  allow-non-player-entities-on-scoreboards: true\n"
        "  use-vanilla-world-scoreboard-name-coloring: false\nspawn:\n  monsters: 12\n",
        encoding="utf-8",
    )
    assert _update(client, server_id).status_code == 200
    assert path.read_text("utf-8") == (
        "# Paper\n_version: 31\nscoreboards:\n  allow-non-player-entities-on-scoreboards: true\n"
        "  use-vanilla-world-scoreboard-name-coloring: true\nspawn:\n  monsters: 12\n"
    )

    path.unlink()
    assert _update(client, server_id).status_code == 200
    assert _chat_setting(folder) is True


def test_blocks_placed_very_fast_are_all_accepted(
    client: TestClient, setup: Setup, games: Modrinth
) -> None:
    """Beyond nine clicks in 0.3 s, Paper drops the next ones: the blocks are not there."""
    server_id, folder = _older(client, setup)
    path = folder / "config/paper-global.yml"
    limit = "spam-limiter"
    written = yaml.safe_load(path.read_text("utf-8"))
    assert written[limit]["incoming-packet-threshold"] == "disabled"

    path.write_text(  # as Paper writes it
        "_version: 31\nspam-limiter:\n  incoming-packet-threshold: 300\n  tab-spam-limit: 500\n"
        "timings:\n  enabled: true\n",
        encoding="utf-8",
    )
    assert _update(client, server_id).status_code == 200
    assert path.read_text("utf-8") == (
        "_version: 31\nspam-limiter:\n  incoming-packet-threshold: disabled\n"
        "  tab-spam-limit: 500\n"
        "timings:\n  enabled: true\n"
    )


def test_the_update_follows_the_chosen_world(
    client: TestClient, setup: Setup, games: Modrinth
) -> None:
    server_id, folder = _older(client, setup)
    (folder / "world").rename(folder / "Copie")
    update_properties(folder, {"level-name": "Copie"})
    assert _update(client, server_id).json()["update_available"] is False
    assert (folder / "Copie/datapacks/minecontrol-minijeux/minecontrol.json").is_file()
    assert not (folder / "world").exists()


def test_a_failed_update_changes_nothing(
    client: TestClient, setup: Setup, games: Modrinth, monkeypatch: pytest.MonkeyPatch
) -> None:
    server_id, folder = _older(client, setup)

    def state() -> dict[str, bytes]:
        files = [path for path in folder.rglob("*") if path.is_file()]
        return {
            path.relative_to(folder).as_posix(): path.read_bytes()
            for path in files
            if "minigames-previous" not in path.parts
        }

    before = state()
    rename = rename_with_retry

    def fail(source: Path, target: Path, **options: Any) -> None:
        if target == folder / DATAPACK and ".minigames.part" in source.parts:
            raise PermissionError("in use")
        rename(source, target, **options)

    monkeypatch.setattr(minigames, "rename_with_retry", fail)
    response = _update(client, server_id)
    assert (response.status_code, response.json()["error"]["code"]) == (409, "server_files_in_use")
    assert state() == before


def test_the_update_needs_the_plugins(client: TestClient, setup: Setup, games: Modrinth) -> None:
    server_id, folder = _older(client, setup)
    next((folder / "plugins").glob("[Aa]kropolis*.jar")).unlink()
    response = _update(client, server_id)
    assert (response.status_code, response.json()["error"]["code"]) == (
        409,
        "minigames_plugin_missing",
    )
    assert (folder / DATAPACK / "old.txt").exists()


def _before_the_player_list(client: TestClient, setup: Setup) -> tuple[str, Path]:
    """A server made when the bundle had one plugin less."""
    server_id, folder = _older(client, setup)
    shutil.rmtree(folder / "plugins/TAB")
    app: Any = client.app
    with app.state.database.session() as session:
        row = (
            session.query(InstalledPlugin).filter_by(server_id=server_id, project_name="TAB").one()
        )
        (folder / "plugins" / row.file_name).unlink()
        session.delete(row)
        session.commit()
    return server_id, folder


def test_the_update_adds_a_plugin_the_server_never_had(
    client: TestClient, setup: Setup, games: Modrinth
) -> None:
    server_id, folder = _before_the_player_list(client, setup)

    response = _update(client, server_id)

    assert response.status_code == 200, response.text
    assert (folder / "plugins/TAB/config.yml").is_file()
    plugins = client.get(f"/api/v1/servers/{server_id}/plugins").json()["items"]
    pinned = {plugin.version_id for plugin in minigames_bundle().plugins}
    assert {item["origin"]["version_id"] for item in plugins} == pinned


def test_an_update_without_the_new_plugin_changes_nothing(
    client: TestClient, setup: Setup, games: Modrinth
) -> None:
    server_id, folder = _before_the_player_list(client, setup)
    plugin = next(p for p in minigames_bundle().plugins if p.name == "TAB")
    games.documents[f"/v2/project/{plugin.project_id}/version"] = []

    response = _update(client, server_id)

    assert (response.status_code, response.json()["error"]["code"]) == (
        503,
        "minigames_plugin_unavailable",
    )
    assert (folder / DATAPACK / "old.txt").exists()
    assert len(list((folder / "plugins").glob("*.jar"))) == len(minigames_bundle().plugins) - 1


def test_a_failed_update_does_not_keep_the_new_plugin(
    client: TestClient, setup: Setup, games: Modrinth, monkeypatch: pytest.MonkeyPatch
) -> None:
    server_id, folder = _before_the_player_list(client, setup)

    def fail(*_: Any) -> None:
        raise ConflictError("server_files_in_use", "In use.")

    monkeypatch.setattr(minigames_evening, "update_minigames", fail)
    assert _update(client, server_id).status_code == 409
    assert len(list((folder / "plugins").glob("*.jar"))) == len(minigames_bundle().plugins) - 1
    plugins = client.get(f"/api/v1/servers/{server_id}/plugins").json()["items"]
    assert len(plugins) == len(minigames_bundle().plugins) - 1


def test_the_update_needs_a_stopped_server(
    client: TestClient, setup: Setup, games: Modrinth
) -> None:
    server_id, folder = _older(client, setup)
    app: Any = client.app
    running = StatusView(ServerStatus.RUNNING, None)
    app.dependency_overrides[get_lifecycle] = lambda: SimpleNamespace(status=lambda _: running)
    try:
        response = _update(client, server_id)
    finally:
        app.dependency_overrides.clear()
    assert (response.status_code, response.json()["error"]["code"]) == (409, "server_running")
    assert (folder / DATAPACK / "old.txt").exists()


def test_nobody_is_seen_dying_when_a_character_goes_away() -> None:
    """« kill » plays the death where a being stands: it is taken away first."""
    pack = {
        name.removeprefix("function/").removesuffix(".mcfunction"): text.splitlines()
        for name, text in _data_pack().items()
        if name.startswith("function/")
    }
    bodies = [
        re.search(r"summon (?:mannequin|item_display) .*?Tags:\[([^\]]*)\]", line)
        for lines in pack.values()
        for line in lines
        if "summon mannequin" in line or '"mj_mo"' in line
    ]
    tags = {tag.strip('"') for found in bodies if found for tag in found[1].split(",")}
    assert {"mj_km_fille", "mj_km_elle", "mj_hn_elle"} <= tags

    def of_a_character(selector: str) -> bool:
        kind = re.search(r"type=(!?)(#?[\w:]+)", selector)
        if kind and not kind[1] and kind[2] not in ("mannequin", "item_display"):
            return False
        if re.search("tag=mj_pr_(aile|sacre)", selector):  # the founder's: drawn, nothing falls
            return False
        return bool(kind and kind[2] == "mannequin") or bool(
            tags & set(re.findall(r"tag=(\w+)", selector))
        )

    wrong = []
    for name, lines in pack.items():
        for line in lines:
            for killed in re.findall(r"\bkill (@e\[[^\]]*\])", line):
                if of_a_character(killed) and "mj_parti" not in killed:
                    wrong.append((name, line[:120]))
            who = re.findall(r"\bas (@\w(?:\[[^\]]*\])?)", line)
            if not who or not of_a_character(who[-1]):
                continue
            called = re.search(r"run function minijeux:(\S+)", line)
            kills = "run kill @s" in line or (called and "kill @s" in pack.get(called[1], []))
            if kills and not (called and called[1] == "efface"):
                wrong.append((name, line[:120]))
    assert not wrong
    gone = pack["efface"]
    assert gone[0] == "execute if entity @s[tag=mj_mo] on passengers run kill @s"  # its bones
    assert gone[1] == "execute unless entity @s[type=mannequin] run return run kill @s"
    assert gone[-1] == "schedule function minijeux:efface_loin 2t append"  # not in the same tick
    assert "tp @s ~ ~-400 ~" in gone
    assert pack["efface_loin"] == ["kill @e[type=mannequin,tag=mj_parti]"]


def test_every_number_one_divides_by_is_known() -> None:
    """« #20 » is twenty only once it was set: without it, the command does nothing at all."""
    pack = _data_pack()
    used = {
        n: name
        for name, text in pack.items()
        if name.endswith(".mcfunction")
        for n in re.findall(r"[%*/]= #(\d+) mj_n", text)
    }
    known = {n for text in pack.values() for n in re.findall(r"players set #(\d+) mj_n \1\b", text)}
    assert used
    assert not {n: used[n] for n in used.keys() - known}
