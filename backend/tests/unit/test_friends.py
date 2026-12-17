from collections.abc import Callable, Iterator

import pytest
from sqlalchemy import Engine

from minecontrol.db.database import Database
from minecontrol.db.models import Difficulty, GameMode, Server, ServerSoftware, StopReason
from minecontrol.services.friends import FriendsAccess, FriendsState
from minecontrol.services.upnp import Gateway, Mapping, UpnpError

LOCAL = "192.168.1.20"


class FakeIgd:
    """The box, in memory: ``open_port`` takes the first free external port."""

    def __init__(self) -> None:
        self.gateway = Gateway("http://192.168.1.1/ctl", "urn:x:service:WANIPConnection:1", LOCAL)
        self.ip = "86.1.2.3"
        self.taken: set[int] = set()  # by other devices
        self.table: dict[int, Mapping] = {}
        self.calls: list[str] = []

    def external_ip(self) -> str:
        self.calls.append("external_ip")
        return self.ip

    def open_port(self, internal_port: int, description: str) -> int:
        self.calls.append(f"open {internal_port}")
        external = internal_port
        while external in self.taken or (
            external in self.table and self.table[external].description != description
        ):
            external += 1
        self.table[external] = Mapping(external, LOCAL, internal_port, description)
        return external

    def delete(self, external_port: int) -> None:
        self.calls.append(f"delete {external_port}")
        self.table.pop(external_port, None)

    def mappings(self) -> list[Mapping]:
        return sorted(self.table.values(), key=lambda mapping: mapping.external_port)


class Friends:
    def __init__(self, database: Database) -> None:
        self.database = database
        self.box = FakeIgd()
        self.failure: UpnpError | None = None

        def igd() -> FakeIgd:
            if self.failure is not None:
                raise self.failure
            return self.box

        self.access = FriendsAccess(
            database, igd, whitelist=lambda _: True, run=lambda action: action()
        )

    def server(self, *, open_to_friends: bool = True, port: int = 25565) -> str:
        with self.database.session() as session:
            server = Server(
                name=f"Survie {port}",
                software=ServerSoftware.VANILLA,
                minecraft_version="26.3",
                java_major=25,
                memory_min_mb=1024,
                memory_max_mb=4096,
                port=port,
                max_players=10,
                gamemode=GameMode.SURVIVAL,
                difficulty=Difficulty.NORMAL,
                open_to_friends=open_to_friends,
            )
            session.add(server)
            session.commit()
            return server.id


@pytest.fixture
def friends(engine: Engine) -> Iterator[Friends]:
    yield Friends(Database(engine, expected_revision="0014"))


def test_open_on_start_when_enabled(friends: Friends) -> None:
    server_id = friends.server()

    friends.access.on_start(server_id)

    status = friends.access.status(server_id)
    assert (status.state, status.address, status.external_port) == (
        FriendsState.OPEN,
        "86.1.2.3",
        25565,
    )
    [mapping] = friends.box.mappings()
    assert mapping.description == f"MineControl {server_id[:8]}"


def test_nothing_when_disabled(friends: Friends) -> None:
    server_id = friends.server(open_to_friends=False)

    friends.access.on_start(server_id)

    assert friends.access.status(server_id).state is FriendsState.CLOSED
    assert friends.box.calls == []


def test_address_shows_a_non_default_port(friends: Friends) -> None:
    friends.box.taken.add(25565)  # another device at home
    server_id = friends.server()

    friends.access.on_start(server_id)

    assert friends.access.status(server_id).address == "86.1.2.3:25566"


def test_two_servers_get_their_own_port(friends: Friends) -> None:
    first, second = friends.server(port=25565), friends.server(port=25566)
    friends.box.taken.add(25566)

    friends.access.on_start(first)
    friends.access.on_start(second)

    assert friends.access.status(first).address == "86.1.2.3"
    assert friends.access.status(second).address == "86.1.2.3:25567"


def test_close_on_exit(friends: Friends) -> None:
    server_id = friends.server()
    friends.access.on_start(server_id)

    friends.access.on_exit(server_id, StopReason.REQUESTED)

    assert friends.access.status(server_id).state is FriendsState.CLOSED
    assert friends.box.mappings() == []


def test_turning_off_closes_now(friends: Friends) -> None:
    server_id = friends.server()
    friends.access.on_start(server_id)

    friends.access.set_open(server_id, False, running=True)

    assert friends.access.status(server_id).state is FriendsState.CLOSED
    assert friends.box.mappings() == []
    friends.access.set_open(server_id, True, running=True)
    assert friends.access.status(server_id).state is FriendsState.OPEN


def test_turning_on_a_stopped_server_opens_nothing(friends: Friends) -> None:
    server_id = friends.server(open_to_friends=False)

    friends.access.set_open(server_id, True, running=False)

    assert friends.access.status(server_id).state is FriendsState.CLOSED
    assert friends.box.calls == []
    with friends.database.session() as session:
        server = session.get(Server, server_id)
        assert server is not None and server.open_to_friends


