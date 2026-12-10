from dataclasses import replace
from datetime import UTC, datetime

import pytest
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from minecontrol.db.models import (
    Difficulty,
    Event,
    EventLevel,
    GameMode,
    Server,
    ServerRun,
    ServerSoftware,
)
from minecontrol.services.errors import ConflictError, NotFoundError, RuleViolationError
from minecontrol.services.servers import NewServer, ServerChanges, ServerService

SYSTEM_MEMORY_MB = 16_384


@pytest.fixture
def service(session: Session) -> ServerService:
    return ServerService(session, system_memory_mb=SYSTEM_MEMORY_MB)


def _new(**overrides: object) -> NewServer:
    new = NewServer(
        name="Survie",
        software=ServerSoftware.VANILLA,
        minecraft_version="26.3",
        java_major=25,
        memory_min_mb=1024,
        memory_max_mb=4096,
        port=25565,
        max_players=10,
        gamemode=GameMode.SURVIVAL,
        difficulty=Difficulty.NORMAL,
    )
    return replace(new, **overrides)  # type: ignore[arg-type]


def _kinds(session: Session) -> list[str]:
    return list(session.scalars(select(Event.kind).order_by(Event.id)))


def _start(session: Session, server: Server) -> None:
    session.add(
        ServerRun(
            server=server,
            started_at=datetime(2026, 12, 4, 18, 0, tzinfo=UTC),
            pid=1234,
            process_created_at=1_780_000_000.0,
        )
    )
    session.commit()


# --------------------------------------------------------------------------- read


def test_list_is_empty_then_in_creation_order(service: ServerService) -> None:
    assert service.list() == []

    first = service.create(_new(name="A", port=25565))
    second = service.create(_new(name="B", port=25566))

    assert [server.id for server in service.list()] == [first.id, second.id]


def test_get_unknown_server(service: ServerService) -> None:
    with pytest.raises(NotFoundError) as error:
        service.get("0" * 32)
    assert error.value.code == "server_not_found"


# --------------------------------------------------------------------------- create


def test_create_saves_the_server_and_an_event(service: ServerService, session: Session) -> None:
    server = service.create(_new(name="  Survie  ", motd=" Bienvenue "))
    session.expunge_all()

    saved = service.get(server.id)
    assert saved.name == "Survie"
    assert saved.motd == " Bienvenue"  # spaces in front centre a line
    assert saved.eula_accepted_at is None  # never accepted implicitly
    event = session.scalars(select(Event)).one()
    assert (event.kind, event.level, event.server_id) == (
        "server.created",
        EventLevel.INFO,
        saved.id,
    )
    assert event.message == "Serveur « Survie » créé"


def test_create_refuses_a_taken_name_ignoring_case(service: ServerService) -> None:
    service.create(_new(name="Survie", port=25565))

    with pytest.raises(ConflictError) as error:
        service.create(_new(name="SURVIE", port=25566))
    assert error.value.code == "name_taken"


def test_create_refuses_a_taken_port(service: ServerService) -> None:
    service.create(_new(name="A", port=25565))

    with pytest.raises(ConflictError) as error:
        service.create(_new(name="B", port=25565))
    assert error.value.code == "port_taken"


@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        ({"name": "   "}, "invalid_name"),
        ({"name": "x" * 65}, "invalid_name"),
        ({"name": "Sur\nvie"}, "invalid_name"),
        ({"minecraft_version": ""}, "invalid_minecraft_version"),
        ({"motd": "m" * 257}, "invalid_motd"),
        ({"software_build": 0}, "invalid_software_build"),
        ({"java_major": 7}, "invalid_java_major"),
        ({"port": 1023}, "invalid_port"),
        ({"port": 65536}, "invalid_port"),
        ({"max_players": 0}, "invalid_max_players"),
        ({"max_players": 1001}, "invalid_max_players"),
        ({"memory_min_mb": 256}, "invalid_memory"),
        ({"memory_min_mb": 4096, "memory_max_mb": 2048}, "invalid_memory"),
        ({"memory_max_mb": SYSTEM_MEMORY_MB + 1}, "memory_exceeds_system"),
    ],
)
def test_create_rules(
    service: ServerService, session: Session, overrides: dict[str, object], code: str
) -> None:
    with pytest.raises(RuleViolationError) as error:
        service.create(_new(**overrides))

    assert error.value.code == code
    assert service.list() == []
    assert _kinds(session) == []


