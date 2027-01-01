"""Kamikakushi, chapters 3 to 6: village, doctor's house, tree, way back (ADR 0081)."""

import re

from support.minigames_kamikakushi import GAME, _all, _function, _spoken
from support.minigames_pack import _data_pack

HOUSES = range(1, 8)


def _score(name: str) -> str:
    return rf"#{GAME}_{name} mj_n"


def _reached(start: str) -> set[str]:
    """Every function that a function leads to, without entering another scene."""
    functions, seen, todo = _all(), set[str](), [start]
    while todo:
        name = todo.pop()
        if name in seen or name not in functions:
            continue
        seen.add(name)
        if name.startswith("acte_") and name != start:
            continue
        todo += re.findall(rf"function minijeux:{GAME}/(\w+)", functions[name])
    return seen


# ---------------------------------------------------------------------- the village
def test_there_is_one_bowl_too_many_in_every_house_but_one() -> None:
    lot = _function("repas_tirage")
    assert re.search(_score("juste") + r" run random value 1\.\.7", lot)
    for k in HOUSES:
        drawn = re.search(_score(f"ph{k}") + r" run random value (\d)\.\.(\d)", lot)
        assert drawn, k
        assert 2 <= int(drawn[1]) < int(drawn[2]) <= 5
        assert f"scoreboard players add #{GAME}_bo{k} mj_n 1" in lot
        exact = (
            rf"if score #{GAME}_juste mj_n matches {k} "
            rf"run scoreboard players remove #{GAME}_bo{k} mj_n 1"
        )
        assert re.search(exact, lot), k


def test_the_wrong_house_costs_something_and_the_right_one_goes_on() -> None:
    touched = _function("photo")
    assert f"minijeux:{GAME}/photo_fausse" in touched
    assert f"minijeux:{GAME}/acte_14" in _function("photo_juste")
    assert "_cgt mj_n" in _function("photo_fausse")  # they come sooner


def test_only_who_answers_the_telephone_hears_it() -> None:
    told = [line for line in _spoken("combine_dit").splitlines() if "tellraw" in line]
    assert len(told) == len(HOUSES)
    assert all("tellraw @s " in line for line in told)
    # and it can be heard again, by somebody who comes back to the same telephone
    assert re.search(r"_tel mj_n matches 1\.\.2", _function("combine"))


def test_the_village_goes_dark_house_by_house() -> None:
    """What is put out is lit again for the next game, house by house."""
    closed = _function("ferme").splitlines()
    for k in HOUSES:
        out = re.findall(r"setblock (\S+ \S+ \S+) (\S+)", _function(f"eteint_{k}"))
        assert len(out) >= 4, k
        for spot, block in out:
            assert not block.startswith("lantern"), spot
            assert any(line.startswith(f"setblock {spot} lantern") for line in closed), spot


def test_the_procession_only_spares_who_hides_without_a_light() -> None:
    look = _function("cortege_voit")
    assert look.count("mj_km_abri") >= 2
    assert "mj_km_lampe=1" in look or "mj_km_lampe matches 1" in look
    shelter = _function("abri")
    assert shelter.count("tag @s add mj_km_abri") == len(HOUSES)
    # somebody who has never seen them has the time to find a door
    warned = int(re.findall(r"_cgt mj_n matches (\d+) run", _function("cortege"))[0])
    assert warned >= 200


# ---------------------------------------------------------------------- the house of the doctor
def test_what_one_wing_shows_is_only_explained_in_the_other() -> None:
    for wing, other in (("o", "e"), ("e", "o")):
        table = _function(f"dossiers_{wing}")
        assert re.findall(r"\$\((\w)\d\)", table) == [other] * 6
    lots = "".join(text for name, text in _all().items() if name.startswith("lits"))
    for wing in "oe":
        for k in range(1, 7):
            assert f"_{wing}{k} mj_n" in lots


def test_the_doors_of_the_wings_never_keep_somebody_alone() -> None:
    split = _function("ailes")
    assert f"minijeux:{GAME}/ailes_ferme" in split
    assert f"minijeux:{GAME}/ailes_ouvre" in split
    assert re.search(r"#seul mj_n matches 2\.\.", split)


