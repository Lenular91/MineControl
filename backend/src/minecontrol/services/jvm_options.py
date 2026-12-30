"""Java options a server starts with (ADR 0021).

- **standard**: none but the memory: the JVM chooses for itself. Servers made
  before this choice existed keep it, so their start does not change.
- **optimized**: the garbage collector G1 tuned for a Minecraft server, whose
  many short-lived objects fill the young generation: a larger young
  generation, objects promoted after one survival, collections started early
  and short pauses aimed at. These are the settings the community uses for
  Paper and Vanilla (known as Aikar's flags), with two changes:

  - only options that exist from Java 8 to Java 25 are used: an option a
    newer Java removed would stop the server from starting;
  - the region size and the young generation follow the maximum memory
    instead of being fixed, and ``AlwaysPreTouch`` is left out: it would
    reserve the whole minimum memory at start for little gain.

A server needs far more memory to start than to run. By default, G1 keeps up to
70 % of its heap empty: an idle server held its whole maximum for ever. The two
``HeapFreeRatio`` options make it give the rest back, never below the minimum
memory. Before Java 12, G1 only does so after a full collection.

G1 is the default collector since Java 9 but must be asked for on Java 8.
"""

from minecontrol.db.models import JvmProfile

LARGE_HEAP_MB = 12 * 1024  # above: more room for the young generation
MEDIUM_HEAP_MB = 4 * 1024  # below: G1 picks the region size itself

_COMMON = (
    "-XX:+UseG1GC",
    "-XX:+ParallelRefProcEnabled",
    "-XX:MaxGCPauseMillis=200",
    "-XX:+UnlockExperimentalVMOptions",
    "-XX:+DisableExplicitGC",
    "-XX:G1HeapWastePercent=5",
    "-XX:G1MixedGCCountTarget=4",
    "-XX:G1MixedGCLiveThresholdPercent=90",
    "-XX:SurvivorRatio=32",
    "-XX:+PerfDisableSharedMem",
    "-XX:MaxTenuringThreshold=1",
    "-XX:MinHeapFreeRatio=10",
    "-XX:MaxHeapFreeRatio=30",
)


def jvm_options(profile: JvmProfile, memory_max_mb: int) -> tuple[str, ...]:
    """Options added after the memory ones; none for the standard profile."""
    if profile is JvmProfile.STANDARD:
        return ()
    large = memory_max_mb >= LARGE_HEAP_MB
    sized: tuple[str, ...]
    if large:
        sized = (
            "-XX:G1NewSizePercent=40",
            "-XX:G1MaxNewSizePercent=50",
            "-XX:G1HeapRegionSize=16M",
            "-XX:G1ReservePercent=15",
            "-XX:InitiatingHeapOccupancyPercent=20",
        )
    else:
        sized = (
            "-XX:G1NewSizePercent=30",
            "-XX:G1MaxNewSizePercent=40",
            *(("-XX:G1HeapRegionSize=8M",) if memory_max_mb >= MEDIUM_HEAP_MB else ()),
            "-XX:G1ReservePercent=20",
            "-XX:InitiatingHeapOccupancyPercent=15",
        )
    return (*_COMMON, *sized)
