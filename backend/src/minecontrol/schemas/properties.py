from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from minecontrol.services.lifecycle import ServerStatus
from minecontrol.services.property_editor import (
    MAX_CHANGES,
    MAX_VALUE_LENGTH,
    PropertiesView,
    PropertyCategory,
    PropertyEntry,
    PropertyKind,
    PropertyLock,
)

PropertyKey = Annotated[str, StringConstraints(min_length=1, max_length=100)]
PropertyValue = Annotated[str, StringConstraints(max_length=MAX_VALUE_LENGTH)]


class PropertyResponse(BaseModel):
    key: str
    value: str | None = Field(description="null for a secret (rcon.password)")
    has_value: bool = Field(description="The value is not empty (the only hint for a secret)")
    kind: PropertyKind = Field(description="text for keys MineControl does not know")
    category: PropertyCategory | None = Field(description="null for keys MineControl does not know")
    minimum: int | None
    maximum: int | None
    lock: PropertyLock | None = Field(
        description="managed: set by MineControl from the server's configuration; "
        "unsupported_key: a key name MineControl does not write; null: editable"
    )

    @classmethod
    def build(cls, entry: PropertyEntry) -> "PropertyResponse":
        spec = entry.spec
        return cls(
            key=entry.key,
            value=entry.value,
            has_value=entry.has_value,
            kind=spec.kind if spec else PropertyKind.TEXT,
            category=spec.category if spec else None,
            minimum=spec.minimum if spec else None,
            maximum=spec.maximum if spec else None,
            lock=entry.lock,
        )


class ServerPropertiesResponse(BaseModel):
    server_id: str
    status: ServerStatus = Field(description="Changes apply at the next start unless stopped")
    exists: bool = Field(description="server.properties exists")
    generated: bool = Field(
        description="Minecraft has written its own keys: false until the first start"
    )
    items: list[PropertyResponse] = Field(description="In file order")

    @classmethod
    def build(
        cls, server_id: str, status: ServerStatus, view: PropertiesView
    ) -> "ServerPropertiesResponse":
        return cls(
            server_id=server_id,
            status=status,
            exists=view.exists,
            generated=view.generated,
            items=[PropertyResponse.build(entry) for entry in view.entries],
        )


class ServerPropertiesRequest(BaseModel):
    changes: dict[PropertyKey, PropertyValue] = Field(
        default_factory=dict,
        max_length=MAX_CHANGES,
        description="Keys to set (added if missing); values as written in the file",
        examples=[{"pvp": "false", "view-distance": "12"}],
    )
    remove: list[PropertyKey] = Field(
        default_factory=list, max_length=MAX_CHANGES, description="Keys to delete"
    )