def test_the_patient_only_takes_who_looks_at_her() -> None:
    seen = _function("patiente_vue")
    assert "distance=.." in seen
    rush = re.search(r"mj_km_vu matches (\d+)\.\. run", _function("patiente"))
    assert rush
    assert int(rush[1]) >= 24, "less than a second is a trap, not a rule"


# ---------------------------------------------------------------------- the tree
def test_the_lanterns_are_lit_in_the_order_of_the_years() -> None:
    touched = _function("lampion")
    assert f"minijeux:{GAME}/lampion_juste" in touched
    assert f"minijeux:{GAME}/lampion_faux" in touched
    assert re.search(
        _score("suite5") + r" matches 7\.\. run function \S+/escalier", _function("lampion_juste")
    )
    years = [int(y) for y in re.findall(r"\b(19\d\d|20\d\d)\b", _spoken("aide_lanternes_2"))]
    assert years == sorted(years)
    assert len(years) == 7


def test_the_dark_leaves_the_time_to_reach_a_light() -> None:
    dark = _function("nuit")
    taken = re.search(r"mj_km_nuit matches (\d+)\.\. run", dark)
    assert taken
    assert int(taken[1]) >= 5  # seconds
    assert "mj_km_refuge" in dark


def test_the_three_clues_leave_one_name() -> None:
    names = 4
    for name in range(1, names + 1):
        crossed = {(name + j - 1) % names + 1 for j in (1, 2, 3)}
        assert crossed == set(range(1, names + 1)) - {name}
    lot = _function("nom_tirage")
    assert re.search(_score("nom") + rf" run random value 1\.\.{names}", lot)
    for j in (1, 2, 3):
        told = re.findall(r"_el(\d) mj_n matches (\d) .*tellraw", _spoken(f"trace_{j}"))
        assert {(int(a), int(b)) for a, b in told} == {(j, name) for name in range(1, names + 1)}


def test_a_name_is_never_given_by_a_single_click() -> None:
    assert re.search(r"_choix mj_n", _function("plaque"))
    assert "Touche encore" in _spoken("plaque_vise")
    chosen = _function("plaque_dite")
    assert f"scoreboard players set #{GAME}_fin_nom mj_n 1" in chosen
    assert f"scoreboard players set #{GAME}_fin_nom mj_n 2" in chosen


# ---------------------------------------------------------------------- the way back
def test_nobody_is_left_behind_in_the_flight() -> None:
    """Caught there, one starts the passage again: there is nobody behind to open a prison."""
    assert f"minijeux:{GAME}/rattrape" in _function("choc")
    assert "mj_km_prise" not in _function("rattrape")
    steps = re.findall(r"_etape mj_n matches (\d) run", _function("rattrape"))
    assert steps == ["0", "1", "2"]


def test_the_doors_of_the_train_close_with_everybody_inside() -> None:
    closed = _function("portes_closes")
    assert re.search(r"tp @s .+", _function("dedans"))
    assert f"minijeux:{GAME}/dedans" in closed


def test_both_endings_finish_the_story() -> None:
    functions = _all()
    assert re.search(r"_fin_nom mj_n matches 1 run function \S+/fin_bonne", functions["scene_21"])
    assert re.search(r"_fin_nom mj_n matches 2 run function \S+/fin_autre", functions["scene_21"])
    for ending in ("fin_bonne", "fin_autre"):
        assert {"sauve", "fin"} <= _reached(ending), ending


def test_the_story_can_be_finished_by_one_player() -> None:
    """No step waits for two players: who is alone counts for everybody."""
    assert re.search(r"#seul mj_n matches \.\.1 run", _function("ailes"))
    assert "limit=1" in _function("fin_autre_choisit")


def test_every_shelter_and_every_prison_is_in_the_arena() -> None:
    for name in ("cachot", "acte_13", "acte_15", "acte_17"):
        for x, y, z in re.findall(r"tp (?:@\S+) (-\d+\S*) (\d+\S*) (-?\d+\S*)", _function(name)):
            assert -3612 <= float(x) <= -3388, name
            assert 60 <= float(y) <= 300, name
            assert -112 <= float(z) <= 112, name


def test_the_help_says_plainly_what_nobody_found() -> None:
    pack = _data_pack()
    for name in ("repas", "appels", "clinique", "lanternes", "plaques"):
        for j in (1, 2, 3):
            assert f"function/{GAME}/aide_{name}_{j}.mcfunction" in pack, (name, j)