def test_concurrent_duplicate_becomes_a_clear_error(engine: Engine) -> None:
    """Two sessions pass the pre-checks; the UNIQUE constraint decides."""
    with Session(engine) as first, Session(engine) as second:
        service_a = ServerService(first, system_memory_mb=SYSTEM_MEMORY_MB)
        service_b = ServerService(second, system_memory_mb=SYSTEM_MEMORY_MB)
        service_b._check_unique = lambda *args, **kwargs: None  # type: ignore[method-assign]

        service_a.create(_new(name="A", port=25565))
        with pytest.raises(ConflictError) as error:
            service_b.create(_new(name="B", port=25565))

        assert error.value.code == "port_taken"
        assert len(service_b.list()) == 1  # session still usable after the rollback


# --------------------------------------------------------------------------- update


def test_update_changes_fields_and_records_an_event(
    service: ServerService, session: Session
) -> None:
    server = service.create(_new())

    updated = service.update(
        server.id, ServerChanges(name="Créatif", gamemode=GameMode.CREATIVE, port=25570)
    )

    assert (updated.name, updated.gamemode, updated.port) == ("Créatif", GameMode.CREATIVE, 25570)
    assert updated.difficulty is Difficulty.NORMAL  # untouched
    assert _kinds(session) == ["server.created", "server.updated"]


def test_update_without_change_records_nothing(service: ServerService, session: Session) -> None:
    server = service.create(_new())

    service.update(server.id, ServerChanges(name="Survie", port=25565))

    assert _kinds(session) == ["server.created"]


def test_update_may_keep_its_own_name_and_port(service: ServerService) -> None:
    server = service.create(_new(name="Survie"))

    updated = service.update(server.id, ServerChanges(name="SURVIE", max_players=20))

    assert (updated.name, updated.max_players) == ("SURVIE", 20)


def test_update_refuses_another_servers_name_or_port(service: ServerService) -> None:
    service.create(_new(name="A", port=25565))
    server = service.create(_new(name="B", port=25566))

    with pytest.raises(ConflictError, match="name"):
        service.update(server.id, ServerChanges(name="a"))
    with pytest.raises(ConflictError, match="port"):
        service.update(server.id, ServerChanges(port=25565))


def test_update_checks_memory_against_current_values(service: ServerService) -> None:
    server = service.create(_new(memory_min_mb=1024, memory_max_mb=4096))

    with pytest.raises(RuleViolationError) as error:
        service.update(server.id, ServerChanges(memory_min_mb=8192))
    assert error.value.code == "invalid_memory"


def test_update_refuses_a_running_server(service: ServerService, session: Session) -> None:
    server = service.create(_new())
    _start(session, server)

    with pytest.raises(ConflictError) as error:
        service.update(server.id, ServerChanges(max_players=20))
    assert error.value.code == "server_running"


# --------------------------------------------------------------------------- EULA


def test_accept_eula_is_explicit_and_recorded_once(
    service: ServerService, session: Session
) -> None:
    server = service.create(_new())

    accepted = service.accept_eula(server.id).eula_accepted_at
    service.accept_eula(server.id)

    assert accepted is not None
    assert service.get(server.id).eula_accepted_at == accepted
    assert _kinds(session) == ["server.created", "server.eula_accepted"]


# --------------------------------------------------------------------------- delete


def test_delete_requires_the_name(service: ServerService) -> None:
    server = service.create(_new(name="Survie"))

    with pytest.raises(RuleViolationError) as error:
        service.delete(server.id, confirm_name="Autre")
    assert error.value.code == "confirmation_mismatch"
    assert service.get(server.id)


def test_delete_keeps_the_journal(service: ServerService, session: Session) -> None:
    server = service.create(_new(name="Survie"))

    service.delete(server.id, confirm_name=" survie ")

    assert service.list() == []
    events = session.scalars(select(Event).order_by(Event.id)).all()
    assert [(event.kind, event.server_id) for event in events] == [
        ("server.created", None),
        ("server.deleted", None),
    ]
    assert events[1].level is EventLevel.WARNING


def test_delete_refuses_a_running_server(service: ServerService, session: Session) -> None:
    server = service.create(_new())
    _start(session, server)

    with pytest.raises(ConflictError) as error:
        service.delete(server.id, confirm_name="Survie")
    assert error.value.code == "server_running"


# --------------------------------------------------------------------------- running state


def test_running_ids(service: ServerService, session: Session) -> None:
    running = service.create(_new(name="A", port=25565))
    service.create(_new(name="B", port=25566))
    _start(session, running)

    assert service.running_ids() == {running.id}
    assert service.open_run(running.id) is not None
