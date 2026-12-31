"""ORM models: what MineControl remembers between restarts.

Runtime state (is a process running right now, its CPU, its console) lives in
memory; the database keeps configuration, run history and the event journal.
Every rule that can be enforced by SQLite is a constraint here; business rules
that need context (machine RAM, Windows excluded ports, catalog) live in the
services.
"""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from minecontrol.db.base import Base
from minecontrol.db.types import UTCDateTime, utc_now

MIN_SERVER_PORT = 1024  # below: privileged / well-known ports
MAX_SERVER_PORT = 65535
MIN_MEMORY_MB = 512
MSMP_SECRET_LENGTH = 40  # required by Minecraft: exactly 40 alphanumerics
MAX_COMMAND_LENGTH = 1000  # one console command, as typed by the user
MAX_BACKUP_LABEL_LENGTH = 100
BACKUP_INTERVALS_HOURS = (1, 6, 12, 24)
MAX_BACKUPS_KEPT = 50
MINUTES_PER_DAY = 24 * 60
PLUGIN_DIGEST_ALGORITHMS = ("sha256", "sha512")


class JvmProfile(StrEnum):
    STANDARD = "standard"  # only the memory options
    OPTIMIZED = "optimized"  # G1 tuned for Minecraft (services/jvm_options.py)


class ServerSoftware(StrEnum):
    VANILLA = "vanilla"
    PAPER = "paper"
    FABRIC = "fabric"  # Vanilla's server launched by the Fabric loader (ADR 0024)
    NEOFORGE = "neoforge"  # set up by NeoForge's own installer (ADR 0026)
    FORGE = "forge"  # set up by Forge's own installer (ADR 0027)


class GameMode(StrEnum):
    SURVIVAL = "survival"
    CREATIVE = "creative"
    ADVENTURE = "adventure"
    SPECTATOR = "spectator"


class Difficulty(StrEnum):
    PEACEFUL = "peaceful"
    EASY = "easy"
    NORMAL = "normal"
    HARD = "hard"


class InstallState(StrEnum):
    PENDING = "pending"  # configured, files not installed yet
    INSTALLING = "installing"
    INSTALLED = "installed"
    FAILED = "failed"


class StopReason(StrEnum):
    REQUESTED = "requested"  # user asked (stop command)
    BACKEND_SHUTDOWN = "backend_shutdown"  # MineControl stopped it while exiting
    CRASHED = "crashed"  # exited on its own with an error
    KILLED = "killed"  # forced after the graceful stop failed (confirmed by the user)
    ORPHAN_STOPPED = "orphan_stopped"  # found running after a MineControl crash, then stopped
    LOST = "lost"  # MineControl crashed and the process was gone at next startup


class BackupKind(StrEnum):
    MANUAL = "manual"  # asked by the user: never deleted automatically
    AUTOMATIC = "automatic"  # by the schedule, pruned by its retention
    PRE_RESTORE = "pre_restore"  # the server as it was before a restore


class PluginSource(StrEnum):
    MODRINTH = "modrinth"
    HANGAR = "hangar"


class ModpackOrigin(StrEnum):
    MODRINTH = "modrinth"  # chosen in Modrinth's catalogue
    FILE = "file"  # a .mrpack sent by the user


