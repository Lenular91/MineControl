from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import Engine, select
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session

from minecontrol.db.base import Base
from minecontrol.db.engine import build_engine
from minecontrol.db.migrate import alembic_config, migrate_database
from minecontrol.db.models import (
    Difficulty,
    Event,
    EventLevel,
    GameMode,
    InstallState,
    ModpackOrigin,
    Server,
    ServerModpack,
    ServerRun,
    ServerSoftware,
    StopReason,
)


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
    # Reliability: everything off until the user turns it on (ADR 0023).
    assert (server.restart_on_crash, server.daily_restart_minute, server.start_with_app) == (
        False,
        None,
        False,
    )
    assert server.open_to_friends is False  # ADR 0032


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
        {"daily_restart_minute": -1},
        {"daily_restart_minute": 1440},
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


def test_a_servers_modpack_keeps_its_contents_and_goes_with_it(session: Session) -> None:
    server = _server(software=ServerSoftware.FABRIC)
    contents = {"files": [{"path": "mods/a.jar", "sha512": "f" * 128, "size": 3}], "overrides": []}
    server.modpack = ServerModpack(
        origin=ModpackOrigin.FILE,
        name="Cosy Pack",
        version="1.4.0",
        minecraft_version="26.3",
        loader_version="0.21.0",
        file_name="Cosy Pack.mrpack",
        contents=contents,
    )
    session.add(server)
    session.commit()
    session.expire_all()

    modpack = session.scalars(select(ServerModpack)).one()
    assert (modpack.server_id, modpack.contents, modpack.applied_at) == (server.id, contents, None)

    session.delete(server)
    session.commit()
    assert session.scalars(select(ServerModpack)).all() == []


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


def test_migration_0008_leaves_reliability_off_for_existing_servers(tmp_path: Path) -> None:
    database_file = tmp_path / "old.db"
    engine = build_engine(database_file, enforce_foreign_keys=False)
    with engine.connect() as connection:
        config = alembic_config()
        config.attributes["connection"] = connection
        command.upgrade(config, "0007")
        connection.exec_driver_sql(
            "INSERT INTO servers (id, name, software, minecraft_version, java_major, "
            "memory_min_mb, memory_max_mb, port, max_players, gamemode, difficulty, motd, "
            "install_state, created_at, updated_at) VALUES ('" + "a" * 32 + "', 'Ancien', "
            "'vanilla', '26.3', 25, 1024, 2048, 25565, 10, 'survival', 'normal', 'x', "
            "'installed', '2026-12-05 10:00:00.000000', '2026-12-05 10:00:00.000000')"
        )
        connection.commit()
    engine.dispose()

    migrate_database(database_file, tmp_path / "backups")

    engine = build_engine(database_file)
    with Session(engine) as session:
        server = session.scalars(select(Server)).one()
        assert (server.restart_on_crash, server.daily_restart_minute, server.start_with_app) == (
            False,
            None,
            False,
        )
    engine.dispose()


def test_migration_0009_allows_fabric_and_keeps_everything(tmp_path: Path) -> None:
    database_file = tmp_path / "old.db"
    engine = build_engine(database_file, enforce_foreign_keys=False)
    server_id = "a" * 32
    with engine.connect() as connection:
        config = alembic_config()
        config.attributes["connection"] = connection
        command.upgrade(config, "0008")
        connection.exec_driver_sql(
            "INSERT INTO servers (id, name, software, minecraft_version, java_major, "
            "memory_min_mb, memory_max_mb, port, max_players, gamemode, difficulty, motd, "
            "install_state, created_at, updated_at, restart_on_crash) VALUES (?, 'Ancien', "
            "'paper', '26.3', 25, 1024, 2048, 25565, 10, 'survival', 'normal', 'x', "
            "'installed', '2026-12-05 10:00:00.000000', '2026-12-05 10:00:00.000000', 1)",
            (server_id,),
        )
        connection.exec_driver_sql(
            "INSERT INTO server_runs (server_id, pid, process_created_at, started_at) "
            "VALUES (?, 42, 1.5, '2026-12-05 10:00:00.000000')",
            (server_id,),
        )
        connection.commit()
    engine.dispose()

    migrate_database(database_file, tmp_path / "backups")

    engine = build_engine(database_file)
    with Session(engine) as session:
        server = session.scalars(select(Server)).one()
        assert (server.software, server.restart_on_crash, server.loader_version) == (
            ServerSoftware.PAPER,
            True,
            None,
        )
        assert session.scalars(select(ServerRun)).one().server_id == server_id
        fabric = _server(name="ANCIEN-2", port=25566, software=ServerSoftware.FABRIC)
        fabric.loader_version = "0.20.1"
        session.add(fabric)
        session.commit()
        session.add(_server(name="ancien", port=25567))  # names stay case-insensitive
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
        session.delete(session.get(Server, server_id))
        session.commit()  # its runs go with it: the foreign key still cascades
        assert session.scalars(select(ServerRun)).all() == []
    engine.dispose()


