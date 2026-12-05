import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import psutil
import pytest
from test_orphans import SECRET, FakeMsmp

from minecontrol.core.paths import DataLayout
from minecontrol.db.types import utc_now
from minecontrol.services.console import ConsoleHub
from minecontrol.services.errors import UnavailableError
from minecontrol.services.metrics import MetricsSampler, Target
from minecontrol.services.msmp import MsmpEndpoint, msmp_players
from minecontrol.services.players import ConsolePlayers, PlayerProbe, Players, PlayerSource
from minecontrol.services.server_properties import update_properties

SERVER = "b" * 32
VANILLA = "[12:00:00] [Server thread/INFO]: {}"
PAPER = "[12:00:00 INFO]: {}"


def _answer(result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": 1, "result": result}


@pytest.fixture
def msmp_with_players() -> Iterator[FakeMsmp]:
    server = FakeMsmp(
        answer=_answer(
            [{"id": "853c80ef-3c37-49fd-aa49-938b674adae6", "name": "Alex"}, {"name": "Steve"}]
        )
    )
    yield server
    server.close()


# --------------------------------------------------------------------------- MSMP


def test_msmp_players_lists_the_names(msmp_with_players: FakeMsmp) -> None:
    names = msmp_players(MsmpEndpoint(msmp_with_players.port, SECRET))

    assert names == ["Alex", "Steve"]
    assert msmp_with_players.methods == ["minecraft:players"]


@pytest.mark.parametrize("result", [None, {"players": []}, "Alex"])
def test_msmp_players_rejects_unexpected_answers(result: Any) -> None:
    server = FakeMsmp(answer=_answer(result))
    try:
        with pytest.raises(UnavailableError):
            msmp_players(MsmpEndpoint(server.port, SECRET))
    finally:
        server.close()


# --------------------------------------------------------------------------- console


@pytest.mark.parametrize("template", [VANILLA, PAPER, "[Server thread/INFO]: {}"])
def test_joined_and_left_lines_are_counted(template: str) -> None:
    players = ConsolePlayers()
    hub = ConsoleHub(listeners=[players])
    assert players.names(SERVER) is None  # not followed

    hub.begin(SERVER)
    for text in ["Alex joined the game", "Steve joined the game", "Alex left the game"]:
        hub.append(SERVER, template.format(text))
    hub.append(SERVER, template.format("Alex joined the game"))

    assert players.names(SERVER) == ["Steve", "Alex"]
    hub.end(SERVER)
    assert players.names(SERVER) is None


@pytest.mark.parametrize(
    "text",
    [
        VANILLA.format("<Bob> Alex joined the game"),  # chat
        VANILLA.format("[Not Secure] <Bob> Mallory joined the game"),
        "[12:00:00] [Server thread/INFO]: <Bob> x]: Eve joined the game",
        VANILLA.format("Alex joined the game!"),
        VANILLA.format("A-very-long-name-indeed joined the game"),
        "Alex joined the game",  # no prefix
    ],
)
def test_other_lines_are_ignored(text: str) -> None:
    players = ConsolePlayers()
    players.begin(SERVER)

    players.line(SERVER, text)

    assert players.names(SERVER) == []


def test_a_new_run_starts_from_nobody() -> None:
    players = ConsolePlayers()
    hub = ConsoleHub(listeners=[players])
    hub.begin(SERVER)
    hub.append(SERVER, VANILLA.format("Alex joined the game"))

    hub.begin(SERVER)

    assert players.names(SERVER) == []


# --------------------------------------------------------------------------- probe


@pytest.fixture
def layout(tmp_path: Path) -> DataLayout:
    layout = DataLayout(tmp_path)
    layout.ensure()
    layout.server_dir(SERVER).mkdir()
    return layout


def _enable_msmp(layout: DataLayout, port: int) -> None:
    update_properties(
        layout.server_dir(SERVER),
        {
            "management-server-enabled": "true",
            "management-server-host": "127.0.0.1",
            "management-server-port": str(port),
            "management-server-secret": SECRET,
        },
    )


def test_msmp_is_used_when_the_process_listens(
    layout: DataLayout, msmp_with_players: FakeMsmp
) -> None:
    _enable_msmp(layout, msmp_with_players.port)
    console = ConsolePlayers()
    console.begin(SERVER)
    this_process = psutil.Process()  # FakeMsmp listens in this process

    players = PlayerProbe(layout, console).players(SERVER, this_process)

    assert players == Players(PlayerSource.MSMP, ("Alex", "Steve"))


def test_the_secret_is_not_sent_to_another_program(
    layout: DataLayout, msmp_with_players: FakeMsmp
) -> None:
    _enable_msmp(layout, msmp_with_players.port)
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        players = PlayerProbe(layout, ConsolePlayers()).players(SERVER, psutil.Process(other.pid))
    finally:
        other.kill()
        other.wait(5)

    assert players is None  # this process does not listen on that port
    assert msmp_with_players.methods == []


def test_the_console_estimate_when_msmp_fails(layout: DataLayout) -> None:
    _enable_msmp(layout, 1)
    console = ConsolePlayers()
    console.begin(SERVER)
    console.line(SERVER, PAPER.format("Alex joined the game"))

    def failing(endpoint: MsmpEndpoint) -> list[str]:
        raise UnavailableError("msmp_unreachable", "no")

    probe = PlayerProbe(layout, console, query=failing)
    # Its listening ports cannot be read: MSMP is tried, and fails.
    players = probe.players(SERVER, cast(psutil.Process, _NotListing()))

    assert players == Players(PlayerSource.CONSOLE, ("Alex",))


def test_unknown_without_msmp_nor_console(layout: DataLayout) -> None:
    assert PlayerProbe(layout, ConsolePlayers()).players(SERVER, psutil.Process()) is None


class _NotListing:
    """A process whose connections cannot be read (access denied)."""

    def net_connections(self, kind: str) -> list[Any]:
        raise psutil.AccessDenied


# --------------------------------------------------------------------------- samples


def test_samples_carry_the_player_count() -> None:
    seen: list[str] = []

    def players(server_id: str, process: psutil.Process) -> Players | None:
        seen.append(server_id)
        return Players(PlayerSource.CONSOLE, ("Alex", "Steve"))

    sampler = MetricsSampler(
        lambda: [Target(SERVER, psutil.Process().pid, utc_now())], players=players
    )
    sampler.sample()

    [sample] = sampler.history(SERVER)
    assert sample.players == 2 and seen == [SERVER]
    assert sampler.players(SERVER) == Players(PlayerSource.CONSOLE, ("Alex", "Steve"))
    assert sampler.players(SERVER, pid=1) is None


def test_a_failing_probe_does_not_stop_the_sampling() -> None:
    def players(server_id: str, process: psutil.Process) -> Players | None:
        raise RuntimeError("boom")

    sampler = MetricsSampler(
        lambda: [Target(SERVER, psutil.Process().pid, utc_now())], players=players
    )
    sampler.sample()

    [sample] = sampler.history(SERVER)
    assert sample.players is None and sample.memory_bytes > 0
