from collections.abc import Callable

import pytest

from minecontrol.core.system import LOADER_ARGS_FILE
from minecontrol.db.models import Server, ServerSoftware, StopReason
from minecontrol.services.errors import ConflictError, RuleViolationError
from minecontrol.services.forge_install import launch_file as forge_launch_file
from minecontrol.services.processes import (
    ProcessState,
    launch_arguments,
    port_available,
)
from support.neoforge import VERSION as NEOFORGE
from support.neoforge import FakeInstaller
from support.processes import World, until
from support.processes import world as world
from support.servers import _events

# --------------------------------------------------------------------------- start / stop


def test_start_until_ready_then_stop(world: World) -> None:
    server_id = world.server()

    info = world.manager.start(server_id)

    assert info.state is ProcessState.STARTING
    until(
        lambda: (current := world.manager.info(server_id)) and current.state is ProcessState.RUNNING
    )
    [run] = world.runs(server_id)
    assert run.pid == info.pid and run.stopped_at is None
    assert any("Préparation du monde é ✓" in line for line in world.manager.output(server_id))

    world.manager.stop(server_id)
    until(lambda: world.manager.info(server_id) is None)

    [run] = world.runs(server_id)
    assert (run.exit_code, run.stop_reason) == (0, StopReason.REQUESTED)
    assert run.stopped_at is not None
    until(lambda: _events(world.client)[0] == "server.stopped")
    assert _events(world.client)[:4] == [
        "server.stopped",
        "server.ready",
        "server.starting",
        "server.installed",
    ]


def test_launch_command_and_files(world: World) -> None:
    server_id = world.server(memory_min_mb=768, memory_max_mb=1536)

    world.manager.start(server_id)
    folder = world.folder(server_id)
    until(lambda: (folder / "launch.txt").exists())

    arguments = (folder / "launch.txt").read_text(encoding="utf-8").splitlines()
    assert arguments[:2] == ["-Xms768M", "-Xmx1536M"]
    assert "-Dfile.encoding=UTF-8" in arguments
    assert arguments[-3:] == ["-jar", "server.jar", "nogui"]
    properties = (folder / "server.properties").read_text(encoding="ascii")
    assert "management-server-enabled=true" in properties
    assert "management-server-host=127.0.0.1" in properties
    assert "management-server-tls-enabled=false" in properties
    secret = next(
        line for line in properties.splitlines() if line.startswith("management-server-secret=")
    )
    assert len(secret.split("=", 1)[1]) == 40
    assert (folder / "eula.txt").read_text(encoding="ascii").endswith("eula=true\n")


def test_a_crash_is_recorded(world: World) -> None:
    server_id = world.server(mode="crash")

    world.manager.start(server_id)
    until(lambda: world.manager.info(server_id) is None)

    [run] = world.runs(server_id)
    assert (run.exit_code, run.stop_reason) == (1, StopReason.CRASHED)
    until(lambda: _events(world.client)[0] == "server.crashed")


def test_force_stop_only_after_a_graceful_stop_timed_out(world: World) -> None:
    server_id = world.server(mode="ignore-stop")
    world.manager.start(server_id)

    with pytest.raises(ConflictError) as error:
        world.manager.force_stop(server_id)
    assert error.value.code == "graceful_stop_pending"

    info = world.manager.stop(server_id)
    assert info.state is ProcessState.STOPPING and not info.can_force_stop
    with pytest.raises(ConflictError):
        world.manager.force_stop(server_id)

    until(lambda: (current := world.manager.info(server_id)) and current.can_force_stop)
    world.manager.force_stop(server_id)
    until(lambda: world.manager.info(server_id) is None)

    [run] = world.runs(server_id)
    assert run.stop_reason is StopReason.KILLED
    until(lambda: _events(world.client)[0] == "server.killed")


def test_a_stop_the_server_lost_is_sent_again(world: World) -> None:
    """Stopped right after its start, Paper fails on « stop » and keeps running."""
    world.manager.stop_retry = 0.2
    server_id = world.server(mode="lost-stop")
    world.manager.start(server_id)
    world.manager.stop(server_id)

    until(lambda: world.manager.info(server_id) is None)

    [run] = world.runs(server_id)
    assert (run.exit_code, run.stop_reason) == (0, StopReason.REQUESTED)


