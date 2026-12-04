"""Log4Shell (CVE-2021-44228) protections for affected Vanilla servers.

Mojang's recommendations, applied by release date (the catalogue already
flags affected versions, released after 1.6.4 and before 1.18.1):

- 1.7 to 1.11.2: start with ``-Dlog4j.configurationFile=log4j2_17-111.xml``;
- 1.12 to 1.16.5: same with ``log4j2_112-116.xml``. Snapshots before 1.17
  get it too: the file works with any Log4j 2.7+;
- 1.17 and 1.18: ``-Dlog4j2.formatMsgNoLookups=true``.

The XML files are Mojang's, downloaded from launcher.mojang.com and checked
against the SHA-1 in their address. Paper builds carry their own fix.
"""

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx2

from minecontrol.db.models import ServerSoftware
from minecontrol.services.catalog import VersionSummary
from minecontrol.services.downloads import ExpectedFile, download_verified, rename_with_retry

LAST_17_111 = datetime(2016, 12, 21, 9, 29, 12, tzinfo=UTC)  # 1.11.2
FIRST_117 = datetime(2021, 6, 8, 11, 0, 40, tzinfo=UTC)  # 1.17
NO_LOOKUPS = "-Dlog4j2.formatMsgNoLookups=true"
HOSTS = frozenset({"launcher.mojang.com"})

CONFIG_17_111 = ExpectedFile(
    "https://launcher.mojang.com/v1/objects/dd2b723346a8dcd48e7f4d245f6bf09e98db9696/log4j2_17-111.xml",
    1215,
    "sha1",
    "dd2b723346a8dcd48e7f4d245f6bf09e98db9696",
)
CONFIG_112_116 = ExpectedFile(
    "https://launcher.mojang.com/v1/objects/02937d122c86ce73319ef9975b58896fc1b491d1/log4j2_112-116.xml",
    1131,
    "sha1",
    "02937d122c86ce73319ef9975b58896fc1b491d1",
)


@dataclass(frozen=True, slots=True)
class Mitigation:
    jvm_args: tuple[str, ...]
    config: ExpectedFile | None = None  # file to put in the server folder

    @property
    def config_name(self) -> str | None:
        return self.config.url.rsplit("/", 1)[-1] if self.config else None


def mitigation_for(software: ServerSoftware, version: VersionSummary) -> Mitigation | None:
    if software is not ServerSoftware.VANILLA or not version.log4shell:
        return None
    if version.released_at >= FIRST_117:
        return Mitigation((NO_LOOKUPS,))
    config = CONFIG_17_111 if version.released_at <= LAST_17_111 else CONFIG_112_116
    name = config.url.rsplit("/", 1)[-1]
    return Mitigation((f"-Dlog4j.configurationFile={name}",), config)


def ensure_config(client: httpx2.Client, mitigation: Mitigation, directory: Path) -> None:
    """Put Mojang's configuration file in the server folder (verified), if needed."""
    if mitigation.config is None or mitigation.config_name is None:
        return
    target = directory / mitigation.config_name
    if target.is_file():
        current = hashlib.sha1(target.read_bytes(), usedforsecurity=False).hexdigest()
        if current == mitigation.config.digest:
            return
    part = directory / f".{mitigation.config_name}.part"
    try:
        download_verified(client, mitigation.config, part, HOSTS)
        rename_with_retry(part, target, replace=True)
    finally:
        part.unlink(missing_ok=True)
