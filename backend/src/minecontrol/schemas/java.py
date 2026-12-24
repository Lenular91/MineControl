from datetime import datetime

from pydantic import BaseModel, Field

from minecontrol.services.java_detection import DetectionSource
from minecontrol.services.java_runtimes import InstallPhase


class ManagedRuntimeResponse(BaseModel):
    """A Java runtime servers use: installed by MineControl, or chosen from the system."""

    id: str = Field(examples=["temurin-jdk-21.0.13.1_2-x64"])
    major: int
    version: str = Field(examples=["21.0.13.1+2-LTS"])
    architecture: str
    path: str
    installed_at: datetime
    system: bool = Field(description="Java of the Linux packages, updated by the system")


class DetectedJavaResponse(BaseModel):
    """A Java found on the machine: never used unless the user chooses a usable one."""

    path: str
    version: str = Field(examples=["1.8.0_513"])
    major: int
    vendor: str | None
    architecture: str | None
    sources: list[DetectionSource]
    usable: bool = Field(description="Installed by the Linux packages: servers may use it")


class AvailableJava(BaseModel):
    """Latest Temurin JRE published for an LTS version."""

    major: int
    version: str | None = Field(
        description="null: not published for this machine, or Adoptium unreachable"
    )
    size: int | None
    installed: bool = Field(description="A MineControl runtime of this major version is installed")


class InstallJobResponse(BaseModel):
    id: str
    major: int
    phase: InstallPhase
    downloaded_bytes: int
    total_bytes: int
    runtime_id: str | None
    error_code: str | None
    error_message: str | None
    created_at: datetime


class JavaOverview(BaseModel):
    runtimes: list[ManagedRuntimeResponse]
    available: list[AvailableJava] = Field(
        description="Temurin LTS versions MineControl can install"
    )
    adoptium_available: bool = Field(description="false: Adoptium unreachable and nothing cached")
    detected: list[DetectedJavaResponse]
    installs: list[InstallJobResponse] = Field(description="Recent installations, newest first")


class InstallRequest(BaseModel):
    major: int = Field(ge=8, le=99, examples=[21])


class SystemJavaRequest(BaseModel):
    """The version alone: MineControl finds the folder itself."""

    major: int = Field(ge=8, le=99, examples=[25])