class EventLevel(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


def _enum[E: StrEnum](enum: type[E], name: str) -> Enum:
    """Stored as text (its value) with a CHECK constraint listing allowed values."""
    return Enum(
        enum,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=max(len(member.value) for member in enum),
        values_callable=lambda members: [member.value for member in members],
        validate_strings=True,
    )


def _new_id() -> str:
    return uuid.uuid4().hex


class Server(Base):
    """A configured Minecraft server. Its folder is ``servers/<id>``."""

    __tablename__ = "servers"
    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="name_not_blank"),
        CheckConstraint("length(minecraft_version) > 0", name="version_not_blank"),
        CheckConstraint(f"port BETWEEN {MIN_SERVER_PORT} AND {MAX_SERVER_PORT}", name="port_range"),
        CheckConstraint(f"memory_min_mb >= {MIN_MEMORY_MB}", name="memory_min"),
        CheckConstraint("memory_max_mb >= memory_min_mb", name="memory_order"),
        CheckConstraint("max_players BETWEEN 1 AND 1000", name="max_players_range"),
        CheckConstraint("java_major >= 8", name="java_major_min"),
        CheckConstraint("software_build IS NULL OR software_build > 0", name="build_positive"),
        CheckConstraint(
            f"msmp_secret IS NULL OR length(msmp_secret) = {MSMP_SECRET_LENGTH}",
            name="msmp_secret_length",
        ),
        CheckConstraint(
            "daily_restart_minute IS NULL OR "
            f"daily_restart_minute BETWEEN 0 AND {MINUTES_PER_DAY - 1}",
            name="daily_restart_minute_range",
        ),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_new_id)
    # NOCASE: "Survie" and "SURVIE" are the same name (ASCII letters).
    name: Mapped[str] = mapped_column(String(64, collation="NOCASE"), unique=True)
    software: Mapped[ServerSoftware] = mapped_column(_enum(ServerSoftware, "software"))
    minecraft_version: Mapped[str] = mapped_column(String(64))
    software_build: Mapped[int | None] = mapped_column(Integer)  # Paper build number
    # Fabric loader or NeoForge build installed
    loader_version: Mapped[str | None] = mapped_column(String(64))
    java_major: Mapped[int] = mapped_column(Integer)
    memory_min_mb: Mapped[int] = mapped_column(Integer)
    memory_max_mb: Mapped[int] = mapped_column(Integer)
    port: Mapped[int] = mapped_column(Integer, unique=True)
    max_players: Mapped[int] = mapped_column(Integer)
    gamemode: Mapped[GameMode] = mapped_column(_enum(GameMode, "gamemode"))
    difficulty: Mapped[Difficulty] = mapped_column(_enum(Difficulty, "difficulty"))
    motd: Mapped[str] = mapped_column(String(256), default="A Minecraft Server")
    # Rows made before migration 0007 keep the standard options.
    jvm_profile: Mapped[JvmProfile] = mapped_column(
        _enum(JvmProfile, "jvm_profile"),
        default=JvmProfile.OPTIMIZED,
        server_default=JvmProfile.STANDARD.value,
    )
    # Reliability (ADR 0023): each one off until the user turns it on.
    restart_on_crash: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"))
    # Minutes after local midnight, on the PC's clock; None: no daily restart.
    daily_restart_minute: Mapped[int | None] = mapped_column(Integer)
    start_with_app: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"))
    # Port opened on the box by UPnP while it runs (ADR 0032); off until asked.
    open_to_friends: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"))
    allow_public: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"))
    # A Fabric server with performance mods, shown as Vanilla (ADR 0038).
    vanilla_optimized: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("0")
    )
    # The lobby and its games, on Paper (ADR 0053).
    minigames: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"))
    # Scores are added up from there; None: from the first round (ADR 0054).
    evening_started_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    # The players with a title before their name, in those games (ADR 0072).
    founder: Mapped[str | None] = mapped_column(String(16))
    admins: Mapped[list[str]] = mapped_column(JSON, default=list, server_default=text("'[]'"))
    # The best time of each race, as the game last told it: {arena: [player, ticks]} (ADR 0095).
    race_records: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, server_default=text("'{}'")
    )
    # Set only when the user explicitly accepts the Minecraft EULA.
    eula_accepted_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    install_state: Mapped[InstallState] = mapped_column(
        _enum(InstallState, "install_state"), default=InstallState.PENDING
    )
    # Management protocol (Minecraft 1.21.9+), bound to 127.0.0.1 only.
    msmp_secret: Mapped[str | None] = mapped_column(String(MSMP_SECRET_LENGTH))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, onupdate=utc_now)

    runs: Mapped[list["ServerRun"]] = relationship(
        back_populates="server", cascade="all, delete-orphan", passive_deletes=True
    )
    events: Mapped[list["Event"]] = relationship(back_populates="server", passive_deletes=True)
    commands: Mapped[list["ConsoleCommand"]] = relationship(
        back_populates="server", cascade="all, delete-orphan", passive_deletes=True
    )
    backups: Mapped[list["Backup"]] = relationship(
        back_populates="server", cascade="all, delete-orphan", passive_deletes=True
    )
    backup_schedule: Mapped["BackupSchedule | None"] = relationship(
        back_populates="server", cascade="all, delete-orphan", passive_deletes=True
    )
    installed_plugins: Mapped[list["InstalledPlugin"]] = relationship(
        back_populates="server", cascade="all, delete-orphan", passive_deletes=True
    )
    minigame_rounds: Mapped[list["MinigameRound"]] = relationship(
        back_populates="server", cascade="all, delete-orphan", passive_deletes=True
    )
    discord_webhook: Mapped["DiscordWebhook | None"] = relationship(
        back_populates="server", cascade="all, delete-orphan", passive_deletes=True
    )
    modpack: Mapped["ServerModpack | None"] = relationship(
        back_populates="server", cascade="all, delete-orphan", passive_deletes=True
    )
    fk_game: Mapped["FkGame | None"] = relationship(
        back_populates="server", cascade="all, delete-orphan", passive_deletes=True
    )
    fk_reports: Mapped[list["FkReport"]] = relationship(
        back_populates="server", cascade="all, delete-orphan", passive_deletes=True
    )
    stat_snapshots: Mapped[list["PlayerStatSnapshot"]] = relationship(
        back_populates="server", cascade="all, delete-orphan", passive_deletes=True
    )
    installed_datapacks: Mapped[list["InstalledDatapack"]] = relationship(
        back_populates="server", cascade="all, delete-orphan", passive_deletes=True
    )

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        # Python-side defaults visible before the first flush.
        now = utc_now()
        self.created_at = kwargs.get("created_at", now)  # type: ignore[assignment]
        self.updated_at = kwargs.get("updated_at", self.created_at)  # type: ignore[assignment]


