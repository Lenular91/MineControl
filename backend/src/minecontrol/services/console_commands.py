"""Commands typed in a server's console, and their history.

A command is Minecraft text written on the server's standard input, never
run by Windows. It must fit on one line, without control characters (a line
break would let one request send several commands).

``stop`` (and its aliases) is not sent as is: it becomes a normal MineControl
stop, so the server shows as stopping and a forced stop can be offered if it
hangs (validated choice, ADR 0015).

The history keeps the last ``HISTORY_LIMIT`` commands of each server; it is
deleted with the server.
"""

import re

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from minecontrol.db.models import MAX_COMMAND_LENGTH, ConsoleCommand
from minecontrol.services.errors import RuleViolationError

HISTORY_LIMIT = 200
STOP_COMMANDS = frozenset({"stop", "minecraft:stop", "end"})
_CONTROL = re.compile(r"[\x00-\x1f\x7f\u2028\u2029]")


def normalize(command: str) -> str:
    """The command as sent: trimmed, without a leading slash; or RuleViolationError."""
    text = command.strip()
    if text.startswith("/"):
        text = text[1:].lstrip()  # the console takes commands without the slash
    if not text:
        raise RuleViolationError("invalid_command", "Type a command.")
    if len(text) > MAX_COMMAND_LENGTH:
        raise RuleViolationError(
            "invalid_command", f"A command is at most {MAX_COMMAND_LENGTH} characters long."
        )
    if _CONTROL.search(text):
        raise RuleViolationError(
            "invalid_command", "A command fits on one line, without control characters."
        )
    return text


def is_stop(command: str) -> bool:
    return command.casefold() in STOP_COMMANDS


class ConsoleHistory:
    def __init__(self, session: Session) -> None:
        self.session = session

    def record(self, server_id: str, command: str) -> ConsoleCommand:
        """Saved and committed; older entries beyond the limit are dropped."""
        entry = ConsoleCommand(server_id=server_id, command=command)
        self.session.add(entry)
        self.session.flush()
        keep_from = self.session.scalar(
            select(ConsoleCommand.id)
            .where(ConsoleCommand.server_id == server_id)
            .order_by(ConsoleCommand.id.desc())
            .offset(HISTORY_LIMIT - 1)
            .limit(1)
        )
        if keep_from is not None:
            self.session.execute(
                delete(ConsoleCommand).where(
                    ConsoleCommand.server_id == server_id, ConsoleCommand.id < keep_from
                )
            )
        self.session.commit()
        return entry

    def recent(self, server_id: str, limit: int = HISTORY_LIMIT) -> list[ConsoleCommand]:
        """Oldest first, as a terminal shows them."""
        newest = list(
            self.session.scalars(
                select(ConsoleCommand)
                .where(ConsoleCommand.server_id == server_id)
                .order_by(ConsoleCommand.id.desc())
                .limit(limit)
            )
        )
        newest.reverse()
        return newest

    def count(self, server_id: str) -> int:
        return (
            self.session.scalar(select(func.count()).where(ConsoleCommand.server_id == server_id))
            or 0
        )
