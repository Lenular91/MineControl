"""Fallen Kingdom map size, base spots and team splits."""

from minecontrol.services.fk_layout import (
    MAX_TEAMS,
    base_spots,
    border_side,
    pregen_radius,
    team_splits,
)


def test_border_side_follows_players_and_is_clamped() -> None:
    assert border_side(2) == 500
    assert border_side(10) == 1300
    assert border_side(16) == 1900
    assert border_side(40) == 2000


def test_base_spots_are_on_a_circle_at_equal_angles() -> None:
    assert base_spots(1000, 2) == [(300, 0), (-300, 0)]
    assert base_spots(1000, 4) == [(300, 0), (0, 300), (-300, 0), (0, -300)]
    spots = base_spots(1300, 3)
    assert len(spots) == 3 and spots[0] == (390, 0)


def test_pregen_radius_covers_half_the_side() -> None:
    assert pregen_radius(1300) == 1000
    assert pregen_radius(2000) == 1000
    assert pregen_radius(2001) == 2000


def test_splits_for_ten_players() -> None:
    splits = team_splits(10)
    labels = [split.label for split in splits]
    assert labels[:4] == ["5v5", "4v3v3", "3v3v2v2", "2v2v2v2v2"]
    assert next(split for split in splits if split.label == "5v5").even
    assert not next(split for split in splits if split.label == "4v3v3").even
    assert all(sum(split.sizes) == 10 for split in splits)


def test_twelve_players_offer_six_v_six() -> None:
    assert "6v6" in [split.label for split in team_splits(12)]


def test_no_split_below_two_players_and_at_most_eight_teams() -> None:
    assert team_splits(1) == []
    assert [split.label for split in team_splits(2)] == ["1v1"]
    assert max(len(split.sizes) for split in team_splits(40)) == MAX_TEAMS