class ServerRun(Base):
    """One execution of a server process.

    An open run (``stopped_at`` NULL) at startup means MineControl crashed while
    the server was running: the process is an orphan candidate, identified by
    ``pid`` + ``process_created_at`` (ADR 0002, 0010).
    """

    __tablename__ = "server_runs"
    __table_args__ = (
        CheckConstraint("stopped_at IS NULL OR stopped_at >= started_at", name="stop_after_start"),
        CheckConstraint("pid > 0", name="pid_positive"),
        # At most one open run per server.
        Index(
            "uq_server_runs_open", "server_id", unique=True, sqlite_where=text("stopped_at IS NULL")
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    server_id: Mapped[str] = mapped_column(ForeignKey("servers.id", ondelete="CASCADE"), index=True)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime())
    stopped_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    pid: Mapped[int] = mapped_column(Integer)
    process_created_at: Mapped[float] = mapped_column(Float)  # psutil create_time()
    exit_code: Mapped[int | None] = mapped_column(Integer)
    stop_reason: Mapped[StopReason | None] = mapped_column(_enum(StopReason, "stop_reason"))

    server: Mapped[Server] = relationship(back_populates="runs")


class Event(Base):
    """Journal entry shown as "recent events"; kept when its server is deleted."""

    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, index=True)
    server_id: Mapped[str | None] = mapped_column(
        ForeignKey("servers.id", ondelete="SET NULL"), index=True
    )
    level: Mapped[EventLevel] = mapped_column(_enum(EventLevel, "level"))
    kind: Mapped[str] = mapped_column(String(64))  # e.g. "server.created"
    message: Mapped[str] = mapped_column(String(500))

    server: Mapped[Server | None] = relationship(back_populates="events")

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self.created_at = kwargs.get("created_at", utc_now())  # type: ignore[assignment]


