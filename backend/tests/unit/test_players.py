import json
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import psutil
import pytest
from websockets.sync.server import ServerConnection

from minecontrol.core.paths import DataLayout
from minecontrol.db.types import utc_now
from minecontrol.services.console import ConsoleHub
from minecontrol.services.errors import UnavailableError
from minecontrol.services.metrics import MetricsSampler, Target
from minecontrol.services.msmp import MsmpEndpoint, MsmpSession, msmp_players
from minecontrol.services.players import ConsolePlayers, PlayerProbe, Players, PlayerSource
from minecontrol.services.server_properties import update_properties
from support.orphans import SECRET, FakeMsmp

SERVER = "b" * 32
VANILLA = "[12:00:00] [Server thread/INFO]: {}"
PAPER = "[12:00:00 INFO]: {}"


class PlayersMsmp(FakeMsmp):
    """Answers ``minecraft:players`` with ``result``, counting connections."""

    def __init__(self, result: Any) -> None:
        self.result = result
        self.connections = 0
        super().__init__()

    def handle(self, connection: ServerConnection) -> None:
        self.connections += 1
        for raw in connection:
            message = json.loads(raw)
            self.methods.append(message["method"])
            connection.send(json.dumps({"jsonrpc": "2.0", "method": "notification:players/joined"}))
            connection.send(
                json.dumps({"jsonrpc": "2.0", "id": message["id"], "result": self.result})
            )


@pytest.fixture
def msmp_with_players() -> Iterator[PlayersMsmp]:
    server = PlayersMsmp(
        [{"id": "853c80ef-3c37-49fd-aa49-938b674adae6", "name": "Alex"}, {"name": "Steve"}]
    )
    yield server
    server.close()


# --------------------------------------------------------------------------- MSMP


def test_one_connection_serves_every_call(msmp_with_players: PlayersMsmp) -> None:
    session = MsmpSession(MsmpEndpoint(msmp_with_players.port, SECRET))
    try:
        for _ in range(3):
            assert msmp_players(session) == ["Alex", "Steve"]
    finally:
        session.close()

    assert msmp_with_players.methods == ["minecraft:players"] * 3
    assert msmp_with_players.connections == 1  # Minecraft logs each new connection


def test_a_lost_connection_is_opened_again(msmp_with_players: PlayersMsmp) -> None:
    session = MsmpSession(MsmpEndpoint(msmp_with_players.port, SECRET), timeout=1)
    try:
        msmp_players(session)
        assert session._websocket is not None
        session._websocket.close()  # e.g. the server restarted its management server
        with pytest.raises(UnavailableError):
            msmp_players(session)
        assert msmp_players(session) == ["Alex", "Steve"]
    finally:
        session.close()

    assert msmp_with_players.connections == 2


@pytest.mark.parametrize("result", [None, {"players": []}, "Alex"])
def test_msmp_players_rejects_unexpected_answers(result: Any) -> None:
    server = PlayersMsmp(result)
    session = MsmpSession(MsmpEndpoint(server.port, SECRET))
    try:
        with pytest.raises(UnavailableError):
            msmp_players(session)
    finally:
        session.close()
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


@pytest.mark.parametrize("template", [VANILLA, PAPER])
def test_login_and_lost_connection_lines_are_counted(template: str) -> None:
    # Plugins such as FallenKingdom replace or hide "joined the game"; the
    # server's own login and disconnection lines remain.
    players = ConsolePlayers()
    players.begin(SERVER)

    login = "{}[/127.0.0.1:50441] logged in with entity id 78 at ([FK_map]47.5, 134.0, 4.0)"
    players.line(SERVER, template.format(login.format("Alex")))
    players.line(SERVER, template.format(login.format("Steve")))
    players.line(SERVER, template.format("Alex joined the game"))  # both lines: one entry
    assert players.names(SERVER) == ["Steve", "Alex"]

    players.line(SERVER, template.format("Steve lost connection: Disconnected"))
    players.line(SERVER, template.format("Steve left the game"))  # both lines: no error
    assert players.names(SERVER) == ["Alex"]


