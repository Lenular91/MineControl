from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class _FromService(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class OperatingSystemInfo(_FromService):
    name: str = Field(examples=["Windows"])
    release: str = Field(examples=["11"])
    version: str = Field(examples=["10.0.26100"])
    machine: str = Field(examples=["AMD64"])


class CpuInfo(_FromService):
    logical_cores: int = Field(ge=1)
    physical_cores: int | None = Field(ge=1, description="null when Windows does not report it")
    usage_percent: float = Field(ge=0, le=100, description="Since the previous measurement")


class MemoryInfo(_FromService):
    total_bytes: int = Field(ge=0)
    available_bytes: int = Field(ge=0)
    used_bytes: int = Field(ge=0)
    usage_percent: float = Field(ge=0, le=100)


class DiskInfo(_FromService):
    path: str = Field(description="MineControl data directory measured")
    total_bytes: int = Field(ge=0)
    used_bytes: int = Field(ge=0)
    free_bytes: int = Field(ge=0)
    usage_percent: float = Field(ge=0, le=100)


class SystemResponse(_FromService):
    os: OperatingSystemInfo
    cpu: CpuInfo
    memory: MemoryInfo
    data_disk: DiskInfo | None = Field(description="null when the data drive cannot be read")
    python_version: str
    collected_at: datetime
