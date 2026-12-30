"""Pictionary: one draws on a giant canvas, the others type what they see (ADR 0091)."""

import json
import re
import zipfile

from test_minigames_create import _data_pack, drawing

from minecontrol.services import minigames
from minecontrol.services.minigames import minigames_bundle

I = "#pictionary_"  # noqa: E741
WIDE, HIGH, STATES = 96, 56, 6
Words = list[dict[str, object]]


def _function(name: str, place: str = "pictionary") -> str:
    return _data_pack()[f"function/{place}/{name}.mcfunction"]


def _load() -> str:
    pack = _data_pack()
    return "\n".join(text for name, text in pack.items() if "mj_pi_pts dummy" in text)


def _words() -> list[Words]:
    found: list[Words] = []
    for k in (1, 2, 3):
        lines = re.findall(
            rf"^data modify storage minijeux:pictionary mots{k} append value (.*)$", _load(), re.M
        )
        found.append([json.loads(line) for line in lines])
    return found


def _letters() -> dict[str, str]:
    (table,) = re.findall(r"storage minijeux:toile lettres set value (\{.*\})", _load_all())
    held: dict[str, str] = json.loads(table)
    return held


def _load_all() -> str:
    return "\n".join(text for text in _data_pack().values() if "lettres set value" in text)


def test_the_game_is_there_and_can_be_tried_alone() -> None:
    (game,) = (game for game in minigames_bundle().games if game.id == "pictionary")
    assert (game.name, game.min_players) == ("Pictionary", 2)  # alone, a free canvas


def test_there_are_enough_words_and_none_comes_twice() -> None:
    levels = _words()
    assert all(len(level) >= 90 for level in levels)
    keys = [word["a"][0] for level in levels for word in level]  # type: ignore[index]
    assert len(keys) == len(set(keys))


def test_the_hints_never_give_the_word() -> None:
    for word in (word for level in _words() for word in level):
        name, hints = str(word["n"]), word["m"]
        assert isinstance(hints, list) and len(hints) == 3
        letters = sum(c.isalnum() for c in name)
        left = [str(hint).count("_") for hint in hints]
        assert left[0] == letters  # the first one only tells how long it is
        assert left[0] >= left[1] >= left[2] >= letters / 2, name


def test_an_answer_is_the_same_with_or_without_accents_and_capitals() -> None:
    letters = _letters()

    def read(text: str) -> str:
        return "".join(letters.get(c, "") for c in text)

    assert read("Éléphant") == read("ELEPHANT") == read("éléphant") == "elephant"
    assert read("Arc-en-ciel") == read("arc en ciel") == "arcenciel"
    assert read("un cœur !") == "uncoeur"
    for word in (word for level in _words() for word in level):
        answers = word["a"]
        assert isinstance(answers, list)
        assert read(str(word["n"])) == answers[0], word["n"]


def test_what_is_typed_is_never_run() -> None:
    """The words of a player only reach macros letter by letter, through a table of our own."""
    with zipfile.ZipFile(minigames.BUNDLE) as bundle:
        text = bundle.read("files/plugins/zMenu/commands/devine.yml").decode()
    lines = [line for line in text.splitlines() if "%mot%" in line]
    assert len(lines) == 1 and "data modify storage minijeux:toile dit set value" in lines[0]
    # it is removed first: an order that fails must not leave the words of somebody else
    assert text.index("data remove storage minijeux:toile dit") < text.index("%mot%")
    pack = _data_pack()
    for file, body in pack.items():
        if not file.startswith(("function/toile/", "function/pictionary/", "function/telephone/")):
            continue
        for line in body.splitlines():
            if line.startswith("$"):
                assert "$(dit)" not in line and "$(r)" not in line and "$(lu)" not in line, file
    assert set("".join(_letters().values())) <= set("abcdefghijklmnopqrstuvwxyz0123456789")


def test_the_first_ones_to_find_get_more() -> None:
    text = _function("trouve")
    gains = [
        int(gain)
        for gain in re.findall(
            r"pictionary_trouve mj_n matches \d+(?:\.\.)? run scoreboard players set #g mj_n (\d+)",
            text,
        )
    ]
    assert gains == sorted(gains, reverse=True) and len(set(gains)) == len(gains) >= 5
    drawer = [
        int(gain)
        for gain in re.findall(
            r"pictionary_niveau mj_n matches \d run scoreboard players add \S+ mj_pi_pts (\d+)",
            text,
        )
    ]
    assert drawer == [2, 3, 4]  # a harder word is worth more to who draws it