def test_restart(world: World) -> None:
    server_id = world.server()
    first = world.manager.start(server_id)
    until(
        lambda: (current := world.manager.info(server_id)) and current.state is ProcessState.RUNNING
    )

    world.manager.restart(server_id)

    until(
        lambda: (current := world.manager.info(server_id)) is not None and current.pid != first.pid
    )
    until(lambda: len(world.runs(server_id)) == 2)
    first_run = next(run for run in world.runs(server_id) if run.pid == first.pid)
    assert first_run.stop_reason is StopReason.REQUESTED


def test_shutdown_stops_every_server(world: World) -> None:
    first, second = world.server(), world.server(name="Deux", port=25566)
    world.manager.start(first)
    world.manager.start(second)

    world.manager.shutdown(timeout=10)

    assert world.manager.all_info() == {}
    for server_id in (first, second):
        [run] = world.runs(server_id)
        assert (run.exit_code, run.stop_reason) == (0, StopReason.BACKEND_SHUTDOWN)
    with pytest.raises(ConflictError) as error:
        world.manager.start(first)
    assert error.value.code == "shutting_down"


def test_shutdown_never_kills_a_server_that_does_not_stop(world: World) -> None:
    server_id = world.server(mode="ignore-stop")
    world.manager.start(server_id)

    world.manager.shutdown(timeout=0.3)

    info = world.manager.info(server_id)
    assert info is not None and info.state is ProcessState.STOPPING  # left for orphan handling
    [run] = world.runs(server_id)
    assert run.stopped_at is None


# --------------------------------------------------------------------------- checks


def test_already_running(world: World) -> None:
    server_id = world.server()
    world.manager.start(server_id)

    with pytest.raises(ConflictError) as error:
        world.manager.start(server_id)

    assert error.value.code == "server_running"


def test_start_listeners_hear_only_successful_launches(world: World) -> None:
    heard: list[str] = []
    world.manager.start_listeners.append(heard.append)

    def failing(server_id: str) -> None:
        raise RuntimeError(server_id)

    world.manager.start_listeners.insert(0, failing)  # logged; the others still hear
    server_id = world.server()
    refused = world.server(accept_eula=False, name="Refusé", port=25570)

    world.manager.start(server_id)
    with pytest.raises(RuleViolationError):
        world.manager.start(refused)

    assert heard == [server_id]


def test_ready_listeners_hear_a_server_once_it_takes_commands(world: World) -> None:
    heard: list[tuple[str, ProcessState | None]] = []

    def failing(server_id: str) -> None:
        raise RuntimeError(server_id)

    def listener(server_id: str) -> None:
        info = world.manager.info(server_id)
        heard.append((server_id, info.state if info else None))

    world.manager.ready_listeners += [failing, listener]  # logged; the others still hear
    server_id = world.server()

    world.manager.start(server_id)
    until(lambda: heard)

    assert heard == [(server_id, ProcessState.RUNNING)]


def _low_memory(world: World) -> str:
    world.memory_mb = 100
    return world.server()


def _port_taken(world: World) -> str:
    world.port_free = False
    return world.server()


@pytest.mark.parametrize(
    ("prepare", "code"),
    [
        (lambda world: world.server(java=False), "java_not_installed"),
        (lambda world: world.server(accept_eula=False), "eula_not_accepted"),
        (_low_memory, "not_enough_memory"),
        (_port_taken, "port_unavailable"),
    ],
)
def test_start_checks(world: World, prepare: Callable[[World], str], code: str) -> None:
    server_id = prepare(world)

    with pytest.raises((RuleViolationError, ConflictError)) as error:
        world.manager.start(server_id)

    assert error.value.code == code
    assert world.runs(server_id) == []
    assert not (world.folder(server_id) / "launch.txt").exists()


def test_not_installed(world: World) -> None:
    server_id = world.server()
    (world.folder(server_id) / "server.jar").unlink()

    with pytest.raises(RuleViolationError) as error:
        world.manager.start(server_id)

    assert error.value.code == "server_not_installed"


def _neoforge_server(world: World) -> str:
    world.client.app.state.server_installer.popen = FakeInstaller()  # type: ignore[attr-defined]
    return world.server(software="neoforge")


