"""The player list, the same everywhere, and the groups made with /party (ADR 0071)."""

import io
import json
import re
import zipfile
from typing import Any

import pytest
from test_minigames_create import _data_pack, _players_pack, _settings

from minecontrol.services.minigames import minigames_bundle

BUNDLE = minigames_bundle()
GAMES = [game.id for game in BUNDLE.games]
ARENAS = [*GAMES, *(room for room, _ in BUNDLE.rooms)]
DUELS = ("hikabrain", "bedwars", "rush", "tours", "towers", "peinture", "banniere")
LIMITED = ("hanako", "kamikakushi", "telephone", "imposteur")  # fewer places than the server
MAPPED = ("jump", "hide_seek", "dropper", "bateaux", "elytres")
GAME_OF = {**{game: game for game in GAMES}, **dict(BUNDLE.rooms)}


def _changes(path: str) -> dict[str, Any]:
    """What we change in the settings of a plugin."""
    changed: dict[str, Any] = {}
    for keys, value in next(patch for patch in BUNDLE.patches if patch.path == path).set:
        node = changed
        for key in keys[:-1]:
            node = node.setdefault(key, {})
        node[keys[-1]] = value
    return changed


def _function(name: str) -> str:
    return _data_pack()[f"function/{name}.mcfunction"]


# --------------------------------------------------------------------------- the player list


def _header() -> list[str]:
    patch = next(patch for patch in BUNDLE.patches if patch.path == "plugins/TAB/config.yml")
    assert ["header-footer", "designs", "world-test"] in patch.remove, "one design for every world"
    header: list[str] = _changes(patch.path)["header-footer"]["designs"]["default"]["header"]
    return header


def test_the_player_list_has_its_header_in_the_games_too() -> None:
    """The plugin of the lobby takes its own away as soon as a player leaves the lobby."""
    assert _changes("plugins/Akropolis/config.yml")["tablist"]["enabled"] is False
    assert _header()


def test_the_plugin_of_the_player_list_does_nothing_else() -> None:
    """Teams, names and numbers of the list belong to the games."""
    changes = _changes("plugins/TAB/config.yml")
    for feature in ("tablist-name-formatting", "scoreboard-teams", "playerlist-objective"):
        assert changes[feature]["enabled"] is False
    assert changes["proxy-support"]["enabled"] is False


def test_the_header_hides_the_pills_behind_it() -> None:
    """The list starts ten pixels from the top of the screen, over the two rows of pills."""
    header = _header()
    letters = re.sub(r"<[^>]*>", "", header[0])
    with zipfile.ZipFile(io.BytesIO(_players_pack())) as pack:
        from PIL import Image

        font = json.loads(pack.read("assets/minijeux/font/banniere.json"))["providers"]
        pictures = [p for p in font if p["type"] == "bitmap"]
        assert {c for p in pictures for row in p["chars"] for c in row} <= set(letters)
        wide = 0
        for picture in pictures:
            name = picture["file"].removeprefix("minijeux:")
            image = Image.open(io.BytesIO(pack.read(f"assets/minijeux/textures/{name}"))).convert(
                "RGBA"
            )
            assert image.getchannel("A").getextrema() == (255, 255), "the pills would show through"
            top = 10 + 7 - picture["ascent"]
            assert top <= 3  # of the first pill
            assert top + picture["height"] >= 35  # under the second one
            # the names start below the picture
            assert 10 + 9 * len(header) >= top + picture["height"] - 1
            wide += image.width
    assert 240 <= wide <= 290  # the game cuts longer lines on a small window
    assert not any(header[1:])


# --------------------------------------------------------------------------- /party


def _party() -> dict[str, Any]:
    party: dict[str, Any] = _settings("zMenu/commands/groupe.yml")["commands"]["party"]
    return party


def test_what_a_player_types_is_never_run() -> None:
    """The text goes to a storage, and is only ever compared."""
    party = _party()
    assert {"groupe", "p"} <= set(party["aliases"])
    commands = party["actions"][0]["commands"]
    typed = [line for line in commands if "%action%" in line or "%joueur%" in line]
    assert len(typed) == 2
    for line in typed:
        assert re.fullmatch(
            r'data modify storage minijeux:groupe \w+ set value "%(action|joueur)%"', line
        )
    for name, text in _data_pack().items():
        if name.startswith("function/groupe/"):
            assert "$(dit)" not in text
            assert "$(nom)" not in text


@pytest.mark.parametrize(
    ("words", "function"),
    [
        (("inviter", "invite", "add"), "invite"),
        (("accepter", "accept", "rejoindre", "join"), "accepte"),
        (("refuser", "deny"), "refuse"),
        (("quitter", "leave"), "quitte"),
        (("exclure", "kick"), "exclut"),
        (("chef", "promote"), "nomme"),
        (("dissoudre", "disband"), "dissout"),
    ],
)
def test_french_and_usual_words_do_the_same(words: tuple[str, ...], function: str) -> None:
    text = _function("groupe/commande")
    for word in words:
        assert re.search(
            rf'if data storage minijeux:groupe \{{dit:"{word}"\}} run return run '
            rf"function minijeux:groupe/{function}\n",
            text,
        ), word


