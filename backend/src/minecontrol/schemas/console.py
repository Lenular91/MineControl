from datetime import datetime

from pydantic import BaseModel, Field

from minecontrol.db.models import MAX_COMMAND_LENGTH, ConsoleCommand
from minecontrol.schemas.servers import ServerResponse

# Room for a leading slash and spaces, removed before the real length check.
_RAW_COMMAND_LENGTH = MAX_COMMAND_LENGTH + 16


class ConsoleCommandRequest(BaseModel):
    command: str = Field(
        min_length=1,
        max_length=_RAW_COMMAND_LENGTH,
        description="One Minecraft console command, on one line (a leading / is removed). "
        "'stop' is handled as a graceful stop by MineControl.",
        examples=["say Bonjour", "time set day"],
    )


class ConsoleCommandResponse(BaseModel):
    id: int
    command: str
    sent_at: datetime

    @classmethod
    def build(cls, entry: ConsoleCommand) -> "ConsoleCommandResponse":
        return cls(id=entry.id, command=entry.command, sent_at=entry.sent_at)


class ConsoleCommandResult(BaseModel):
    command: ConsoleCommandResponse
    stopping: bool = Field(description="The command was 'stop': the server is stopping")
    server: ServerResponse


class ConsoleHistoryResponse(BaseModel):
    items: list[ConsoleCommandResponse] = Field(description="Oldest first, at most 200")
