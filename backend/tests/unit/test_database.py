import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from typing import Annotated

import pytest
from alembic import command
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from minecontrol.api.deps import get_session
from minecontrol.core.config import Settings
from minecontrol.db.database import Database
from minecontrol.db.engine import build_engine
from minecontrol.db.migrate import (
    MAX_BACKUPS,
    DatabaseMigrationError,
    alembic_config,
    backup_database,
    head_revision,
    migrate_database,
)
from minecontrol.main import create_app

BASE_URL = "http://127.0.0.1:8000"


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    engine = build_engine(tmp_path / "test.db")
    yield engine
    engine.dispose()


def _revision(database_file: Path) -> str | None:
    with closing(sqlite3.connect(database_file)) as connection:
        row = connection.execute("SELECT version_num FROM alembic_version").fetchone()
    return None if row is None else str(row[0])


# --------------------------------------------------------------------------- engine


def test_engine_applies_sqlite_pragmas(engine: Engine) -> None:
    with engine.connect() as connection:
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
        assert connection.exec_driver_sql("PRAGMA journal_mode").scalar() == "wal"
        assert connection.exec_driver_sql("PRAGMA busy_timeout").scalar() == 5000
        assert connection.exec_driver_sql("PRAGMA synchronous").scalar() == 1  # NORMAL


def test_migration_engine_disables_foreign_keys(tmp_path: Path) -> None:
    engine = build_engine(tmp_path / "test.db", enforce_foreign_keys=False)
    try:
        with engine.connect() as connection:
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar() == 0
    finally:
        engine.dispose()


def test_ddl_is_transactional(engine: Engine) -> None:
    # Python's sqlite3 legacy mode would auto-commit CREATE TABLE: a failed
    # migration must leave no half-applied schema behind.
    with pytest.raises(RuntimeError), engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE half_done (id INTEGER)")
        raise RuntimeError

    with engine.connect() as connection:
        tables = connection.exec_driver_sql("SELECT name FROM sqlite_master").scalars().all()
    assert "half_done" not in tables