def test_failure_is_reported_not_raised(friends: Friends) -> None:
    server_id = friends.server()
    friends.failure = UpnpError("upnp_not_found", "Aucune box")

    friends.access.on_start(server_id)

    status = friends.access.status(server_id)
    assert (status.state, status.error_code, status.error_message) == (
        FriendsState.FAILED,
        "upnp_not_found",
        "Aucune box",
    )
    friends.failure = None
    friends.access.on_start(server_id)  # next start tries again
    assert friends.access.status(server_id).state is FriendsState.OPEN


def test_no_public_address_opens_nothing(friends: Friends) -> None:
    server_id = friends.server()
    friends.box.ip = "100.72.1.2"

    def cgnat() -> str:
        raise UpnpError("upnp_no_public_address", "Pas d'adresse publique")

    friends.box.external_ip = cgnat  # type: ignore[method-assign]

    friends.access.on_start(server_id)

    assert friends.access.status(server_id).error_code == "upnp_no_public_address"
    assert friends.box.mappings() == []


def test_renew_re_adds_open_mappings(friends: Friends) -> None:
    server_id = friends.server()
    friends.access.on_start(server_id)
    friends.box.table.clear()  # lease expired on the box

    friends.access.renew()

    assert [mapping.external_port for mapping in friends.box.mappings()] == [25565]
    assert friends.access.status(server_id).state is FriendsState.OPEN


def test_renew_closes_a_server_that_stopped_unseen(friends: Friends) -> None:
    running: set[str] = set()
    friends.access.is_running = running.__contains__
    server_id = friends.server()
    friends.access.cleanup({server_id})  # left running by a previous MineControl
    assert friends.access.status(server_id).state is FriendsState.OPEN

    friends.access.renew()  # it has stopped since

    assert friends.box.mappings() == []
    assert friends.access.status(server_id).state is FriendsState.CLOSED


def test_leftover_mappings_are_removed_at_startup(friends: Friends) -> None:
    stopped, running = friends.server(port=25565), friends.server(port=25570)
    box = friends.box
    box.table[25565] = Mapping(25565, LOCAL, 25565, f"MineControl {stopped[:8]}")
    box.table[25570] = Mapping(25570, LOCAL, 25570, f"MineControl {running[:8]}")
    box.table[25580] = Mapping(25580, "192.168.1.50", 25580, "MineControl 0123abcd")  # other PC
    box.table[25590] = Mapping(25590, LOCAL, 25590, "MineControl other-db")
    box.table[8080] = Mapping(8080, LOCAL, 8080, "Some game")

    friends.access.cleanup({running})

    assert sorted(box.table) == [8080, 25570, 25580, 25590]
    assert friends.access.status(running).state is FriendsState.OPEN


def test_empty_database_never_probes_the_router(friends: Friends) -> None:
    def unexpected() -> FakeIgd:
        pytest.fail("A new profile should not contact the router")

    friends.access.igd_factory = unexpected
    friends.access.cleanup(set())


def test_shutdown_closes_everything(friends: Friends) -> None:
    first, second = friends.server(port=25565), friends.server(port=25570)
    friends.access.on_start(first)
    friends.access.on_start(second)

    friends.access.shutdown()

    assert friends.box.mappings() == []
    friends.access.on_start(first)  # closing: nothing opens any more
    assert friends.box.mappings() == []


def test_deleted_server_is_closed(friends: Friends) -> None:
    server_id = friends.server()
    friends.access.on_start(server_id)
    with friends.database.session() as session:
        session.delete(session.get(Server, server_id))
        session.commit()

    friends.access.on_exit(server_id, StopReason.REQUESTED)

    assert friends.box.mappings() == []


def _background(actions: list[Callable[[], None]]) -> Callable[[Callable[[], None]], None]:
    return actions.append


def test_opening_is_shown_while_in_progress(engine: Engine) -> None:
    database = Database(engine, expected_revision="0014")
    helper = Friends(database)
    actions: list[Callable[[], None]] = []
    access = FriendsAccess(
        database, lambda: helper.box, whitelist=lambda _: True, run=_background(actions)
    )
    server_id = helper.server()

    access.on_start(server_id)

    assert access.status(server_id).state is FriendsState.OPENING
    actions.pop()()
    assert access.status(server_id).state is FriendsState.OPEN


def test_failed_close_remains_visible_and_is_retried(
    friends: Friends, monkeypatch: pytest.MonkeyPatch
) -> None:
    server_id = friends.server()
    friends.access.on_start(server_id)

    def offline(port: int) -> None:
        raise UpnpError("upnp_failed", "Offline")

    with monkeypatch.context() as patch:
        patch.setattr(friends.box, "delete", offline)
        friends.access.set_open(server_id, False, running=True)

    assert friends.access.status(server_id).error_code == "upnp_close_failed"
    assert friends.box.mappings()
    friends.access.check_access()
    assert friends.box.mappings() == []
    assert friends.access.status(server_id).state is FriendsState.CLOSED
