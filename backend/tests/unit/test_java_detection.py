import os
from pathlib import Path

import pytest

from minecontrol.core.system import JAVA_FILE
from minecontrol.services.java_detection import (
    DetectionSource,
    JavaDetector,
    java_major,
    parse_release,
    registry_homes,
)

ORACLE_8 = 'JAVA_VERSION="1.8.0_513"\nJAVA_RUNTIME_VERSION="1.8.0_513-b04"\nOS_ARCH="amd64"\n'
TEMURIN_21 = 'IMPLEMENTOR="Eclipse Adoptium"\nJAVA_VERSION="21.0.13"\nOS_ARCH="x86_64"\n'


DEBIAN_25 = 'IMPLEMENTOR="Debian"\nJAVA_VERSION="25.0.5.1"\nOS_ARCH="x86_64"\n'


def _home(root: Path, name: str, release: str | None, *, java: bool = True) -> Path:
    home = root / name
    (home / "bin").mkdir(parents=True)
    if java:
        (home / "bin" / JAVA_FILE).write_bytes(b"MZ")
    if release is not None:
        (home / "release").write_text(release, encoding="utf-8")
    return home


def _detector(
    environ: dict[str, str], registry: list[Path] | None = None, **kwargs: object
) -> JavaDetector:
    kwargs.setdefault("system_directory", None)  # not the one of the machine running the tests
    return JavaDetector(environ=environ, registry=lambda: registry or [], **kwargs)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("version", "major"),
    [("1.8.0_513", 8), ("1.7.0", 7), ("17.0.13", 17), ("21", 21), ("25.0.5.1", 25), ("26-ea", 26)],
)
def test_java_major(version: str, major: int) -> None:
    assert java_major(version) == major


@pytest.mark.parametrize("version", ["", "abc", "x1.8"])
def test_java_major_invalid(version: str) -> None:
    assert java_major(version) is None


def test_parse_release() -> None:
    values = parse_release(TEMURIN_21 + 'MODULES="java.base java.logging"\n# comment\n')

    assert values["IMPLEMENTOR"] == "Eclipse Adoptium"
    assert values["JAVA_VERSION"] == "21.0.13"
    assert values["MODULES"] == "java.base java.logging"


def test_detects_from_every_source(tmp_path: Path) -> None:
    program_files = tmp_path / "Program Files"
    oracle = _home(program_files / "Java", "jre1.8.0_513", ORACLE_8)
    temurin = _home(program_files / "Eclipse Adoptium", "jdk-21.0.13-hotspot", TEMURIN_21)
    from_registry = _home(tmp_path / "custom", "jdk17", 'JAVA_VERSION="17.0.13"\n')

    detected = _detector(
        {
            "JAVA_HOME": str(temurin),
            "PATH": os.pathsep.join([str(oracle / "bin"), str(tmp_path / "elsewhere"), ""]),
            "ProgramFiles": str(program_files),
        },
        registry=[from_registry],
    ).detect()

    assert [(java.major, java.home) for java in detected] == [
        (21, temurin.resolve()),
        (17, from_registry.resolve()),
        (8, oracle.resolve()),
    ]
    assert detected[0].vendor == "Eclipse Adoptium"
    assert detected[0].architecture == "x86_64"
    assert detected[0].sources == {DetectionSource.JAVA_HOME, DetectionSource.PROGRAM_FILES}
    assert detected[2].sources == {DetectionSource.PATH, DetectionSource.PROGRAM_FILES}
    assert detected[2].version == "1.8.0_513"
    assert detected[2].vendor is None


def test_ignores_folders_that_are_not_java_homes(tmp_path: Path) -> None:
    program_files = tmp_path / "Program Files"
    _home(program_files / "Java", "no-release", None)
    _home(program_files / "Java", "no-java-exe", ORACLE_8, java=False)
    _home(program_files / "Java", "garbage-version", 'JAVA_VERSION="banana"\n')
    huge = _home(program_files / "Java", "huge-release", None)
    (huge / "release").write_bytes(b"A" * (65 * 1024))
    # Oracle's java8path shim: a bin-less folder holding java.exe
    shim = tmp_path / "Common Files" / "Oracle" / "Java" / "java8path"
    shim.mkdir(parents=True)
    (shim / JAVA_FILE).write_bytes(b"MZ")

    detected = _detector(
        {
            "ProgramFiles": str(program_files),
            "PATH": str(shim),
            "JAVA_HOME": str(tmp_path / "missing"),
        },
        registry=[tmp_path / "missing-too"],
    ).detect()

    assert detected == []


def test_minecontrol_runtimes_are_excluded(tmp_path: Path) -> None:
    runtimes = tmp_path / "MineControl" / "runtimes"
    managed = _home(runtimes, "temurin-21", TEMURIN_21)

    detected = _detector({"JAVA_HOME": str(managed)}, excluded=[runtimes]).detect()

    assert detected == []


def test_nothing_installed(tmp_path: Path) -> None:
    assert _detector({}).detect() == []


@pytest.mark.skipif(os.name != "nt", reason="Windows registry")
def test_registry_lookup_does_not_fail() -> None:
    homes = registry_homes()

    assert all(isinstance(home, Path) for home in homes)


def test_java_of_the_linux_packages(tmp_path: Path) -> None:
    home = _home(tmp_path / "jvm", "java-25-openjdk-amd64", DEBIAN_25)
    (tmp_path / "jvm" / "openjdk-25").mkdir()  # sources, notes: not a Java

    detected = _detector({}, system_directory=tmp_path / "jvm").detect()

    assert [(java.home, java.major, java.vendor, java.sources) for java in detected] == [
        (home.resolve(), 25, "Debian", frozenset({DetectionSource.SYSTEM_PACKAGES}))
    ]


def test_per_user_installs(tmp_path: Path) -> None:
    local = tmp_path / "AppData" / "Local"
    home = _home(local / "Programs" / "Eclipse Adoptium", "jdk-21.0.11.10-hotspot", TEMURIN_21)

    detected = _detector({"LOCALAPPDATA": str(local)}).detect()

    assert [(java.home, java.sources) for java in detected] == [
        (home.resolve(), frozenset({DetectionSource.PROGRAM_FILES}))
    ]