def test_foreign_keys_are_enforced(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE parent (id INTEGER PRIMARY KEY)")
        connection.exec_driver_sql(
            "CREATE TABLE child (id INTEGER PRIMARY KEY, parent_id INTEGER REFERENCES parent(id))"
        )

    with pytest.raises(Exception, match="FOREIGN KEY"), engine.begin() as connection:
        connection.exec_driver_sql("INSERT INTO child (parent_id) VALUES (42)")


@pytest.fixture
def notes(engine: Engine) -> Engine:
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE notes (id INTEGER PRIMARY KEY, a INTEGER)")
        connection.exec_driver_sql("INSERT INTO notes VALUES (1, 1)")
    return engine


def test_a_write_after_a_read_accepts_another_writer(notes: Engine) -> None:
    """SQLite says « database is locked » at once when what was read is out of date."""
    with notes.begin() as slow:
        assert slow.exec_driver_sql("SELECT a FROM notes").scalar() == 1
        with notes.begin() as quick:
            quick.exec_driver_sql("INSERT INTO notes VALUES (2, 2)")
        slow.exec_driver_sql("UPDATE notes SET a = 10 WHERE id = 1")
    with notes.connect() as connection:
        rows = connection.exec_driver_sql("SELECT id, a FROM notes ORDER BY id").all()
    assert [tuple(row) for row in rows] == [(1, 10), (2, 2)]


def test_every_write_of_a_transaction_is_undone(notes: Engine) -> None:
    for _ in range(2):  # the second time on a connection that has already written
        with pytest.raises(RuntimeError), notes.begin() as connection:
            connection.exec_driver_sql("SELECT a FROM notes").all()
            connection.exec_driver_sql("INSERT INTO notes VALUES (2, 2)")
            connection.exec_driver_sql("SELECT a FROM notes").all()
            connection.exec_driver_sql("CREATE TABLE more (id INTEGER)")
            connection.exec_driver_sql("UPDATE notes SET a = 10")
            raise RuntimeError
        with notes.connect() as connection:
            assert connection.exec_driver_sql("SELECT a FROM notes").scalars().all() == [1]
            tables = connection.exec_driver_sql("SELECT name FROM sqlite_master").scalars().all()
        assert tables == ["notes"]


# --------------------------------------------------------------------------- migrations

REVISION_A = """
from alembic import op
import sqlalchemy as sa

revision = "a"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "parent",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String, nullable=False),
    )
    op.create_table(
        "child",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("parent_id", sa.Integer, sa.ForeignKey("parent.id", ondelete="CASCADE")),
    )


def downgrade() -> None:
    raise NotImplementedError
"""

# Batch mode recreates "parent": with foreign keys ON, dropping the old table
# would cascade-delete every child row.
REVISION_B = """
from alembic import op
import sqlalchemy as sa

revision = "b"
down_revision = "a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("parent", recreate="always") as batch:
        batch.add_column(sa.Column("motd", sa.String, nullable=True))


def downgrade() -> None:
    raise NotImplementedError
"""

FAILING_REVISION_B = """
from alembic import op
import sqlalchemy as sa

revision = "b"
down_revision = "a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("parent", sa.Column("motd", sa.String, nullable=True))
    raise RuntimeError("migration bug")


def downgrade() -> None:
    raise NotImplementedError
"""

ORPHAN_REVISION_B = """
from alembic import op

revision = "b"
down_revision = "a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("INSERT INTO child (parent_id) VALUES (999)")


def downgrade() -> None:
    raise NotImplementedError
"""


def _versions(tmp_path: Path, *revisions: str) -> Path:
    versions = tmp_path / "versions"
    versions.mkdir(exist_ok=True)
    for path in versions.glob("*.py"):
        path.unlink()
    for index, source in enumerate(revisions):
        (versions / f"rev_{index}.py").write_text(source, encoding="utf-8")
    return versions


def _database_at_revision_a(tmp_path: Path) -> tuple[Path, Path]:
    database_file = tmp_path / "data" / "minecontrol.db"
    database_file.parent.mkdir()
    migrate_database(
        database_file, tmp_path / "backups", versions_dir=_versions(tmp_path, REVISION_A)
    )
    with closing(sqlite3.connect(database_file)) as connection, connection:
        connection.execute("INSERT INTO parent (id, name) VALUES (1, 'survival')")
        connection.execute("INSERT INTO child (parent_id) VALUES (1)")
    return database_file, tmp_path / "backups"


def test_new_database_is_created_at_head_without_backup(tmp_path: Path) -> None:
    database_file = tmp_path / "minecontrol.db"

    revision = migrate_database(database_file, tmp_path / "backups")

    assert revision == head_revision()
    assert _revision(database_file) == revision
    assert not (tmp_path / "backups").exists()


def test_up_to_date_database_is_left_untouched(tmp_path: Path) -> None:
    database_file = tmp_path / "minecontrol.db"
    migrate_database(database_file, tmp_path / "backups")

    migrate_database(database_file, tmp_path / "backups")

    assert not (tmp_path / "backups").exists()


def test_upgrade_backs_up_then_migrates_keeping_data(tmp_path: Path) -> None:
    database_file, backups = _database_at_revision_a(tmp_path)

    revision = migrate_database(
        database_file, backups, versions_dir=_versions(tmp_path, REVISION_A, REVISION_B)
    )

    assert revision == "b"
    (backup,) = backups.glob("*.db")
    assert "rev-a" in backup.name
    assert _revision(backup) == "a"
    with closing(sqlite3.connect(database_file)) as connection:
        assert connection.execute("SELECT id, name, motd FROM parent").fetchall() == [
            (1, "survival", None)
        ]
        assert connection.execute("SELECT parent_id FROM child").fetchall() == [(1,)]


def test_failed_migration_is_rolled_back_and_reports_backup(tmp_path: Path) -> None:
    database_file, backups = _database_at_revision_a(tmp_path)

    with pytest.raises(DatabaseMigrationError, match="migration bug") as exc_info:
        migrate_database(
            database_file, backups, versions_dir=_versions(tmp_path, REVISION_A, FAILING_REVISION_B)
        )

    assert str(backups) in str(exc_info.value)
    assert _revision(database_file) == "a"
    with closing(sqlite3.connect(database_file)) as connection:
        columns = [row[1] for row in connection.execute("PRAGMA table_info(parent)")]
    assert "motd" not in columns


def test_migration_breaking_foreign_keys_is_rolled_back(tmp_path: Path) -> None:
    database_file, backups = _database_at_revision_a(tmp_path)

    with pytest.raises(DatabaseMigrationError, match="foreign key"):
        migrate_database(
            database_file, backups, versions_dir=_versions(tmp_path, REVISION_A, ORPHAN_REVISION_B)
        )

    assert _revision(database_file) == "a"


def test_database_from_newer_version_is_refused(tmp_path: Path) -> None:
    database_file = tmp_path / "minecontrol.db"
    migrate_database(database_file, tmp_path / "backups")
    with closing(sqlite3.connect(database_file)) as connection, connection:
        connection.execute("UPDATE alembic_version SET version_num = 'from_the_future'")

    with pytest.raises(DatabaseMigrationError, match="newer version"):
        migrate_database(database_file, tmp_path / "backups")

    assert _revision(database_file) == "from_the_future"


def test_backups_are_pruned(tmp_path: Path) -> None:
    database_file = tmp_path / "minecontrol.db"
    migrate_database(database_file, tmp_path / "unused")

    for _ in range(MAX_BACKUPS + 2):
        backup_database(database_file, tmp_path / "backups", "0001")

    assert len(list((tmp_path / "backups").glob("*.db"))) == MAX_BACKUPS


# --------------------------------------------------------------------------- Database


def test_database_status_reports_revision(tmp_path: Path) -> None:
    database_file = tmp_path / "minecontrol.db"
    revision = migrate_database(database_file, tmp_path / "backups")
    database = Database(build_engine(database_file), expected_revision=revision)
    try:
        assert database.status().ok
        assert database.status().revision == revision

        with database.engine.begin() as connection:
            connection.exec_driver_sql("DROP TABLE alembic_version")
        status = database.status()
        assert not status.ok
    finally:
        database.dispose()


# --------------------------------------------------------------------------- application


def test_startup_migrates_and_health_reports_database(
    client: TestClient, settings: Settings
) -> None:
    body = client.get("/api/v1/health").json()

    assert body["status"] == "ok"
    assert body["database"] == {"status": "ok", "revision": head_revision()}
    assert _revision(settings.data_dir / "database" / "minecontrol.db") == head_revision()


def test_health_is_degraded_when_database_breaks(client: TestClient) -> None:
    database: Database = client.app.state.database  # type: ignore[attr-defined]
    with database.engine.begin() as connection:
        connection.exec_driver_sql("DROP TABLE alembic_version")

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "degraded"
    assert response.json()["database"]["status"] == "error"


def test_startup_fails_on_database_from_newer_version(settings: Settings) -> None:
    database_file = settings.data_dir / "database" / "minecontrol.db"
    database_file.parent.mkdir(parents=True)
    migrate_database(database_file, settings.data_dir / "unused")
    with closing(sqlite3.connect(database_file)) as connection, connection:
        connection.execute("UPDATE alembic_version SET version_num = 'from_the_future'")

    with pytest.raises(DatabaseMigrationError), TestClient(create_app(settings), base_url=BASE_URL):
        pass


def test_session_dependency_and_file_released_on_shutdown(settings: Settings) -> None:
    app = create_app(settings)

    @app.get("/test/db")
    def read(session: Annotated[Session, Depends(get_session)]) -> int:
        return int(session.execute(text("SELECT 41 + 1")).scalar_one())

    with TestClient(app, base_url=BASE_URL) as client:
        assert client.get("/test/db").json() == 42

    # Windows keeps files locked while a connection is open: shutdown must close them.
    database_file = settings.data_dir / "database" / "minecontrol.db"
    database_file.unlink()
    assert not database_file.exists()


def test_upgrading_an_existing_server_never_grants_public_consent(tmp_path: Path) -> None:
    db = tmp_path / "existing.db"
    backups = tmp_path / "pre-migration"
    original = build_engine(db, enforce_foreign_keys=False)
    try:
        with original.begin() as connection:
            config = alembic_config()
            config.attributes["connection"] = connection
            command.upgrade(config, "0020")
            connection.exec_driver_sql(
                """
                INSERT INTO servers (
                    id, name, software, minecraft_version, java_major, memory_min_mb,
                    memory_max_mb, port, max_players, gamemode, difficulty, motd,
                    install_state, created_at, updated_at, open_to_friends
                ) VALUES (?, 'Survie', 'vanilla', '1.21.4', 21, 1024, 2048,
                    25565, 20, 'survival', 'normal', 'Bonjour', 'installed',
                    CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 1)
                """,
                ("a" * 32,),
            )
    finally:
        original.dispose()

    migrate_database(db, backups)
    [copy] = backups.glob("*.db")
    assert _revision(copy) == "0020"
    with closing(sqlite3.connect(db)) as connection:
        assert connection.execute(
            "SELECT name, open_to_friends, allow_public FROM servers"
        ).fetchall() == [("Survie", 1, 0)]


def test_fk_migration_preserves_existing_teams(tmp_path: Path) -> None:
    db = tmp_path / "existing.db"
    engine = build_engine(db, enforce_foreign_keys=False)
    try:
        with engine.begin() as connection:
            config = alembic_config()
            config.attributes["connection"] = connection
            command.upgrade(config, "0021")
            connection.exec_driver_sql(
                """
                INSERT INTO servers (
                    id, name, software, minecraft_version, java_major, memory_min_mb,
                    memory_max_mb, port, max_players, gamemode, difficulty, motd,
                    install_state, created_at, updated_at, open_to_friends
                ) VALUES (?, 'FK', 'paper', '1.21.4', 21, 1024, 2048,
                    25565, 20, 'survival', 'normal', 'Bonjour', 'installed',
                    CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 1)
                """,
                ("a" * 32,),
            )
            connection.exec_driver_sql(
                """INSERT INTO fk_games (server_id, combat, expected_players, border_side, teams,
                    rules, rules_pending, prepared_teams, created_at)
                    VALUES (?, 'modern', 6, 900, ?, '{}', 0, '[]', CURRENT_TIMESTAMP)""",
                ("a" * 32, '[{"name":"Rouge"}]'),
            )
            command.upgrade(config, "0023")
            assert connection.exec_driver_sql(
                "SELECT teams, map_plans, layout_world, arenas FROM fk_games"
            ).fetchone() == ('[{"name":"Rouge"}]', "{}", None, "{}")
            command.downgrade(config, "0021")
            assert (
                connection.exec_driver_sql("SELECT teams FROM fk_games").scalar()
                == '[{"name":"Rouge"}]'
            )
    finally:
        engine.dispose()
