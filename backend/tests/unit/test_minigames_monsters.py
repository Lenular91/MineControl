"""The creatures of the two horror games: models of the pack, moved by functions (ADR 0077)."""

import json
import re
import subprocess
import sys
import zipfile
from functools import cache
from io import BytesIO
from pathlib import Path

import pytest

from support.minigames_pack import _data_pack, _players_pack, shipped

GAMES = ("hanako", "kamikakushi")
CREATURES = {
    "hanako": {"hanako"},
    "kamikakushi": {"compteuse", "fille", "controleur", "rampante"},
}


@cache
def _pack() -> dict[str, bytes]:
    with zipfile.ZipFile(BytesIO(_players_pack())) as z:
        return {name: z.read(name) for name in z.namelist()}


@cache
def _functions() -> dict[str, str]:
    return {
        name.removeprefix("function/").removesuffix(".mcfunction"): text
        for name, text in _data_pack().items()
        if name.startswith("function/")
    }


def _lines(game: str) -> list[tuple[str, str]]:
    return [
        (name, line)
        for name, text in _functions().items()
        if name.startswith(f"{game}/")
        for line in text.splitlines()
    ]


def _bodies(game: str) -> dict[str, set[str]]:
    """Each creature of the game, by its label, and the bones it is summoned with."""
    found: dict[str, set[str]] = {}
    for _, line in _lines(game):
        for label in re.findall(r'"mj_mo","mj_mo_(\w+)"', line):
            found[label] = set(re.findall(r'"mj_mo_os","mj_mo_(\w+)"', line))
    return found


@pytest.mark.parametrize("game", GAMES)
def test_only_the_guardians_have_the_shape_of_a_player(game: str) -> None:
    """They take the faces of the players in one scene: that one is meant."""
    alike = {name for name, line in _lines(game) if "summon mannequin" in line}
    assert alike == ({"kamikakushi/passage_3"} if game == "kamikakushi" else set())
    seen = {label.rsplit("_", 1)[0] for label in _bodies(game)}
    assert seen >= CREATURES[game]


@pytest.mark.parametrize("game", GAMES)
def test_every_bone_that_is_shown_is_in_the_pack(game: str) -> None:
    pack = _pack()
    shown = {m for _, line in _lines(game) for m in re.findall(r"minijeux:(monstre/\w+)", line)}
    assert len(shown) > 10
    for name in shown:
        item = json.loads(pack[f"assets/minijeux/items/{name}.json"])
        model = json.loads(pack[f"assets/minijeux/models/{item['model']['model'][9:]}.json"])
        for picture in model["textures"].values():
            assert f"assets/minijeux/textures/{picture.removeprefix('minijeux:')}.png" in pack
        assert model["elements"], name


def test_the_game_accepts_every_model() -> None:
    """Out of -16 to 32, or turned too far, a whole model is refused and shows as a purple cube."""
    models = {k: json.loads(v) for k, v in _pack().items() if "/models/monstre/" in k}
    assert len(models) > 50
    for name, model in models.items():
        for part in model["elements"]:
            assert all(-16 <= v <= 32 for v in (*part["from"], *part["to"])), name
            assert all(a <= b for a, b in zip(part["from"], part["to"], strict=True)), name
            for face in part["faces"].values():
                assert all(0 <= v <= 16 for v in face["uv"]), name


def test_each_creature_walks_runs_and_stands() -> None:
    """The numbers of the three moves are those that « tic » writes: 1 stands, 2 walks, 3 runs."""
    functions = _functions()
    for game in GAMES:
        for label, bones in _bodies(game).items():
            if label.rsplit("_", 1)[0] not in CREATURES[game]:
                continue
            assert f"modele/{label}/tic" in functions, label
            assert f"function minijeux:modele/{label}/tic" in functions["modele/tic"]
            change = functions[f"modele/{label}/change"]
            for number, move in enumerate(("repos", "marche", "court"), 1):
                assert f"#a mj_n matches {number} run return run function" in change
                assert re.search(rf"matches {number} run .*modele/{label}/{move}$", change, re.M)
            for name, text in functions.items():
                if re.fullmatch(rf"modele/{label}/\w+_\d+", name):
                    assert set(re.findall(r"tag=mj_mo_(\w+)\]", text)) <= bones, name


def test_a_pose_that_is_asked_exists_and_is_given_back() -> None:
    functions = _functions()
    for game in GAMES:
        asked = {
            int(n)
            for _, line in _lines(game)
            for n in re.findall(r"players set @s mj_mo_a (\d+)", line)
        }
        known = {
            int(n)
            for label in _bodies(game)
            for n in re.findall(
                r"#a mj_n matches (\d+)", functions.get(f"modele/{label}/change", "")
            )
        }
        assert asked - {0}
        assert asked <= known | {0}
        assert 0 in asked, game  # it goes back to its own steps


def test_nothing_of_a_creature_stays_behind() -> None:
    """Its bones are other entities: they leave with it, and with the game."""
    assert _functions()["efface"].splitlines()[0] == (
        "execute if entity @s[tag=mj_mo] on passengers run kill @s"
    )
    for game, tag in (("hanako", "mj_hn_ent"), ("kamikakushi", "mj_km_ent")):
        assert any(
            f"as @e[tag={tag}] at @s run function minijeux:efface" in line
            for _, line in _lines(game)
        )
        for _, line in _lines(game):
            if '"mj_mo_os"' in line:
                bones = re.findall(r"Tags:\[([^\]]*\"mj_mo_os\"[^\]]*)\]", line)
                assert all(f'"{tag}"' in bone for bone in bones)


def test_the_pack_stays_light() -> None:
    told = json.loads(shipped().read("manifest.json"))["properties"]["resource-pack-prompt"]
    assert "moins de 5 Mo" in told  # what the window that offers it promises
    assert len(_players_pack()) < 5_000_000


@pytest.mark.parametrize(
    ("size", "says"),
    [
        (4_499_999, "texture pack: "),
        (4_500_000, "WARNING"),
        (4_999_999, "WARNING"),
        (5_000_000, None),
    ],
)
def test_the_build_warns_then_stops_when_the_pack_gets_heavy(size: int, says: str | None) -> None:
    code = f"import build; from moteur.archive import weighed; print(weighed({size}))"
    asked = subprocess.run(  # noqa: S603
        [sys.executable, "-X", "utf8", "-c", code],
        cwd=Path(__file__).resolve().parents[3] / "tools/minigames",
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if says is None:
        assert asked.returncode == 1 and "too heavy" in asked.stderr
    else:
        assert asked.returncode == 0 and asked.stdout.startswith(says), asked.stderr[-400:]
