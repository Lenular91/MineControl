"""The fk_games table: one Fallen Kingdom game per server (migration 0020)."""

from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from minecontrol.db.engine import build_engine
from minecontrol.db.migrate import alembic_config
from minecontrol.db.models import FkCombat, FkGame, Server, ServerSoftware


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
    assert (game.prepared_teams, game.pregame_backup_id) == ([], None)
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