def test_a_hint_makes_the_answer_worth_less() -> None:
    """With two players only the time tells them apart."""
    text = _function("trouve")
    hints = [
        int(c)
        for c in re.findall(
            r"if score #pictionary_c mj_n matches (\d+) run function \S+/indice_",
            _function("partie"),
        )
    ]
    less = re.findall(
        r"if score #pictionary_c mj_n matches \.\.(\d+) run scoreboard players remove #g mj_n 2",
        text,
    )
    assert [int(c) for c in less] == hints and len(hints) == 2
    assert "if score #g mj_n matches ..0 run scoreboard players set #g mj_n 1" in text


def test_a_single_player_draws_at_a_time() -> None:
    """A tag given to « each one, unless somebody has it » goes to everybody at once."""
    given = [line for line in _function("suivant").splitlines() if "add mj_pi_dessine" in line]
    assert len(given) == 2
    assert all("limit=1]" in line and " as @a" not in line for line in given)


def test_nobody_answers_twice_and_who_draws_never_does() -> None:
    lines = _function("devine").splitlines()
    checked = next(k for k, line in enumerate(lines) if "/juste with storage" in line)
    before = "\n".join(lines[:checked])
    for tag in ("mj_pi_dessine", "mj_pi_trouve"):
        assert f"execute if entity @s[tag={tag}] run return run" in before
    assert f"unless score {I}e mj_n matches 2 run return run" in before


def test_the_turn_goes_on_when_the_one_who_draws_leaves() -> None:
    first = _function("oublie").splitlines()[0]
    assert "@s[tag=mj_pi_dessine]" in first and f"scoreboard players set {I}c mj_n 1" in first


def test_the_canvas_keeps_its_last_states_behind_it() -> None:
    blocks = {
        (x, y, z): block
        for (x1, y1, z1, x2, y2, z2), block in drawing("pictionary")
        for x in range(x1, x2 + 1)
        for y in range(y1, y2 + 1)
        for z in range(z1, z2 + 1)
    }
    (box,) = re.findall(
        r"fill (-?\d+) (\d+) (-?\d+) (-?\d+) (\d+) \3 white_concrete", _function("vide_1", "toile")
    )
    x, y, z, x2, y2 = map(int, box)
    assert (x2 - x + 1, y2 - y + 1) == (WIDE, HIGH)
    cells = [(a, b) for a in range(x, x2 + 1) for b in range(y, y2 + 1)]
    assert all(blocks[a, b, z] == "white_concrete" for a, b in cells)
    kept = re.findall(r"clone .* (-?\d+)$", _function("garde_1", "toile"), re.M)
    assert len(set(kept)) == STATES and z not in map(int, kept)
    for plane in map(int, kept):  # nothing of the map is lost there
        assert all((a, b, plane) not in blocks for a, b in cells)


def _reach() -> dict[int, list[tuple[int, int, int, int]]]:
    """What each tool paints around the point one looks at."""
    dab: dict[int, list[tuple[int, int, int, int]]] = {}
    for tool, *box in re.findall(
        r"#outil mj_n matches (\d) run fill ~(-?\d+) ~(-?\d+) ~ ~(-?\d+) ~(-?\d+) ~ \$\(c\)",
        _function("touche", "toile"),
    ):
        x1, y1, x2, y2 = map(int, box)
        dab.setdefault(int(tool), []).append((x1, y1, x2, y2))
    return dab


def test_the_brushes_go_from_a_fine_line_to_a_large_one() -> None:
    wide = {tool: max(x2 - x1 + 1 for x1, _, x2, _ in boxes) for tool, boxes in _reach().items()}
    assert wide == {1: 1, 2: 3, 3: 7, 5: 11}  # and the rubber


def test_no_brush_reaches_another_canvas() -> None:
    """A stroke may go on a little beyond the edge: other canvases of the house are near."""
    corners = [
        tuple(map(int, re.findall(r"#t[xyz] mj_n (-?\d+)", text)))
        for name, text in _data_pack().items()
        if name.startswith("function/toile/lieu_")
    ]
    assert len(corners) == 9
    held = re.findall(r"matches \.\.(-\d+) run scoreboard", _function("trait", "toile"))
    beyond = -int(held[0]) // 1000 + max(x2 for boxes in _reach().values() for *_, x2, _ in boxes)
    for a in corners:
        for b in corners:
            if a != b and a[2] == b[2]:
                assert abs(a[0] - b[0]) - WIDE > beyond or abs(a[1] - b[1]) - HIGH >= beyond


def test_the_words_go_when_a_turn_begins() -> None:
    """The word over the stage is the hint, never the word itself before the end."""
    assert "mot.vu set from storage minijeux:pictionary mot.m[0]" in _function("commence")
    shown = _function("montre")
    assert "mot.vu" in shown and "mot.n" not in shown
    assert "mot.vu set from storage minijeux:pictionary mot.n" in _function("fin_2")