class ConsoleCommand(Base):
    """A command the user sent to a server's console (history, newest last)."""

    __tablename__ = "console_commands"
    __table_args__ = (
        CheckConstraint(
            f"length(command) BETWEEN 1 AND {MAX_COMMAND_LENGTH}", name="command_length"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    server_id: Mapped[str] = mapped_column(ForeignKey("servers.id", ondelete="CASCADE"), index=True)
    sent_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)
    command: Mapped[str] = mapped_column(String(MAX_COMMAND_LENGTH))

    server: Mapped[Server] = relationship(back_populates="commands")

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self.sent_at = kwargs.get("sent_at", utc_now())  # type: ignore[assignment]


class Backup(Base):
    """A finished backup of a server's folder: ``backups/<server id>/<id>.zip``.

    The row is only added once the archive is complete; an archive without a
    row is an interrupted backup.
    """

    __tablename__ = "backups"
    __table_args__ = (
        CheckConstraint("size_bytes >= 0", name="size_positive"),
        CheckConstraint("file_count >= 0", name="file_count_positive"),
        CheckConstraint(
            f"label IS NULL OR length(label) BETWEEN 1 AND {MAX_BACKUP_LABEL_LENGTH}",
            name="label_length",
        ),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_new_id)
    server_id: Mapped[str] = mapped_column(ForeignKey("servers.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)
    kind: Mapped[BackupKind] = mapped_column(_enum(BackupKind, "kind"))
    label: Mapped[str | None] = mapped_column(String(MAX_BACKUP_LABEL_LENGTH))
    minecraft_version: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int] = mapped_column(Integer)
    file_count: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    fk_snapshot: Mapped[dict[str, object] | None] = mapped_column(JSON, nullable=True)
    running: Mapped[bool] = mapped_column(default=False)  # taken while the server ran

    server: Mapped[Server] = relationship(back_populates="backups")

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self.id = kwargs.get("id", _new_id())  # type: ignore[assignment]
        self.created_at = kwargs.get("created_at", utc_now())  # type: ignore[assignment]


class BackupSchedule(Base):
    """Automatic backups of a server; no row: none."""

    __tablename__ = "backup_schedules"
    __table_args__ = (
        CheckConstraint(
            f"interval_hours IN ({', '.join(map(str, BACKUP_INTERVALS_HOURS))})",
            name="interval_allowed",
        ),
        CheckConstraint(f"keep BETWEEN 1 AND {MAX_BACKUPS_KEPT}", name="keep_range"),
    )

    server_id: Mapped[str] = mapped_column(
        ForeignKey("servers.id", ondelete="CASCADE"), primary_key=True
    )
    interval_hours: Mapped[int] = mapped_column(Integer)
    keep: Mapped[int] = mapped_column(Integer)  # automatic backups kept, newest first
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)

    server: Mapped[Server] = relationship(back_populates="backup_schedule")

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self.updated_at = kwargs.get("updated_at", utc_now())  # type: ignore[assignment]


class InstalledPlugin(Base):
    """A plugin MineControl downloaded from a catalogue and verified (ADR 0020).

    Its jar is ``plugins/<file_name>``, or ``<file_name>.disabled``; a jar
    added by hand has no row. The digest is the one the source published, and
    the jar matched it when it was installed.
    """

    __tablename__ = "installed_plugins"
    __table_args__ = (
        # Column order gives distinct constraint names (uq_<table>_<first column>).
        UniqueConstraint("project_id", "source", "server_id"),
        UniqueConstraint("file_name", "server_id"),
        CheckConstraint("size_bytes > 0", name="size_positive"),
        CheckConstraint(
            f"algorithm IN ({', '.join(repr(name) for name in PLUGIN_DIGEST_ALGORITHMS)})",
            name="algorithm_known",
        ),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_new_id)
    server_id: Mapped[str] = mapped_column(ForeignKey("servers.id", ondelete="CASCADE"), index=True)
    source: Mapped[PluginSource] = mapped_column(_enum(PluginSource, "source"))
    project_id: Mapped[str] = mapped_column(String(64))  # Modrinth id, or Hangar slug
    project_name: Mapped[str] = mapped_column(String(200))
    version_id: Mapped[str] = mapped_column(String(100))
    version_name: Mapped[str] = mapped_column(String(100))
    # NOCASE: Windows file names ignore case.
    file_name: Mapped[str] = mapped_column(String(255, collation="NOCASE"))
    size_bytes: Mapped[int] = mapped_column(Integer)
    algorithm: Mapped[str] = mapped_column(String(10))
    digest: Mapped[str] = mapped_column(String(128))
    installed_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)

    server: Mapped[Server] = relationship(back_populates="installed_plugins")

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self.id = kwargs.get("id", _new_id())  # type: ignore[assignment]
        self.installed_at = kwargs.get("installed_at", utc_now())  # type: ignore[assignment]


