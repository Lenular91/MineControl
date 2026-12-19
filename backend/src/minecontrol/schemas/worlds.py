"""Per-server world management contracts."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

WorldName = Annotated[str, Field(min_length=1, max_length=80)]


class DuplicateWorldRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: WorldName
    name: WorldName


class SelectWorldRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: WorldName
    expected_current: WorldName


class WorldCreated(BaseModel):
    name: str
    ignored_files: int
