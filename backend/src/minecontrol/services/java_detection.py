"""Detection of Java runtimes already installed on the machine.

Informational: servers run on MineControl's own runtimes (ADR 0008), and on a Java
of the Linux packages only once the user has asked for it (ADR 0066).
Nothing found here is ever executed; the version is read from the ``release``
file every JDK/JRE since Java 8 ships in its home directory.
"""

import logging
import os
import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from minecontrol.core.system import JAVA_FILE, SYSTEM_JAVA_DIR

logger = logging.getLogger(__name__)

MAX_RELEASE_FILE_BYTES = 64 * 1024
_RELEASE_LINE = re.compile(r'^([A-Z_]+)="?(.*?)"?\s*$')
# "1.8.0_513" -> 8 ; "17.0.13" -> 17 ; "25" -> 25 ; "21-ea" -> 21
_VERSION = re.compile(r"^(?:1\.(?P<legacy>\d+)|(?P<major>\d+))(?:[._+-].*)?$")

# Vendor folders installers use under Program Files.
VENDOR_FOLDERS = (
    "Java",
    "Eclipse Adoptium",
    "Eclipse Foundation",
    "AdoptOpenJDK",
    "Microsoft",
    "Zulu",
    "BellSoft",
    "Amazon Corretto",
)
# Registry roots (under HKLM\SOFTWARE and HKCU\SOFTWARE) where installers record their homes.
REGISTRY_ROOTS = (
    r"JavaSoft",
    r"Eclipse Adoptium",
    r"Eclipse Foundation",
    r"AdoptOpenJDK",
    r"Microsoft\JDK",
    r"Azul Systems\Zulu",
    r"BellSoft\Liberica",
)
REGISTRY_VALUES = frozenset({"javahome", "path"})


class DetectionSource(StrEnum):
    JAVA_HOME = "java_home"
    PATH = "path"
    REGISTRY = "registry"
    PROGRAM_FILES = "program_files"
    SYSTEM_PACKAGES = "system_packages"  # /usr/lib/jvm


@dataclass(frozen=True, slots=True)
class DetectedJava:
    home: Path
    version: str  # as written in the release file, e.g. "1.8.0_513"
    major: int
    vendor: str | None
    architecture: str | None  # e.g. "amd64", "x86", "aarch64"
    sources: frozenset[DetectionSource] = field(default_factory=frozenset)


def java_major(version: str) -> int | None:
    match = _VERSION.match(version.strip())
    if match is None:
        return None
    return int(match.group("legacy") or match.group("major"))


def parse_release(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in text.splitlines():
        match = _RELEASE_LINE.match(line.strip())
        if match:
            values[match.group(1)] = match.group(2)
    return values


def read_java_home(home: Path) -> tuple[str, int, str | None, str | None] | None:
    """(version, major, vendor, architecture) if ``home`` is a Java home."""
    release = home / "release"
    try:
        if not (home / "bin" / JAVA_FILE).is_file() or not release.is_file():
            return None
        if release.stat().st_size > MAX_RELEASE_FILE_BYTES:
            return None
        values = parse_release(release.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return None
    version = values.get("JAVA_VERSION")
    major = java_major(version) if version else None
    if version is None or major is None:
        return None
    return version, major, values.get("IMPLEMENTOR"), values.get("OS_ARCH")


def registry_homes() -> list[Path]:
    """Java homes recorded in the registry (machine and user, 64- and 32-bit views)."""
    try:
        import winreg
    except ImportError:
        return []

    homes: list[Path] = []

    def walk(key: "winreg.HKEYType", depth: int) -> None:
        index = 0
        while True:
            try:
                name, value, kind = winreg.EnumValue(key, index)
            except OSError:
                break
            if name.lower() in REGISTRY_VALUES and kind in (winreg.REG_SZ, winreg.REG_EXPAND_SZ):
                homes.append(Path(os.path.expandvars(str(value))))
            index += 1
        if depth == 0:
            return
        index = 0
        while True:
            try:
                child = winreg.EnumKey(key, index)
            except OSError:
                break
            try:
                with winreg.OpenKey(key, child) as sub:
                    walk(sub, depth - 1)
            except OSError:
                pass
            index += 1

    # Machine-wide installs (both registry views), then per-user installs.
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            for root in REGISTRY_ROOTS:
                try:
                    with winreg.OpenKey(
                        hive, rf"SOFTWARE\{root}", 0, winreg.KEY_READ | view
                    ) as key:
                        walk(key, depth=4)
                except OSError:
                    continue
    return homes


def system_java_homes(directory: Path | None) -> list[Path]:
    """Folders of ``directory`` (/usr/lib/jvm); its links lead to one another."""
    if directory is None:
        return []
    try:
        root = directory.resolve()
        homes = {child.resolve() for child in root.iterdir() if child.is_dir()}
    except OSError:
        return []
    return sorted(home for home in homes if home.parent == root)


class JavaDetector:
    def __init__(
        self,
        *,
        environ: Mapping[str, str] | None = None,
        registry: Callable[[], Iterable[Path]] = registry_homes,
        excluded: Iterable[Path] = (),
        system_directory: Path | None = SYSTEM_JAVA_DIR,
    ) -> None:
        self.environ = os.environ if environ is None else environ
        self.registry = registry
        self.system_directory = system_directory
        self.excluded = [path.resolve() for path in excluded]

    def _candidates(self) -> Iterable[tuple[Path, DetectionSource]]:
        if java_home := self.environ.get("JAVA_HOME"):
            yield Path(java_home), DetectionSource.JAVA_HOME
        for entry in self.environ.get("PATH", "").split(os.pathsep):
            directory = Path(entry.strip('"')) if entry.strip() else None
            if directory and directory.name.lower() == "bin":
                yield directory.parent, DetectionSource.PATH
        for home in self.registry():
            yield home, DetectionSource.REGISTRY
        bases = [
            self.environ.get(name) for name in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)")
        ]
        if local := self.environ.get("LOCALAPPDATA"):
            bases.append(str(Path(local) / "Programs"))  # per-user installs
        for base in bases:
            if base:
                for vendor in VENDOR_FOLDERS:
                    try:
                        children = [
                            child for child in (Path(base) / vendor).iterdir() if child.is_dir()
                        ]
                    except OSError:
                        continue
                    for child in children:
                        yield child, DetectionSource.PROGRAM_FILES
        for home in system_java_homes(self.system_directory):
            yield home, DetectionSource.SYSTEM_PACKAGES

    def detect(self) -> list[DetectedJava]:
        found: dict[Path, tuple[tuple[str, int, str | None, str | None], set[DetectionSource]]] = {}
        for home, source in self._candidates():
            try:
                resolved = home.resolve()
            except OSError:
                continue
            if any(resolved.is_relative_to(excluded) for excluded in self.excluded):
                continue
            if resolved in found:
                found[resolved][1].add(source)
                continue
            info = read_java_home(resolved)
            if info is not None:
                found[resolved] = (info, {source})

        detected = [
            DetectedJava(
                home=home,
                version=version,
                major=major,
                vendor=vendor,
                architecture=architecture,
                sources=frozenset(sources),
            )
            for home, ((version, major, vendor, architecture), sources) in found.items()
        ]
        return sorted(detected, key=lambda java: (-java.major, str(java.home).lower()))
