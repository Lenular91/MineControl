"""Settings worth changing for a server, from what MineControl knows (ADR 0021).

Each recommendation says what it would change and why; nothing is changed
here. The interface applies one only when the user clicks, through the
routes that already change a server (``PATCH /servers/{id}``) or its
``server.properties`` (``PUT …/properties``), with their usual checks.

Rules, written by hand, from facts only:

- **Java options**: a server on the standard options gains from the
  optimized ones (G1 tuned for Minecraft).
- **More memory**: Java ran out of memory during the last run (half as much
  again), or less than 2 Go is given.
- **Less memory**: more than three quarters of the machine is given; the
  system and the other programs need the rest.
- **Distances**: when the server lags (``Can't keep up`` or a frozen tick in
  the last run, or a measured TPS under 18), a view distance above 8 and a
  simulation distance above 6 cost the most. Apart from that, a simulation
  distance above the view distance only spends work on chunks nobody sees.

A memory never exceeds what the machine allows; a distance is only lowered.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from minecontrol.db.models import JvmProfile, Server
from minecontrol.services.diagnostics import Finding, FindingCode
from minecontrol.services.server_properties import PROPERTIES_FILE, read_properties
from minecontrol.services.tps import TpsReading

MEMORY_STEP_MB = 512
MIN_RECOMMENDED_MB = 2048
MACHINE_SHARE = 0.75  # at most this share of the machine for one server
MIN_GOOD_TPS = 18.0
LAGGING_VIEW_DISTANCE = 8
LAGGING_SIMULATION_DISTANCE = 6
OUT_OF_MEMORY_FACTOR = 1.5


class RecommendationCode(StrEnum):
    JVM_OPTIMIZED = "jvm_optimized"
    MEMORY_MORE = "memory_more"
    MEMORY_LESS = "memory_less"
    VIEW_DISTANCE = "view_distance"
    SIMULATION_DISTANCE = "simulation_distance"


class Reason(StrEnum):
    STANDARD_OPTIONS = "standard_options"
    OUT_OF_MEMORY = "out_of_memory"
    BELOW_MINIMUM = "below_minimum"
    ABOVE_MACHINE = "above_machine"
    LAGGING = "lagging"
    SIMULATION_ABOVE_VIEW = "simulation_above_view"


class Target(StrEnum):
    SERVER = "server"  # PATCH /servers/{id}
    PROPERTIES = "properties"  # PUT /servers/{id}/properties


@dataclass(frozen=True, slots=True)
class Recommendation:
    code: RecommendationCode
    reason: Reason
    target: Target
    changes: dict[str, int | str]
    current: dict[str, int | str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Facts:
    """What the rules read; gathered by the caller."""

    jvm_profile: JvmProfile
    memory_min_mb: int
    memory_max_mb: int
    system_memory_mb: int
    properties: Mapping[str, str]  # empty before the first start
    findings: Sequence[Finding]
    tps: TpsReading | None


def _floor_step(megabytes: float) -> int:
    return int(megabytes // MEMORY_STEP_MB) * MEMORY_STEP_MB


def _ceil_step(megabytes: float) -> int:
    return -int(-megabytes // MEMORY_STEP_MB) * MEMORY_STEP_MB


def _distance(properties: Mapping[str, str], key: str) -> int | None:
    try:
        return int(properties[key].strip())
    except (KeyError, ValueError):
        return None


def lagging(facts: Facts) -> bool:
    codes = {finding.code for finding in facts.findings}
    if codes & {FindingCode.OVERLOADED, FindingCode.SERVER_FROZEN}:
        return True
    return facts.tps is not None and facts.tps.tps < MIN_GOOD_TPS


def _memory(facts: Facts) -> Recommendation | None:
    limit = max(_floor_step(facts.system_memory_mb * MACHINE_SHARE), MEMORY_STEP_MB)
    current: dict[str, int | str] = {
        "memory_min_mb": facts.memory_min_mb,
        "memory_max_mb": facts.memory_max_mb,
    }
    if facts.memory_max_mb > limit:
        changes: dict[str, int | str] = {"memory_max_mb": limit}
        if facts.memory_min_mb > limit:
            changes["memory_min_mb"] = limit
        return Recommendation(
            RecommendationCode.MEMORY_LESS, Reason.ABOVE_MACHINE, Target.SERVER, changes, current
        )
    out_of_memory = any(f.code is FindingCode.OUT_OF_MEMORY for f in facts.findings)
    wanted = MIN_RECOMMENDED_MB
    if out_of_memory:
        wanted = max(wanted, _ceil_step(facts.memory_max_mb * OUT_OF_MEMORY_FACTOR))
    suggested = min(wanted, limit)
    if suggested <= facts.memory_max_mb:
        return None
    reason = Reason.OUT_OF_MEMORY if out_of_memory else Reason.BELOW_MINIMUM
    return Recommendation(
        RecommendationCode.MEMORY_MORE,
        reason,
        Target.SERVER,
        {"memory_max_mb": suggested},
        current,
    )


def _distances(facts: Facts) -> list[Recommendation]:
    view = _distance(facts.properties, "view-distance")
    simulation = _distance(facts.properties, "simulation-distance")
    found: list[Recommendation] = []
    if lagging(facts):
        if view is not None and view > LAGGING_VIEW_DISTANCE:
            found.append(
                Recommendation(
                    RecommendationCode.VIEW_DISTANCE,
                    Reason.LAGGING,
                    Target.PROPERTIES,
                    {"view-distance": str(LAGGING_VIEW_DISTANCE)},
                    {"view-distance": str(view)},
                )
            )
        if simulation is not None and simulation > LAGGING_SIMULATION_DISTANCE:
            found.append(
                Recommendation(
                    RecommendationCode.SIMULATION_DISTANCE,
                    Reason.LAGGING,
                    Target.PROPERTIES,
                    {"simulation-distance": str(LAGGING_SIMULATION_DISTANCE)},
                    {"simulation-distance": str(simulation)},
                )
            )
            return found
    if view is not None and simulation is not None and simulation > view:
        found.append(
            Recommendation(
                RecommendationCode.SIMULATION_DISTANCE,
                Reason.SIMULATION_ABOVE_VIEW,
                Target.PROPERTIES,
                {"simulation-distance": str(view)},
                {"simulation-distance": str(simulation)},
            )
        )
    return found


def recommend(facts: Facts) -> list[Recommendation]:
    """Most useful first: memory, Java options, then distances."""
    found: list[Recommendation] = []
    if (memory := _memory(facts)) is not None:
        found.append(memory)
    if facts.jvm_profile is JvmProfile.STANDARD:
        found.append(
            Recommendation(
                RecommendationCode.JVM_OPTIMIZED,
                Reason.STANDARD_OPTIONS,
                Target.SERVER,
                {"jvm_profile": JvmProfile.OPTIMIZED.value},
                {"jvm_profile": JvmProfile.STANDARD.value},
            )
        )
    found.extend(_distances(facts))
    return found


def server_properties(server_dir: Path) -> dict[str, str]:
    """The server's settings; none when unreadable or not written yet."""
    try:
        return read_properties(server_dir / PROPERTIES_FILE)
    except OSError:
        return {}


def facts_for(
    server: Server,
    *,
    system_memory_mb: int,
    server_dir: Path,
    findings: Sequence[Finding],
    tps: TpsReading | None,
) -> Facts:
    return Facts(
        jvm_profile=server.jvm_profile,
        memory_min_mb=server.memory_min_mb,
        memory_max_mb=server.memory_max_mb,
        system_memory_mb=system_memory_mb,
        properties=server_properties(server_dir),
        findings=findings,
        tps=tps,
    )
