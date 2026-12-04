"""Host machine information, measured with psutil (never simulated)."""

import logging
import platform
import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import psutil

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class OperatingSystemInfo:
    name: str
    release: str
    version: str
    machine: str


@dataclass(frozen=True, slots=True)
class CpuInfo:
    logical_cores: int
    physical_cores: int | None
    usage_percent: float


@dataclass(frozen=True, slots=True)
class MemoryInfo:
    total_bytes: int
    available_bytes: int
    used_bytes: int
    usage_percent: float


@dataclass(frozen=True, slots=True)
class DiskInfo:
    path: str
    total_bytes: int
    used_bytes: int
    free_bytes: int
    usage_percent: float


@dataclass(frozen=True, slots=True)
class SystemSnapshot:
    os: OperatingSystemInfo
    cpu: CpuInfo
    memory: MemoryInfo
    data_disk: DiskInfo | None
    python_version: str
    collected_at: datetime


class SystemInfoService:
    """Collects a snapshot of the machine running MineControl.

    CPU usage is the busy share of CPU time since the previous snapshot (or
    since startup), measured without blocking. ``psutil.cpu_percent()`` is not
    used: it keeps one reference per thread, and routes run in a thread pool.
    """

    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir
        self._cpu_lock = threading.Lock()
        self._last_cpu_times = psutil.cpu_times()

    def snapshot(self) -> SystemSnapshot:
        memory = psutil.virtual_memory()
        return SystemSnapshot(
            os=OperatingSystemInfo(
                name=platform.system(),
                release=platform.release(),
                version=platform.version(),
                machine=platform.machine(),
            ),
            cpu=CpuInfo(
                logical_cores=psutil.cpu_count(logical=True) or 1,
                physical_cores=psutil.cpu_count(logical=False),
                usage_percent=self._cpu_usage_percent(),
            ),
            memory=MemoryInfo(
                total_bytes=memory.total,
                available_bytes=memory.available,
                used_bytes=memory.used,
                usage_percent=memory.percent,
            ),
            data_disk=self._data_disk(),
            python_version=platform.python_version(),
            collected_at=datetime.now(UTC),
        )

    def _cpu_usage_percent(self) -> float:
        with self._cpu_lock:
            previous, current = self._last_cpu_times, psutil.cpu_times()
            self._last_cpu_times = current
        elapsed = sum(current) - sum(previous)
        if elapsed <= 0:
            return 0.0
        busy = elapsed - (current.idle - previous.idle)
        return round(min(max(busy / elapsed * 100, 0.0), 100.0), 1)

    def _data_disk(self) -> DiskInfo | None:
        try:
            usage = psutil.disk_usage(str(self._data_dir))
        except OSError:
            # e.g. removable or network-mapped drive unplugged: report, do not fail.
            logger.warning("Cannot read disk usage of %s", self._data_dir, exc_info=True)
            return None
        return DiskInfo(
            path=str(self._data_dir),
            total_bytes=usage.total,
            used_bytes=usage.used,
            free_bytes=usage.free,
            usage_percent=usage.percent,
        )
