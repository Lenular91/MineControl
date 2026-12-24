"""Which Java runtime a Minecraft server needs (ADR 0008).

The requirement is the highest of Mojang's ``javaVersion`` and, for Paper,
Paper's minimum. MineControl then uses the smallest LTS release at least that
high: Adoptium only publishes Windows JREs for LTS versions (no Java 16 for
Minecraft 1.17, which runs on 17), and old versions keep their Java 8.
Only runtimes installed by MineControl are used, or the ones of the Linux packages
the user chose (ADR 0066).
"""

from collections.abc import Sequence
from dataclasses import dataclass

from minecontrol.services.adoptium import AdoptiumCatalog
from minecontrol.services.errors import UnavailableError
from minecontrol.services.java_runtimes import ManagedRuntime, RuntimeStore

# Used when Adoptium cannot be reached and nothing is cached.
KNOWN_LTS: tuple[int, ...] = (8, 11, 17, 21, 25)


def recommended_major(required: int, lts: Sequence[int]) -> int | None:
    """Smallest LTS >= ``required``; None if no LTS is recent enough yet."""
    candidates = [major for major in lts if major >= required]
    return min(candidates) if candidates else None


def required_major(mojang_java: int, paper_minimum: int | None = None) -> int:
    return max(mojang_java, paper_minimum or 0)


@dataclass(frozen=True, slots=True)
class JavaChoice:
    required: int
    recommended: int | None  # None: no Temurin LTS is recent enough
    runtime: ManagedRuntime | None  # installed runtime to use, if any


class JavaSelector:
    def __init__(self, store: RuntimeStore, adoptium: AdoptiumCatalog) -> None:
        self.store = store
        self.adoptium = adoptium

    def lts_releases(self) -> Sequence[int]:
        try:
            return self.adoptium.releases().lts
        except UnavailableError:
            return KNOWN_LTS

    def choose(
        self, required: int, installed: Sequence[ManagedRuntime] | None = None
    ) -> JavaChoice:
        recommended = recommended_major(required, self.lts_releases())
        runtimes = self.store.list() if installed is None else installed
        matching = [runtime for runtime in runtimes if runtime.major == recommended]
        runtime = max(matching, key=lambda item: item.installed_at, default=None)
        return JavaChoice(required=required, recommended=recommended, runtime=runtime)