def test_migration_0011_allows_neoforge_and_keeps_everything(tmp_path: Path) -> None:
    database_file = tmp_path / "old.db"
    engine = build_engine(database_file, enforce_foreign_keys=False)
    server_id = "b" * 32
    with engine.connect() as connection:
        config = alembic_config()
        config.attributes["connection"] = connection
        command.upgrade(config, "0010")
        connection.exec_driver_sql(
            "INSERT INTO servers (id, name, software, minecraft_version, loader_version, "
            "java_major, memory_min_mb, memory_max_mb, port, max_players, gamemode, difficulty, "
            "motd, install_state, created_at, updated_at) VALUES (?, 'Moddé', 'fabric', '26.3', "
            "'0.20.1', 25, 1024, 2048, 25565, 10, 'survival', 'normal', 'x', 'installed', "
            "'2026-12-06 10:00:00.000000', '2026-12-06 10:00:00.000000')",
            (server_id,),
        )
        connection.exec_driver_sql(
            "INSERT INTO server_runs (server_id, pid, process_created_at, started_at) "
            "VALUES (?, 42, 1.5, '2026-12-06 10:00:00.000000')",
            (server_id,),
        )
        connection.commit()
    engine.dispose()

    migrate_database(database_file, tmp_path / "backups")

    engine = build_engine(database_file)
    with Session(engine) as session:
        server = session.scalars(select(Server)).one()
        assert (server.software, server.loader_version) == (ServerSoftware.FABRIC, "0.20.1")
        neoforge = _server(name="NeoForge", port=25566, software=ServerSoftware.NEOFORGE)
        neoforge.loader_version = "26.3.0.118"
        session.add(neoforge)
        session.commit()
        session.add(_server(name="MODDÉ", port=25567))  # names stay case-insensitive (ASCII)
        session.add(_server(name="neoforge", port=25568))
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
        session.delete(session.get(Server, server_id))
        session.commit()  # its runs go with it: the foreign key still cascades
        assert session.scalars(select(ServerRun)).all() == []
    engine.dispose()


def test_migration_0012_allows_forge(tmp_path: Path) -> None:
    database_file = tmp_path / "old.db"
    engine = build_engine(database_file, enforce_foreign_keys=False)
    with engine.connect() as connection:
        config = alembic_config()
        config.attributes["connection"] = connection
        command.upgrade(config, "0011")
        connection.exec_driver_sql(
            "INSERT INTO servers (id, name, software, minecraft_version, loader_version, "
            "java_major, memory_min_mb, memory_max_mb, port, max_players, gamemode, difficulty, "
            "motd, install_state, created_at, updated_at) VALUES (?, 'Neo', 'neoforge', '26.3', "
            "'26.3.0.118', 25, 1024, 2048, 25565, 10, 'survival', 'normal', 'x', 'installed', "
            "'2026-12-07 10:00:00.000000', '2026-12-07 10:00:00.000000')",
            ("c" * 32,),
        )
        connection.commit()
    engine.dispose()

    migrate_database(database_file, tmp_path / "backups")

    engine = build_engine(database_file)
    with Session(engine) as session:
        neoforge = session.scalars(select(Server)).one()
        assert (neoforge.software, neoforge.loader_version) == (
            ServerSoftware.NEOFORGE,
            "26.3.0.118",
        )
        forge = _server(name="Forge", port=25566, software=ServerSoftware.FORGE)
        forge.loader_version = "66.1.9"
        session.add(forge)
        session.commit()
        session.add(_server(name="NEO", port=25567))  # names stay case-insensitive
        with pytest.raises(IntegrityError):
            session.commit()
    engine.dispose()


def test_migration_0019_keeps_servers_and_their_case_rule(tmp_path: Path) -> None:
    database_file = tmp_path / "old.db"
    engine = build_engine(database_file, enforce_foreign_keys=False)
    with engine.connect() as connection:
        config = alembic_config()
        config.attributes["connection"] = connection
        command.upgrade(config, "0018")
        connection.exec_driver_sql(
            "INSERT INTO servers (id, name, software, minecraft_version, java_major, "
            "memory_min_mb, memory_max_mb, port, max_players, gamemode, difficulty, motd, "
            "install_state, created_at, updated_at) VALUES (?, 'Survie', 'vanilla', '26.3', 25, "
            "1024, 2048, 25565, 10, 'survival', 'normal', 'Salut', 'installed', "
            "'2026-12-10 10:00:00.000000', '2026-12-10 10:00:00.000000')",
            ("d" * 32,),
        )
        connection.commit()
    engine.dispose()

    migrate_database(database_file, tmp_path / "backups")

    engine = build_engine(database_file)
    with Session(engine) as session:
        server = session.scalars(select(Server)).one()
        assert server.motd == "Salut"
        server.motd = "§6" + "m" * 254
        session.commit()
        session.add(_server(name="SURVIE", port=25566))
        with pytest.raises(IntegrityError):
            session.commit()