def test_every_click_of_the_chat_is_allowed_to_players() -> None:
    """A player may only run « trigger », or a command open to all."""
    for name, text in _data_pack().items():
        if name.startswith("function/groupe/"):
            for command in re.findall(
                r'command: ?"([^"]+)"', text.replace('"command":', "command:")
            ):
                assert re.match(r"trigger mj_groupe set |suggest|party|\w+ spectate$", command), (
                    command
                )
    assert "scoreboard players enable @a mj_groupe" in _function("seconde")


@pytest.mark.parametrize("arena", ARENAS)
def test_the_group_follows_its_leader_into_every_arena(arena: str) -> None:
    number, game = ARENAS.index(arena) + 1, GAME_OF[arena]
    line = next(
        line
        for line in _function("groupe/entre").splitlines()
        if f"if score #lieu mj_n matches {number} " in line
    )
    if game in DUELS:
        assert line.endswith(f"function minijeux:salon/{game}/suit_{arena}")
    elif game in MAPPED:
        assert line.endswith(f"function minijeux:carte/{game}/va_{arena}")
    elif game in LIMITED:
        assert line.endswith(f"function minijeux:places/{game}/va")
    else:
        assert line.endswith(f"function minijeux:groupe/entre_{arena}")
        assert f'veille/entre {{i:"{arena}"}}' in _function(f"groupe/entre_{arena}")


def test_nobody_is_taken_out_of_a_game() -> None:
    """Who plays elsewhere gets a link; who is already on the way is left alone."""
    text = _function("groupe/emmene")
    moved = next(line for line in text.splitlines() if line.endswith("minijeux:groupe/entre"))
    for arena in ARENAS:
        assert f"tag=!mj_{arena}," in moved.replace("]", ",")
    assert "unless score @s mj_va matches 1.." in moved


def test_only_the_leader_invites_and_rules() -> None:
    for name in ("invite", "exclut", "nomme", "dissout"):
        first = _function(f"groupe/{name}")
        assert "tag=mj_gr_chef" in first or "tag=!mj_gr_chef" in first, name


def test_an_invitation_ends_after_a_minute() -> None:
    assert "scoreboard players set @a[tag=mj_gr_vise] mj_gr_inv_t 60" in _function("groupe/invite")
    assert "scores={mj_gr_inv_t=1..}] run function minijeux:groupe/attente" in _function(
        "groupe/seconde"
    )


@pytest.mark.parametrize("game", DUELS)
def test_a_group_picks_a_room_with_a_place_for_everybody(game: str) -> None:
    halls = [arena for arena in ARENAS if GAME_OF[arena] == game]
    pack = _data_pack()
    sizes = [
        int(name.rsplit("_", 1)[1].split(".")[0])
        for name in pack
        if re.fullmatch(rf"function/salon/{game}/joue_\d+\.mcfunction", name)
    ]
    assert sizes
    for size in sizes:
        lines = _function(f"salon/{game}/joue_{size}").splitlines()
        assert "execute if entity @s[tag=mj_gr_chef] run function minijeux:groupe/combien" in lines
        roomy = [k for k, line in enumerate(lines) if ">= #besoin mj_n" in line]
        opens = [k for k, line in enumerate(lines) if f"/ouvre_{halls[0]}_{size}" in line]
        tight = [
            k
            for k, line in enumerate(lines)
            if f"/ouvert run return run function minijeux:salon/{game}/va_" in line
            and "#besoin" not in line
        ]
        assert len(roomy) == len(tight) == len(halls)
        assert max(roomy) < min(opens) < min(tight), "a full group first, a split one last"


@pytest.mark.parametrize("game", DUELS)
def test_friends_of_a_group_share_a_team_when_it_has_room(game: str) -> None:
    for hall in (arena for arena in ARENAS if GAME_OF[arena] == game):
        text = _function(f"salon/{game}/ensemble_{hall}")
        assert "unless score #n mj_n matches 2.." in text
        assert f"if score #n mj_n > #{hall}_mode mj_n" in text
        assert "mj_eq=0" in _function(f"salon/{game}/ensemble_{hall}_1")  # who chose keeps it


def test_the_lobby_has_an_item_for_the_group() -> None:
    items = _changes("plugins/Akropolis/config.yml")["custom_join_items"]["items"]
    assert items["groupe"]["actions"] == ["[COMMAND] party"]
    assert len({item["slot"] for item in items.values()} | {8}) == len(items) + 1
