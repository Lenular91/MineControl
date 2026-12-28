"""The game master's tab of a Fallen Kingdom server (ADR 0042).

Names are plain strings here: the service checks each one (team and player
formats, colours, rules) and answers 422 with a precise code, so that nothing
unchecked reaches a console command.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from minecontrol.db.models import FkCombat
from minecontrol.services import fk_commands as fk
from minecontrol.services.fallen_kingdom import (
    FkPreload,
    FkPreloadPlan,
    FkState,
    FkStep,
    FkTeam,
)
from minecontrol.services.fk_console import FkLive, FkPhase, PluginRule
from minecontrol.services.fk_events import VisitStatus
from minecontrol.services.fk_layout import MAX_PLAYERS, MAX_TEAMS, MIN_PLAYERS, TeamSplit
from minecontrol.services.fk_maps import Arena, Plan


class FkJoinRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    target: str = Field(pattern=r"^[a-zA-Z0-9_]{3,16}$")


class FkTeamBody(BaseModel):
    name: str = Field(max_length=16, description="1 to 16 letters (A-Z), digits or _")
    color: str = Field(max_length=16, description="The plugin's colour name (rouge, bleu…)")
    players: list[str] = Field(default_factory=list, max_length=40)
    x: int = Field(ge=-30_000_000, le=30_000_000)
    z: int = Field(ge=-30_000_000, le=30_000_000)
    radius: int = Field(default=fk.DEFAULT_BASE_RADIUS)
    block: str | None = Field(default=None, max_length=40, description="Wall block, or none")
    manual: bool = Field(
        default=False, description="A moved base, or a confirmed centre on a built map"
    )

    @classmethod
    def build(cls, team: FkTeam) -> "FkTeamBody":
        return cls(
            name=team.name,
            color=team.color,
            players=list(team.players),
            x=team.x,
            z=team.z,
            radius=team.radius,
            block=team.block,
            manual=team.manual,
        )

    def team(self) -> FkTeam:
        return FkTeam(
            name=self.name,
            color=self.color,
            players=tuple(self.players),
            x=self.x,
            z=self.z,
            radius=self.radius,
            block=self.block or None,
            manual=self.manual,
        )


class FkTeamsUpdate(BaseModel):
    expected_world: str | None = Field(default=None, max_length=255)
    game_master: str | None = Field(default=None, max_length=16)
    teams: list[FkTeamBody] = Field(max_length=MAX_TEAMS)


class FkSplitRequest(BaseModel):
    sizes: list[int] = Field(min_length=2, max_length=MAX_TEAMS, description="One entry per team")


class FkScanChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(pattern=r"^[a-f0-9]{32}$")


class FkSpotView(BaseModel):
    """A place prepared for a lock chest, on the map shipped with MineControl."""

    name: str
    x: int
    y: int
    z: int


class FkLockRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    day: int = Field(ge=1, le=99)
    seconds: int = Field(ge=1, le=3600)
    name: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,32}$")


class FkTourRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    world: str = Field(min_length=1, max_length=255)


class FkArenaUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    world: str = Field(min_length=1, max_length=255)
    arena: Arena | None


class FkPlayersUpdate(BaseModel):
    teams: int | None = Field(default=None, ge=2, le=10)
    expected_players: int = Field(ge=MIN_PLAYERS, le=MAX_PLAYERS)


class FkRulesUpdate(BaseModel):
    rules: dict[str, int | bool] = Field(max_length=40)


class FkPresetRequest(BaseModel):
    preset: Literal["classique", "rapide"]


class FkReplayRequest(BaseModel):
    confirm: str = Field(max_length=64, description="The server's name")


class FkSplitView(BaseModel):
    sizes: list[int]
    label: str = Field(description="« 5v5 », « 4v3v3 »…")
    even: bool

    @classmethod
    def build(cls, split: TeamSplit) -> "FkSplitView":
        return cls(sizes=list(split.sizes), label=split.label, even=split.even)


class FkLiveView(BaseModel):
    """From the plugin's save file and the console; « unknown » without either."""

    phase: FkPhase
    day: int | None = Field(description="Day last observed from a save or a console announcement")
    read_at: datetime | None = Field(description="When that day was observed")

    pending: fk.GameAction | None
    last_phase: FkPhase | None
    day_source: Literal["console", "save"] | None
    autosave: bool = Field(
        description="False once a game was stopped since the server started: the plugin "
        "then saves nothing until the server stops"
    )

    @classmethod
    def build(cls, live: FkLive) -> "FkLiveView":
        return cls(
            phase=live.phase,
            day=live.day,
            read_at=live.read_at,
            day_source=live.day_source,
            pending=live.pending,
            last_phase=live.last_phase,
            autosave=live.autosave,
        )


