"""Fallen Kingdom: the game's state read from real console lines."""

from minecontrol.services.fk_console import FkPhase, FkTracker


def feed(tracker: FkTracker, *lines: str) -> None:
    for line in lines:
        tracker.line("s1", f"[18:00:00] [Server thread/INFO]: {line}")


def test_day_and_openings() -> None:
    tracker = FkTracker()
    tracker.begin("s1")
    feed(
        tracker,
        "La partie démarre dans §c30§r secondes.",
        "§2La partie commence, bonne chance à tous !",
        "§bJour 2",
        "\x1b[0;31;1mLe pvp est désormais actif !\x1b[m",
        "&cLe nether est désormais ouvert !",
    )
    state = tracker.state("s1")
    assert state.phase is FkPhase.STARTED
    assert state.day == 2
    assert state.opened == frozenset({"pvp", "nether"})


def test_starting_before_the_game_begins() -> None:
    tracker = FkTracker()
    tracker.begin("s1")
    feed(tracker, "La partie démarre dans §c30§r secondes.")
    assert tracker.state("s1").phase is FkPhase.STARTING


def test_rule_messages_are_not_days() -> None:
    tracker = FkTracker()
    tracker.begin("s1")
    feed(tracker, "[Fk] Le PvP est maintenant actif à partir du jour 2 !")
    state = tracker.state("s1")
    assert state.day is None and state.opened == frozenset()


def test_capture_elimination_and_victory() -> None:
    tracker = FkTracker()
    tracker.begin("s1")
    feed(
        tracker,
        "§dL'équipe §cRouge§d a capturé la salle des coffres de l'équipe §9Bleu§d.",
        "Steve§4 est éliminé !",
        "Gagnants : Rouge",
    )
    state = tracker.state("s1")
    assert state.captured == (("Rouge", "Bleu"),)
    assert state.eliminated == ("Steve",)
    assert state.winners == "Rouge"
    assert state.phase is FkPhase.FINISHED


def test_unknown_without_recognised_line_and_reset_on_begin() -> None:
    tracker = FkTracker()
    tracker.begin("s1")
    feed(tracker, "Some other line")
    assert tracker.state("s1").phase is FkPhase.UNKNOWN
    feed(tracker, "§bJour 3")
    assert tracker.state("s1").day == 3
    tracker.begin("s1")
    assert tracker.state("s1").day is None
    assert tracker.state("other").phase is FkPhase.UNKNOWN


def test_ready_callback() -> None:
    seen: list[str] = []
    tracker = FkTracker()
    tracker.on_ready = seen.append
    tracker.begin("s1")
    feed(tracker, 'Done (3.549s)! For help, type "help"')
    assert seen == ["s1"]
