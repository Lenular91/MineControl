from collections.abc import Iterator
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import Engine, select
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session

from minecontrol.db.base import Base
from minecontrol.db.engine import build_engine
from minecontrol.db.migrate import migrate_database
from minecontrol.db.models import (
    Difficulty,
    Event,
    EventLevel,
    GameMode,
    InstallState,
    Server,
    ServerRun,
    ServerSoftware,
    StopReason,
)


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    database_file = tmp_path / "minecontrol.db"
    migrate_database(database_file, tmp_path / "backups")
    engine = build_engine(database_file)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with Session(engine) as session:
        yield session


def _server(**overrides: object) -> Server:
    values: dict[str, object] = {
        "name": "Survie",
        "software": ServerSoftware.VANILLA,
        "minecraft_version": "26.3",
        "java_major": 25,
        "memory_min_mb": 1024,
        "memory_max_mb": 4096,
        "port": 25565,
        "max_players": 10,
        "gamemode": GameMode.SURVIVAL,
        "difficulty": Difficulty.NORMAL,
    }
    values.update(overrides)
    return Server(**values)


def _insert_fails(session: Session, *objects: object) -> None:
    session.add_all(objects)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


# --------------------------------------------------------------------------- schema


def test_migration_matches_models(engine: Engine) -> None:
    """The latest migration creates exactly what the ORM models describe."""
    with engine.connect() as connection:
        diff = compare_metadata(
            MigrationContext.configure(connection, opts={"compare_type": True}), Base.metadata
        )

    assert diff == []


# --------------------------------------------------------------------------- servers


def test_server_defaults(session: Session) -> None:
    server = _server()
    session.add(server)
    session.commit()

    assert len(server.id) == 32
    assert server.install_state is InstallState.PENDING
    assert server.eula_accepted_at is None
    assert server.motd == "A Minecraft Server"
    assert server.created_at.tzinfo is UTC
    assert server.updated_at == server.created_at


def test_server_values_round_trip(session: Session) -> None:
    accepted = datetime(2026, 12, 4, 18, 0, tzinfo=UTC)
    session.add(
        _server(software=ServerSoftware.PAPER, software_build=123, eula_accepted_at=accepted)
    )
    session.commit()
    session.expunge_all()

    server = session.scalars(select(Server)).one()
    assert server.software is ServerSoftware.PAPER
    assert server.software_build == 123
    assert server.eula_accepted_at == accepted
    assert server.eula_accepted_at.tzinfo is UTC


def test_server_name_is_unique_ignoring_case(session: Session) -> None:
    session.add(_server(name="Survie", port=25565))
    session.commit()

    _insert_fails(session, _server(name="SURVIE", port=25566))


def test_server_port_is_unique(session: Session) -> None:
    session.add(_server(name="A", port=25565))
    session.commit()

    _insert_fails(session, _server(name="B", port=25565))


@pytest.mark.parametrize(
    "overrides",
    [
        {"port": 1023},
        {"port": 65536},
        {"memory_min_mb": 4096, "memory_max_mb": 1024},
        {"memory_min_mb": 128},
        {"max_players": 0},
        {"java_major": 7},
        {"name": ""},
        {"minecraft_version": ""},
        {"msmp_secret": "too-short"},
    ],
)
def test_server_check_constraints(session: Session, overrides: dict[str, object]) -> None:
    _insert_fails(session, _server(**overrides))


def test_unknown_enum_value_is_rejected_by_the_database(session: Session) -> None:
    session.add(_server())
    session.commit()

    with pytest.raises(IntegrityError):
        session.connection().exec_driver_sql("UPDATE servers SET gamemode = 'hardcore'")
    session.rollback()


def test_updated_at_changes_on_update(session: Session) -> None:
    server = _server()
    session.add(server)
    session.commit()
    created = server.created_at

    server.max_players = 20
    session.commit()

    assert server.created_at == created
    assert server.updated_at > created


# --------------------------------------------------------------------------- runs


def _run(server: Server, **overrides: object) -> ServerRun:
    values: dict[str, object] = {
        "server": server,
        "started_at": datetime(2026, 12, 4, 18, 0, tzinfo=UTC),
        "pid": 1234,
        "process_created_at": 1_780_000_000.25,
    }
    values.update(overrides)
    return ServerRun(**values)


def test_run_round_trip(session: Session) -> None:
    server = _server()
    started = datetime(2026, 12, 4, 18, 0, tzinfo=UTC)
    session.add(
        _run(
            server,
            started_at=started,
            stopped_at=started + timedelta(hours=1),
            exit_code=0,
            stop_reason=StopReason.REQUESTED,
        )
    )
    session.commit()
    session.expunge_all()

    run = session.scalars(select(ServerRun)).one()
    assert run.process_created_at == 1_780_000_000.25
    assert run.stop_reason is StopReason.REQUESTED
    assert run.stopped_at == started + timedelta(hours=1)


def test_only_one_open_run_per_server(session: Session) -> None:
    server = _server()
    session.add(_run(server, stopped_at=datetime(2026, 12, 4, 19, 0, tzinfo=UTC)))
    session.add(_run(server))
    session.commit()

    _insert_fails(session, _run(session.get(Server, server.id) or server))


def test_run_cannot_stop_before_it_started(session: Session) -> None:
    _insert_fails(session, _run(_server(), stopped_at=datetime(2026, 12, 4, 17, 0, tzinfo=UTC)))


# --------------------------------------------------------------------------- events


def test_events_default_and_order_fields(session: Session) -> None:
    event = Event(level=EventLevel.INFO, kind="app.started", message="MineControl a démarré")
    session.add(event)
    session.commit()

    assert event.server_id is None
    assert event.created_at.tzinfo is UTC


def test_deleting_a_server_cascades_runs_and_keeps_events(session: Session) -> None:
    server = _server()
    session.add_all(
        [
            _run(server),
            Event(
                server=server, level=EventLevel.INFO, kind="server.created", message="Survie créé"
            ),
        ]
    )
    session.commit()

    session.delete(server)
    session.commit()

    assert session.scalars(select(ServerRun)).all() == []
    event = session.scalars(select(Event)).one()
    assert event.server_id is None
    assert event.message == "Survie créé"


def test_foreign_keys_are_enforced_on_raw_deletes(engine: Engine) -> None:
    with Session(engine) as session:
        server = _server()
        session.add_all(
            [_run(server), Event(server=server, level=EventLevel.INFO, kind="k", message="m")]
        )
        session.commit()
        server_id = server.id

    with engine.begin() as connection:
        connection.exec_driver_sql("DELETE FROM servers WHERE id = ?", (server_id,))
        assert connection.exec_driver_sql("SELECT COUNT(*) FROM server_runs").scalar() == 0
        assert connection.exec_driver_sql("SELECT server_id FROM events").scalar() is None


# --------------------------------------------------------------------------- UTC datetimes


def test_naive_datetimes_are_refused(session: Session) -> None:
    session.add(_server(eula_accepted_at=datetime(2026, 12, 4, 18, 0)))

    with pytest.raises(StatementError, match="timezone-aware"):
        session.commit()
    session.rollback()


def test_other_timezones_are_stored_as_utc(session: Session) -> None:
    paris = timezone(timedelta(hours=1))
    session.add(_server(eula_accepted_at=datetime(2026, 12, 4, 19, 0, tzinfo=paris)))
    session.commit()
    session.expunge_all()

    server = session.scalars(select(Server)).one()
    assert server.eula_accepted_at == datetime(2026, 12, 4, 18, 0, tzinfo=UTC)
    assert server.eula_accepted_at.tzinfo is UTC