def test_neoforge_starts_from_its_argument_file(world: World) -> None:
    server_id = _neoforge_server(world)
    folder = world.folder(server_id)
    assert not (folder / "server.jar").exists()

    world.manager.start(server_id)
    until(lambda: (folder / "launch.txt").exists())

    arguments = (folder / "launch.txt").read_text(encoding="utf-8").splitlines()
    assert arguments[:2] == ["-Xms1024M", "-Xmx2048M"]  # the defaults, not user_jvm_args.txt
    assert arguments[-2:] == [
        f"@libraries/net/neoforged/neoforge/{NEOFORGE}/{LOADER_ARGS_FILE}",
        "nogui",
    ]
    assert "-jar" not in arguments
    assert (folder / "eula.txt").read_text(encoding="ascii").endswith("eula=true\n")


def test_neoforge_without_its_argument_file_is_not_installed(world: World) -> None:
    server_id = _neoforge_server(world)
    (
        world.folder(server_id) / f"libraries/net/neoforged/neoforge/{NEOFORGE}/{LOADER_ARGS_FILE}"
    ).unlink()

    with pytest.raises(RuleViolationError) as error:
        world.manager.start(server_id)

    assert error.value.code == "server_not_installed"


def test_forge_starts_from_its_argument_file(world: World) -> None:
    world.client.app.state.server_installer.popen = FakeInstaller(  # type: ignore[attr-defined]
        launch=forge_launch_file("26.3", "66.1.9")
    )
    server_id = world.server(software="forge")
    folder = world.folder(server_id)

    world.manager.start(server_id)
    until(lambda: (folder / "launch.txt").exists())

    arguments = (folder / "launch.txt").read_text(encoding="utf-8").splitlines()
    assert arguments[-2:] == [
        f"@libraries/net/minecraftforge/forge/26.3-66.1.9/{LOADER_ARGS_FILE}",
        "nogui",
    ]
    assert "-jar" not in arguments


@pytest.mark.parametrize(
    ("minecraft", "build", "expected"),
    [
        ("1.16.5", "36.2.34", ("-jar", "forge-1.16.5-36.2.34.jar", "nogui")),
        (
            "1.20.1",
            "47.4.28",
            (f"@libraries/net/minecraftforge/forge/1.20.1-47.4.28/{LOADER_ARGS_FILE}", "nogui"),
        ),
    ],
)
def test_forge_launch_before_and_after_1_17(
    minecraft: str, build: str, expected: tuple[str, ...]
) -> None:
    server = Server(
        name="Forge",
        software=ServerSoftware.FORGE,
        minecraft_version=minecraft,
        loader_version=build,
    )

    assert launch_arguments(server) == expected


def test_a_forge_server_without_its_build_is_not_installed() -> None:
    server = Server(name="Forge", software=ServerSoftware.FORGE, minecraft_version="1.20.1")

    with pytest.raises(RuleViolationError) as error:
        launch_arguments(server)

    assert error.value.code == "server_not_installed"


def test_java_that_cannot_be_launched(world: World) -> None:
    world.manager.command = lambda spec: [str(world.folder("x") / "missing.exe")]
    server_id = world.server()

    with pytest.raises(ConflictError) as error:
        world.manager.start(server_id)

    assert error.value.code == "start_failed"
    assert world.runs(server_id) == []


def test_stop_a_server_that_is_not_running(world: World) -> None:
    server_id = world.server()

    with pytest.raises(ConflictError) as error:
        world.manager.stop(server_id)

    assert error.value.code == "server_not_running"


def test_port_available_detects_a_listening_port() -> None:
    import socket

    with socket.socket() as listener:
        listener.bind(("", 0))
        listener.listen()
        port = listener.getsockname()[1]
        assert not port_available(port)


# --------------------------------------------------------------------------- console


def test_the_process_manager_feeds_the_console(world: World) -> None:
    server_id = world.server()
    console = world.manager.console

    world.manager.start(server_id)
    until(lambda: any("Done" in text for text in console.lines(server_id)))
    first = console.read(server_id)
    assert first.live and first.run == 1
    assert any("Préparation du monde é ✓" in line.text for line in first.lines)

    world.manager.stop(server_id)
    until(lambda: world.manager.info(server_id) is None)
    stopped = console.read(server_id, run=1, after=first.lines[-1].seq)
    assert not stopped.live and not stopped.reset  # output kept after the exit

    world.manager.start(server_id)
    until(lambda: console.read(server_id).run == 2)
    world.manager.stop(server_id)
    until(lambda: world.manager.info(server_id) is None)