class PregenState(StrEnum):
    WAITING = "waiting"  # for the server to run, empty
    RUNNING = "running"
    PAUSED_PLAYERS = "paused_players"  # someone is playing
    PAUSED_USER = "paused_user"  # paused by the user: no automatic resume
    DONE = "done"


class WorldPregen(Base):
    """Pre-generation of a server's world by Chunky (ADR 0039); no row: off."""

    __tablename__ = "world_pregens"
    __table_args__ = (CheckConstraint("radius_blocks > 0", name="radius_positive"),)

    server_id: Mapped[str] = mapped_column(
        ForeignKey("servers.id", ondelete="CASCADE"), primary_key=True
    )
    radius_blocks: Mapped[int] = mapped_column(Integer)
    chunks: Mapped[int] = mapped_column(Integer, default=0)  # last count Chunky printed
    percent: Mapped[float] = mapped_column(Float, default=0.0)
    state: Mapped[PregenState] = mapped_column(
        _enum(PregenState, "pregen_state"), default=PregenState.WAITING
    )
    started: Mapped[bool] = mapped_column(Boolean, default=False)  # Chunky has the task
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, onupdate=utc_now)


class FkCombat(StrEnum):
    MODERN = "modern"  # a recent version, its own combat
    MODERN_OLD_COMBAT = "modern_old_combat"  # a recent version with OldCombatMechanics
    LEGACY = "legacy"  # Minecraft 1.8.8


class FkGame(Base):
    """A server made for Fallen Kingdom (ADR 0042); no row: a classic server.

    ``teams`` is the wanted set-up, applied by MineControl's « Préparer »:
    ``[{"name", "color", "players": [str], "x", "z", "radius", "block"}]``.
    ``rules`` maps the plugin's rule names to their wanted values;
    ``rules_pending`` says they still have to be sent (saved while stopped).
    ``prepared_teams`` lists the teams MineControl created in the plugin, so
    that the next « Préparer » removes exactly those.
    """

    __tablename__ = "fk_games"
    __table_args__ = (
        CheckConstraint("expected_players BETWEEN 2 AND 40", name="expected_players_range"),
        CheckConstraint("border_side BETWEEN 500 AND 2000", name="border_side_range"),
    )

    server_id: Mapped[str] = mapped_column(
        ForeignKey("servers.id", ondelete="CASCADE"), primary_key=True
    )
    combat: Mapped[FkCombat] = mapped_column(_enum(FkCombat, "fk_combat"))
    expected_players: Mapped[int] = mapped_column(Integer)
    border_side: Mapped[int] = mapped_column(Integer)
    game_master: Mapped[str | None] = mapped_column(String(16))
    teams: Mapped[list[dict[str, object]]] = mapped_column(JSON, default=list)
    rules: Mapped[dict[str, int | bool]] = mapped_column(JSON, default=dict)
    rules_pending: Mapped[bool] = mapped_column(Boolean, default=False)
    target_teams: Mapped[int | None] = mapped_column(Integer)
    sent_setup: Mapped[dict[str, object] | None] = mapped_column(JSON, nullable=True)
    sent_roster: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    originals: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    prepared_teams: Mapped[list[str]] = mapped_column(JSON, default=list)
    arenas: Mapped[dict[str, dict[str, int | str]]] = mapped_column(JSON, default=dict)
    layout_world: Mapped[str | None] = mapped_column(String(255))
    # World folder -> team count -> local base layout and intended group size.
    map_plans: Mapped[dict[str, dict[str, dict[str, object]]]] = mapped_column(JSON, default=dict)
    pregame_backup_id: Mapped[str | None] = mapped_column(
        ForeignKey("backups.id", ondelete="SET NULL")
    )
    # The folder was put back as it was before a game, and not started since. A game
    # in the plugin's save is then an older one, which the plugin would resume.
    rewound: Mapped[bool] = mapped_column(Boolean, default=False)
    # World folder -> chunk areas kept loaded around the bases, until released.
    preloaded: Mapped[dict[str, list[list[int]]]] = mapped_column(JSON, default=dict)
    # Nobody but the game master breaks the map before the game.
    guarded: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)

    server: Mapped[Server] = relationship(back_populates="fk_game")


