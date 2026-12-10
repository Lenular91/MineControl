from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from minecontrol.db.models import ServerSoftware
from minecontrol.services.catalog import Channel
from minecontrol.services.paper import PaperSupport


class SourceStatus(BaseModel):
    """Freshness of one external source."""

    available: bool = Field(
        description="false: the source could not be reached and nothing is cached"
    )
    fetched_at: datetime | None
    stale: bool = Field(description="The source was unreachable: data from the last cached copy")


class CatalogVersion(BaseModel):
    id: str = Field(examples=["26.3"])
    channel: Channel
    released_at: datetime
    historical: bool = Field(description="Released before 1.8")
    log4shell: bool = Field(description="Ships a Log4j vulnerable to Log4Shell")
    paper: bool | None = Field(description="Paper available; null when Paper could not be reached")
    fabric: bool | None = Field(
        description="Fabric available; null when Fabric could not be reached"
    )
    neoforge: bool | None = Field(
        description="NeoForge covers it (stable or beta); null when NeoForge could not be reached"
    )
    forge: bool | None = Field(
        description="Forge can be installed for it (1.13 on, recommended or not); "
        "null when Forge could not be reached"
    )


class CatalogResponse(BaseModel):
    versions: list[CatalogVersion] = Field(description="Newest first")
    total: int = Field(ge=0, description="Versions with a server, before filtering")
    latest_release: str | None
    latest_snapshot: str | None
    mojang: SourceStatus
    paper: SourceStatus
    fabric: SourceStatus
    neoforge: SourceStatus
    forge: SourceStatus


class VanillaServer(BaseModel):
    available: bool = Field(description="Mojang publishes a server for this version")
    sha1: str | None
    size: int | None


class PaperBuildInfo(BaseModel):
    number: int
    published_at: datetime
    sha256: str
    size: int


class PaperAvailability(StrEnum):
    AVAILABLE = "available"  # a stable build exists
    EXPERIMENTAL_ONLY = "experimental_only"  # alpha / beta builds only: not installable
    UNAVAILABLE = "unavailable"  # Paper does not cover this version
    UNKNOWN = "unknown"  # Paper could not be reached


class PaperServer(BaseModel):
    availability: PaperAvailability
    support: PaperSupport | None
    java_minimum: int | None
    build: PaperBuildInfo | None = Field(description="Latest stable build")
    experimental_builds: int = Field(ge=0)


class FabricAvailability(StrEnum):
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"  # Fabric does not cover this version
    UNKNOWN = "unknown"  # Fabric could not be reached


class FabricServerInfo(BaseModel):
    availability: FabricAvailability
    loader_version: str | None = Field(description="Latest stable loader, installed with it")
    libraries: int = Field(ge=0, description="Libraries downloaded with the Vanilla server")


class NeoForgeAvailability(StrEnum):
    AVAILABLE = "available"  # a stable build exists
    BETA_ONLY = "beta_only"  # betas only: not installable
    UNAVAILABLE = "unavailable"  # NeoForge does not cover this version
    UNKNOWN = "unknown"  # NeoForge could not be reached


class NeoForgeServerInfo(BaseModel):
    availability: NeoForgeAvailability
    version: str | None = Field(description="Latest stable build, the one installed")
    latest_beta: str | None = Field(description="Latest beta, when newer than the stable build")
    builds: int = Field(ge=0, description="Builds published for this Minecraft version")


class ForgeAvailability(StrEnum):
    AVAILABLE = "available"  # a recommended build exists
    LATEST_ONLY = "latest_only"  # no recommended build yet: not installable
    NOT_SUPPORTED = "not_supported"  # Forge covers it, MineControl not (before 1.13)
    UNAVAILABLE = "unavailable"  # Forge does not cover this version
    UNKNOWN = "unknown"  # Forge could not be reached


class ForgeServerInfo(BaseModel):
    availability: ForgeAvailability
    version: str | None = Field(description="Recommended build, the one installed")
    latest: str | None = Field(description="Latest build, when it differs from the recommended")


class JavaRequirement(BaseModel):
    """The Java a server of this version would run on (MineControl's own runtimes only)."""

    required: int = Field(description="Minimum Java major version", examples=[21])
    recommended: int | None = Field(
        description="Temurin LTS MineControl uses; null if none is recent enough"
    )
    runtime_id: str | None = Field(description="Installed runtime to use; null: not installed")


class VersionWarning(StrEnum):
    LOG4SHELL = "log4shell"
    HISTORICAL = "historical"
    SNAPSHOT = "snapshot"


class CatalogVersionDetail(BaseModel):
    version: CatalogVersion
    java_major: int = Field(description="Java version required by Mojang's server", examples=[25])
    vanilla: VanillaServer
    paper: PaperServer
    fabric: FabricServerInfo
    neoforge: NeoForgeServerInfo
    forge: ForgeServerInfo
    java: JavaRequirement = Field(description="For a Vanilla, Fabric, NeoForge or Forge server")
    paper_java: JavaRequirement | None = Field(
        description="For a Paper server, when Paper is available"
    )
    warnings: list[VersionWarning]


class PerformanceModInfo(BaseModel):
    project_id: str = Field(description="On Modrinth")
    name: str
    available: bool = Field(description="Has a version for this loader and game version")


class PerformanceAvailability(BaseModel):
    """The performance mods an optimized server would get (ADR 0038)."""

    loader: ServerSoftware | None = Field(
        description="Whose mods: fabric for Vanilla when Fabric covers the version; "
        "null: nothing to optimize with"
    )
    mods: list[PerformanceModInfo]
    reachable: bool = Field(description="false: Modrinth could not be asked, checked at install")