class FkRuleView(BaseModel):
    name: str
    kind: Literal["day", "minutes", "bool", "int"]
    group: Literal["calendrier", "assauts", "combat", "divers"]
    label: str
    minimum: int | None
    maximum: int | None


class FkPreloadView(BaseModel):
    ready: int
    bases: int
    launch: bool = Field(description="The game starts next; false: generation only")

    @classmethod
    def build(cls, state: FkPreload) -> "FkPreloadView":
        return cls(ready=state.ready, bases=state.bases, launch=state.launch)


class FkPreloadPlanView(BaseModel):
    mode: fk.PreloadMode = Field(
        description="load: loaded before each game (1.13.1 or later); generate: only the "
        "missing terrain (1.8 to 1.10); none"
    )
    bases: int
    chunks: int
    missing: int = Field(description="Chunks the saved world does not contain yet")

    @classmethod
    def build(cls, plan: FkPreloadPlan) -> "FkPreloadPlanView":
        return cls(mode=plan.mode, bases=plan.bases, chunks=plan.chunks, missing=plan.missing)


class FkView(BaseModel):
    target_teams: int | None
    setup_pending: bool
    original: str | None
    guarded: bool = Field(description="Only the game master breaks the map before the game")
    world: str
    plans: list[Plan]
    arena: Arena | None
    capacities: dict[str, int]
    requested_map: str
    automatic: bool
    tour: VisitStatus | None
    combat: FkCombat
    expected_players: int
    border_side: int
    game_master: str | None
    teams: list[FkTeamBody]
    rules: dict[str, int | bool] = Field(description="The values MineControl sets")
    rules_pending: bool = Field(description="Saved while stopped: sent once the server is ready")
    splits: list[FkSplitView]
    live: FkLiveView
    has_pregame_backup: bool
    launching: bool = Field(description="The backup or the bases are being prepared")
    preload: FkPreloadView | None = Field(description="The bases are being loaded")
    launch_error: str | None = Field(
        description="Why the last launch failed: an error code (save_not_confirmed…)"
    )
    rule_specs: list[FkRuleView]
    colors: list[str]
    plugin_rules: dict[str, PluginRule] | None = Field(
        description="Every rule as the plugin saved it; null when there is no readable save"
    )

    @classmethod
    def build(cls, state: FkState) -> "FkView":
        return cls(
            world=state.world,
            target_teams=state.target_teams,
            setup_pending=state.setup_pending,
            original=state.original,
            guarded=state.guarded,
            tour=state.tour,
            plans=state.plans,
            arena=state.arena,
            capacities=state.capacities,
            requested_map=state.requested_map,
            automatic=state.automatic,
            combat=state.combat,
            expected_players=state.expected_players,
            border_side=state.border_side,
            game_master=state.game_master,
            teams=[FkTeamBody.build(team) for team in state.teams],
            rules=state.rules,
            rules_pending=state.rules_pending,
            splits=[FkSplitView.build(split) for split in state.splits],
            live=FkLiveView.build(state.live),
            has_pregame_backup=state.has_pregame_backup,
            launching=state.launching,
            preload=FkPreloadView.build(state.preload) if state.preload else None,
            launch_error=state.launch_error,
            plugin_rules=state.plugin_rules,
            rule_specs=[
                FkRuleView(
                    name=spec.name,
                    kind=spec.kind,
                    group=spec.group,
                    label=spec.label,
                    minimum=spec.minimum,
                    maximum=spec.maximum,
                )
                for spec in fk.RULES.values()
            ],
            colors=[color for _, color in fk.DEFAULT_TEAMS]
            + sorted(fk.COLORS - {color for _, color in fk.DEFAULT_TEAMS}),
        )


class FkStepView(BaseModel):
    label: str
    ok: bool
    detail: str | None

    @classmethod
    def build(cls, step: FkStep) -> "FkStepView":
        return cls(label=step.label, ok=step.ok, detail=step.detail)


class FkToolRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    tool: fk.Tool
    value: str = Field(default="", max_length=40)
    line: int = Field(
        default=0, ge=0, le=14, description="The plugin's own number: 0 is the last line"
    )
    color: str = Field(default="f", pattern="^[0-9a-f]$")


class FkBaseCommand(BaseModel):
    command: str = Field(description="What to type in game if the link does not show")