class FkReport(Base):
    """The scores of a finished Fallen Kingdom game (ADR 0068).

    ``teams``: ``[{"name", "color", "captured", "players": [{"name", "kills", "deaths"}]}]``.
    ``saved_at`` is what they start from, the plugin's save or else the launch: one
    of each, one game. Without a save, ``captured`` is null: nothing told it.
    ``winner`` is one of the teams, named by the game master.
    """

    __tablename__ = "fk_reports"
    __table_args__ = (UniqueConstraint("server_id", "saved_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    server_id: Mapped[str] = mapped_column(ForeignKey("servers.id", ondelete="CASCADE"))
    ended_at: Mapped[datetime] = mapped_column(UTCDateTime())
    saved_at: Mapped[datetime] = mapped_column(UTCDateTime())
    day: Mapped[int | None] = mapped_column(Integer)
    winner: Mapped[str | None] = mapped_column(String(32))
    teams: Mapped[list[dict[str, Any]]] = mapped_column(JSON)

    server: Mapped[Server] = relationship(back_populates="fk_reports")


class MinigameRound(Base):
    """A finished round of a minigame, with its points (ADR 0054).

    ``results``: ``[{"name", "place", "points"}]``, best first.
    """

    __tablename__ = "minigame_rounds"
    __table_args__ = (Index("ix_minigame_rounds_server_id_ended_at", "server_id", "ended_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    server_id: Mapped[str] = mapped_column(ForeignKey("servers.id", ondelete="CASCADE"))
    game: Mapped[str] = mapped_column(String(32))
    ended_at: Mapped[datetime] = mapped_column(UTCDateTime())
    results: Mapped[list[dict[str, str | int]]] = mapped_column(JSON)

    server: Mapped[Server] = relationship(back_populates="minigame_rounds")


class UpdateOutcome(StrEnum):
    DONE = "done"
    UNDONE = "undone"  # something failed: every file is back
    RECOVERED_DONE = "recovered_done"  # cut, then finished at the next start
    RECOVERED_UNDONE = "recovered_undone"  # cut, then undone at the next start


class MinigamesUpdate(Base):
    """The journal of the updates of a minigames server (ADR 0103). ``id`` is that of the
    journal on the disk: an update that was cut is never written twice."""

    __tablename__ = "minigames_updates"
    __table_args__ = (Index("ix_minigames_updates_server_id", "server_id", "started_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    server_id: Mapped[str] = mapped_column(ForeignKey("servers.id", ondelete="CASCADE"))
    started_at: Mapped[datetime] = mapped_column(UTCDateTime())
    ended_at: Mapped[datetime] = mapped_column(UTCDateTime())
    from_revision: Mapped[int] = mapped_column(Integer)
    to_revision: Mapped[int] = mapped_column(Integer)
    outcome: Mapped[UpdateOutcome] = mapped_column(_enum(UpdateOutcome, "update_outcome"))
    files: Mapped[int] = mapped_column(Integer)  # read back, one by one
    error_code: Mapped[str | None] = mapped_column(String(64))


class VitalsLevel(StrEnum):
    OFF = "off"
    ESSENTIAL = "essential"  # measured in the background
    ADVANCED = "advanced"  # and more, only while somebody looks at it


VITALS_INTERVALS = (5, 10, 30, 60)  # seconds


class VitalsSettings(Base):
    """What the diagnosis of a server measures (ADR 0104); no row: the defaults."""

    __tablename__ = "vitals_settings"
    __table_args__ = (
        CheckConstraint(
            f"interval_seconds IN ({', '.join(map(str, VITALS_INTERVALS))})",
            name="interval_allowed",
        ),
        CheckConstraint("slow_tps BETWEEN 1 AND 19.5", name="slow_tps_range"),
        CheckConstraint("slow_tick_ms BETWEEN 100 AND 10000", name="slow_tick_range"),
    )

    server_id: Mapped[str] = mapped_column(
        ForeignKey("servers.id", ondelete="CASCADE"), primary_key=True
    )
    level: Mapped[VitalsLevel] = mapped_column(_enum(VitalsLevel, "vitals_level"))
    interval_seconds: Mapped[int] = mapped_column(Integer)
    slow_tps: Mapped[float] = mapped_column(Float)
    slow_tick_ms: Mapped[int] = mapped_column(Integer)


class ServerSlowdown(Base):
    """A moment when a server could not keep up (ADR 0104). What was not known stays empty."""

    __tablename__ = "server_slowdowns"
    __table_args__ = (Index("ix_server_slowdowns_server_id", "server_id", "started_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    server_id: Mapped[str] = mapped_column(ForeignKey("servers.id", ondelete="CASCADE"))
    started_at: Mapped[datetime] = mapped_column(UTCDateTime())
    ended_at: Mapped[datetime] = mapped_column(UTCDateTime())  # the last slow measure
    lowest_tps: Mapped[float | None] = mapped_column(Float)
    longest_tick_ms: Mapped[float | None] = mapped_column(Float)
    gc_ms: Mapped[float | None] = mapped_column(Float)  # the longest pause of Java meanwhile
    players: Mapped[int | None] = mapped_column(Integer)
    during: Mapped[list[str]] = mapped_column(JSON)  # what was going on: games, a backup


class DiscordWebhook(Base):
    """The Discord channel a server writes in (ADR 0075); no row: none.

    ``token`` is a secret: whoever has it can write in that channel.
    """

    __tablename__ = "discord_webhooks"

    server_id: Mapped[str] = mapped_column(
        ForeignKey("servers.id", ondelete="CASCADE"), primary_key=True
    )
    webhook_id: Mapped[str] = mapped_column(String(20))
    token: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(80))  # its name on Discord
    post_state: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"))
    post_results: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"))
    state_message_id: Mapped[str | None] = mapped_column(String(20))
    # The last evening published: its message, and its first round.
    results_message_id: Mapped[str | None] = mapped_column(String(20))
    results_first_round: Mapped[int | None] = mapped_column(Integer)
    # Rounds up to this one are published, or older than the option.
    results_last_round: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    # The server's ``evening_started_at`` those rounds were read with.
    evening_started_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    server: Mapped[Server] = relationship(back_populates="discord_webhook")


class ServerModpack(Base):
    """The Modrinth modpack a server was made from (ADR 0025); no row: none.

    The pack itself is kept as ``modpacks/<server id>.mrpack``. ``contents``
    lists what the pack put on the server, with the digests written, so that
    an update can tell the pack's files from the user's changes:
    ``{"files": [{"path", "sha512", "size"}], "overrides": [{"path", "sha512"}]}``.
    ``applied_at`` stays empty until the pack's files are on the server.
    """

    __tablename__ = "server_modpacks"

    server_id: Mapped[str] = mapped_column(
        ForeignKey("servers.id", ondelete="CASCADE"), primary_key=True
    )
    origin: Mapped[ModpackOrigin] = mapped_column(_enum(ModpackOrigin, "origin"))
    project_id: Mapped[str | None] = mapped_column(String(64))  # Modrinth's project
    version_id: Mapped[str | None] = mapped_column(String(64))  # Modrinth's version
    name: Mapped[str] = mapped_column(String(200))
    version: Mapped[str] = mapped_column(String(100))  # the pack's own version
    minecraft_version: Mapped[str] = mapped_column(String(64))
    loader_version: Mapped[str] = mapped_column(String(64))
    file_name: Mapped[str] = mapped_column(String(255))  # offered to the players
    contents: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    applied_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)

    server: Mapped[Server] = relationship(back_populates="modpack")

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self.contents = kwargs.get("contents", {})  # type: ignore[assignment]
        self.created_at = kwargs.get("created_at", utc_now())  # type: ignore[assignment]


class RemoteAccess(Base):
    """Remote access settings (ADR 0031): a single row, ``id = 1``."""

    __tablename__ = "remote_access"
    __table_args__ = (
        CheckConstraint("id = 1", name="single_row"),
        CheckConstraint("failed_attempts >= 0", name="failed_attempts_not_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    password_hash: Mapped[str | None] = mapped_column(String(200))
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"))
    # This PC's Tailscale name (pc.tailnet.ts.net), accepted as Host while enabled
    host: Mapped[str | None] = mapped_column(String(253))
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    locked_until: Mapped[datetime | None] = mapped_column(UTCDateTime())


class RemoteSession(Base):
    """A device signed in remotely; only the SHA-256 of its token is kept."""

    __tablename__ = "remote_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)


class PlayerStatSnapshot(Base):
    """A player's statistics on a given day (ADR 0033), for "this week" and "this month".

    ``data`` is the normalized statistics (category -> id -> value) as JSON,
    compressed with zlib. Taken only when the player's file changed.
    """

    __tablename__ = "player_stat_snapshots"
    __table_args__ = (UniqueConstraint("server_id", "uuid", "taken_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    server_id: Mapped[str] = mapped_column(ForeignKey("servers.id", ondelete="CASCADE"))
    uuid: Mapped[str] = mapped_column(String(36))
    taken_at: Mapped[datetime] = mapped_column(UTCDateTime())
    data: Mapped[bytes] = mapped_column(LargeBinary)

    server: Mapped[Server] = relationship(back_populates="stat_snapshots")


class InstalledDatapack(Base):
    """A datapack MineControl downloaded from Modrinth and verified (ADR 0034).

    Its archive is ``<level-name>/datapacks/<file_name>``, or
    ``<file_name>.disabled``; a pack added by hand has no row. The SHA-512 is
    the one Modrinth published, and the archive matched it when installed.
    """

    __tablename__ = "installed_datapacks"
    __table_args__ = (
        # Column order gives distinct constraint names (uq_<table>_<first column>).
        UniqueConstraint("project_id", "server_id"),
        UniqueConstraint("file_name", "server_id"),
        CheckConstraint("size_bytes > 0", name="size_positive"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_new_id)
    server_id: Mapped[str] = mapped_column(ForeignKey("servers.id", ondelete="CASCADE"), index=True)
    project_id: Mapped[str] = mapped_column(String(64))  # Modrinth id
    project_name: Mapped[str] = mapped_column(String(200))
    version_id: Mapped[str] = mapped_column(String(100))
    version_name: Mapped[str] = mapped_column(String(100))
    # NOCASE: Windows file names ignore case.
    file_name: Mapped[str] = mapped_column(String(255, collation="NOCASE"))
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha512: Mapped[str] = mapped_column(String(128))
    installed_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)

    server: Mapped[Server] = relationship(back_populates="installed_datapacks")

    def __init__(self, **kwargs: object) -> None:
        super().__init__(**kwargs)
        self.id = kwargs.get("id", _new_id())  # type: ignore[assignment]
        self.installed_at = kwargs.get("installed_at", utc_now())  # type: ignore[assignment]
