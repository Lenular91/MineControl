"""The fk_games table: one Fallen Kingdom game per server (migration 0020),
and the fk_reports one: its finished games (migration 0028)."""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from minecontrol.db.engine import build_engine
from minecontrol.db.migrate import alembic_config
from minecontrol.db.models import FkCombat, FkGame, FkReport, Server, ServerSoftware


def _server(session: Session) -> Server:
    server = Server(
        name="FK",
        software=ServerSoftware.PAPER,
        minecraft_version="26.3",
        java_major=25,
        memory_min_mb=1024,
        memory_max_mb=2048,
        port=25565,
        max_players=10,
        gamemode="survival",
        difficulty="normal",
    )
    session.add(server)
    session.flush()
    return server


def test_fk_game_defaults_and_goes_with_server(session: Session) -> None:
    server = _server(session)
    session.add(
        FkGame(
            server_id=server.id,
            combat=FkCombat.MODERN_OLD_COMBAT,
            expected_players=10,
            border_side=1300,
        )
    )
    session.commit()

    game = session.get(FkGame, server.id)
    assert game is not None
    assert (game.game_master, game.teams, game.rules, game.rules_pending) == (None, [], {}, False)
    assert (game.prepared_teams, game.pregame_backup_id, game.rewound) == ([], None, False)
    assert server.fk_game is game

    session.delete(server)
    session.commit()
    assert session.scalars(select(FkGame)).all() == []


@pytest.mark.parametrize(("players", "side"), [(1, 500), (41, 2000), (10, 499), (10, 2001)])
def test_fk_game_limits(session: Session, players: int, side: int) -> None:
    server = _server(session)
    session.add(
        FkGame(
            server_id=server.id,
            combat=FkCombat.MODERN,
            expected_players=players,
            border_side=side,
        )
    )
    with pytest.raises(IntegrityError):
        session.commit()


def test_migration_0020_up_and_down(tmp_path: Path) -> None:
    engine = build_engine(tmp_path / "fk.db", enforce_foreign_keys=False)
    with engine.connect() as connection:
        config = alembic_config()
        config.attributes["connection"] = connection
        command.upgrade(config, "0020")
        tables = {row[0] for row in connection.exec_driver_sql("SELECT name FROM sqlite_master")}
        assert "fk_games" in tables
        command.downgrade(config, "0019")
        tables = {row[0] for row in connection.exec_driver_sql("SELECT name FROM sqlite_master")}
        assert "fk_games" not in tables
    engine.dispose()


SAVED_AT = datetime(2026, 12, 26, 21, 40, 5, 123456, tzinfo=UTC)
TEAM = {
    "name": "Rouge",
    "color": "#ff5555",
    "captured": False,
    "players": [{"name": "Alice", "kills": 2, "deaths": 1}],
}


def _report(server_id: str) -> FkReport:
    return FkReport(server_id=server_id, ended_at=SAVED_AT, saved_at=SAVED_AT, teams=[TEAM])


def test_fk_reports_go_with_the_server(session: Session) -> None:
    server = _server(session)
    session.add(_report(server.id))
    session.commit()

    kept = session.scalars(select(FkReport)).one()
    session.refresh(kept)
    assert (kept.day, kept.winner, kept.teams) == (None, None, [TEAM])
    assert kept.saved_at == SAVED_AT  # to the microsecond: it tells one game from another

    session.delete(server)
    session.commit()
    assert session.scalars(select(FkReport)).all() == []


def test_one_save_of_the_plugin_gives_one_report(session: Session) -> None:
    server = _server(session)
    session.add_all([_report(server.id), _report(server.id)])
    with pytest.raises(IntegrityError):
        session.commit()


def test_migration_0028_up_and_down(tmp_path: Path) -> None:
    engine = build_engine(tmp_path / "fk.db", enforce_foreign_keys=False)
    with engine.connect() as connection:
        config = alembic_config()
        config.attributes["connection"] = connection
        for revision, there in (("0028", True), ("0027", False)):
            (command.upgrade if there else command.downgrade)(config, revision)
            tables = {r[0] for r in connection.exec_driver_sql("SELECT name FROM sqlite_master")}
            columns = {r[1] for r in connection.exec_driver_sql("PRAGMA table_info(fk_games)")}
            assert ("fk_reports" in tables, "rewound" in columns) == (there, there)
    engine.dispose()
