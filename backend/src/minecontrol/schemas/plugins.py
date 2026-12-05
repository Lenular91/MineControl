from datetime import datetime

from pydantic import BaseModel, Field

from minecontrol.services.lifecycle import ServerStatus
from minecontrol.services.plugins import PluginInfo, PluginProblem, PluginsView


class PluginResponse(BaseModel):
    file_name: str = Field(description="In plugins/; ends with .jar, or .jar.disabled")
    enabled: bool
    size: int
    modified: datetime
    name: str | None = Field(description="From plugin.yml or paper-plugin.yml")
    version: str | None
    description: str | None
    authors: list[str]
    website: str | None
    api_version: str | None
    paper_plugin: bool = Field(description="Described by paper-plugin.yml")
    depend: list[str] = Field(description="Required plugins")
    soft_depend: list[str]
    problem: PluginProblem | None = Field(
        description="invalid_jar, no_descriptor (a library?) or invalid_descriptor"
    )
    missing_dependencies: list[str] = Field(description="Required, and not enabled")
    duplicate: bool = Field(description="Another enabled jar has the same plugin name")

    @classmethod
    def build(cls, plugin: PluginInfo) -> "PluginResponse":
        return cls(
            file_name=plugin.file_name,
            enabled=plugin.enabled,
            size=plugin.size,
            modified=plugin.modified,
            name=plugin.name,
            version=plugin.version,
            description=plugin.description,
            authors=plugin.authors,
            website=plugin.website,
            api_version=plugin.api_version,
            paper_plugin=plugin.paper_plugin,
            depend=plugin.depend,
            soft_depend=plugin.soft_depend,
            problem=plugin.problem,
            missing_dependencies=plugin.missing_dependencies,
            duplicate=plugin.duplicate,
        )


class ServerPluginsResponse(BaseModel):
    server_id: str
    supported: bool = Field(description="Paper server; Vanilla has no plugins")
    status: ServerStatus = Field(description="Changes apply at the next start")
    items: list[PluginResponse] = Field(description="By file name")

    @classmethod
    def build(
        cls, server_id: str, status: ServerStatus, view: PluginsView
    ) -> "ServerPluginsResponse":
        return cls(
            server_id=server_id,
            supported=view.supported,
            status=status,
            items=[PluginResponse.build(plugin) for plugin in view.plugins],
        )


class PluginStateRequest(BaseModel):
    file_name: str = Field(min_length=1, max_length=255)
    enabled: bool