@pytest.mark.parametrize(
    "text",
    [
        VANILLA.format("<Bob> Eve[/1.2.3.4:5] logged in with entity id 1 at (0, 0, 0)"),
        VANILLA.format("<Bob> Alex lost connection: Disconnected"),
        VANILLA.format("Alex issued server command: /say Eve lost connection: x"),
        PAPER.format("Bob issued server command: /msg Eve[/1:2] logged in with entity id 1"),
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
    layout: DataLayout, msmp_with_players: PlayersMsmp
) -> None:
    _enable_msmp(layout, msmp_with_players.port)
    console = ConsolePlayers()
    console.begin(SERVER)
    this_process = psutil.Process()  # FakeMsmp listens in this process

    probe = PlayerProbe(layout, console)

    for _ in range(2):
        players = probe.players(SERVER, this_process)
        assert players == Players(PlayerSource.MSMP, ("Alex", "Steve"))
    probe.close()
    assert msmp_with_players.connections == 1


@pytest.mark.parametrize("ip", ["127.0.0.1", "::ffff:127.0.0.1", "192.0.2.1"])
def test_management_listener_address(
    layout: DataLayout, msmp_with_players: PlayersMsmp, ip: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    _enable_msmp(layout, msmp_with_players.port)
    address = SimpleNamespace(ip=ip, port=msmp_with_players.port)
    listener = SimpleNamespace(status=psutil.CONN_LISTEN, laddr=address)
    monkeypatch.setattr(psutil.Process, "net_connections", lambda self, kind: [listener])
    probe = PlayerProbe(layout, ConsolePlayers())
    try:
        actual = probe.players(SERVER, psutil.Process())
        if ip == "192.0.2.1":
            assert actual is None and msmp_with_players.connections == 0
        else:
            assert actual == Players(PlayerSource.MSMP, ("Alex", "Steve"))
    finally:
        probe.close()


def test_the_secret_is_not_sent_to_another_program(
    layout: DataLayout, msmp_with_players: PlayersMsmp
) -> None:
    _enable_msmp(layout, msmp_with_players.port)
    with subprocess.Popen(
        [sys.executable, "-c", "import time; print(flush=True); time.sleep(30)"],
        stdout=subprocess.PIPE,
    ) as other:
        assert other.stdout is not None
        other.stdout.readline()  # killed before it runs, it would stay frozen in memory
        try:
            process = psutil.Process(other.pid)
            players = PlayerProbe(layout, ConsolePlayers()).players(SERVER, process)
        finally:
            other.kill()

    assert players is None  # this process does not listen on that port
    assert msmp_with_players.methods == []


def test_the_console_estimate_when_msmp_fails(layout: DataLayout) -> None:
    _enable_msmp(layout, 1)
    console = ConsolePlayers()
    console.begin(SERVER)
    console.line(SERVER, PAPER.format("Alex joined the game"))

    probe = PlayerProbe(layout, console)  # nobody listens on port 1
    # The listener cannot be verified. No MSMP request should be attempted.
    players = probe.players(SERVER, cast(psutil.Process, _NotListing()))

    assert players == Players(PlayerSource.CONSOLE, ("Alex",))


@pytest.mark.parametrize(
    "failure", [psutil.AccessDenied(), RuntimeError("GetExtendedTcpTable failed"), OSError()]
)
def test_unverified_listener_never_receives_the_secret(
    layout: DataLayout,
    msmp_with_players: PlayersMsmp,
    failure: Exception,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _enable_msmp(layout, msmp_with_players.port)

    def denied(self: psutil.Process, kind: str) -> None:
        raise failure

    monkeypatch.setattr(psutil.Process, "net_connections", denied)
    console = ConsolePlayers()
    console.begin(SERVER)
    assert PlayerProbe(layout, console).players(SERVER, psutil.Process()) == Players(
        PlayerSource.CONSOLE, ()
    )
    assert msmp_with_players.connections == 0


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
