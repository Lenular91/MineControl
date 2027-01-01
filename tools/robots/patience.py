"""Waiting for what a game puts back, and a second try for what failed: both say what happened, neither hides it."""

import time
from collections.abc import Callable

QUIET = 1.0  # seconds the right number must hold: a count that only passes by it proves nothing
FIRST = 4.0  # the same without a number to expect: the furniture of a house comes up to four seconds after the players
LIMIT = 12.0
SLOW = 5.0  # said in the report


def settled(
    count: Callable[[], int],
    wanted: int | None = None,
    limit: float = LIMIT,
    clock: Callable[[], float] = time.time,
    pause: Callable[[float], None] = time.sleep,
) -> tuple[int, float]:
    """The number of things once it holds, and the seconds before it came.

    With a number to find, only that one may end the wait: an arena stays at zero for a while before its furniture comes, and zero
    held for a second is not an answer. Past the limit, the last number seen is returned, and the caller calls it a failure.
    """
    start = since = clock()
    last = count()
    while True:
        pause(0.2)
        now, at = count(), clock()
        if now != last:
            last, since = now, at
        if at - since >= (FIRST if wanted is None else QUIET) and wanted in (None, last):
            return last, since - start
        if at - start >= limit:
            return last, at - start


def second_try(reports: list, play: Callable[[str, str], object]) -> list[tuple]:
    """Each check that failed, played again once with nobody else on the server: (the failure, the second report).

    The campaign stays a failure. A success here only says where to look: the load, or the order of things, not the rules alone.
    """
    return [(report, play(report.arena, report.scenario)) for report in reports if report.problems]
