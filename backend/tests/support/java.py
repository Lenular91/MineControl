"""A Java installation that is not one."""

import json
from pathlib import Path

from minecontrol.core.system import JAVA_FILE
from minecontrol.services.java_runtimes import METADATA_FILE


def install_fake_runtime(
    runtimes: Path, runtime_id: str, major: int, installed_at: str = "2026-12-01T00:00:00+00:00"
) -> None:
    """A runtime folder as RuntimeStore.install leaves it (without a real JVM)."""
    home = runtimes / runtime_id
    (home / "bin").mkdir(parents=True)
    (home / "bin" / JAVA_FILE).write_bytes(b"MZ")
    version = "1.8.0_514" if major == 8 else f"{major}.0.1"
    (home / "release").write_text(f'JAVA_VERSION="{version}"\n', encoding="utf-8")
    (home / METADATA_FILE).write_text(
        json.dumps(
            {
                "major": major,
                "version": version,
                "release_name": runtime_id,
                "architecture": "x64",
                "sha256": "0" * 64,
                "installed_at": installed_at,
            }
        ),
        encoding="utf-8",
    )
