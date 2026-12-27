"""Writing in a Discord channel through its webhook (ADR 0075).

A webhook only lets MineControl write its own messages in one channel: nothing
is ever read from Discord, and nobody there can act on a server. Its link holds
a secret, so it is taken apart when the user gives it (only Discord's address is
ever called), never sent back, and hidden from the logs.
"""

import logging
import re
from dataclasses import dataclass, field
from typing import Any

import httpx2

from minecontrol import __version__
from minecontrol.services.errors import ConflictError, RuleViolationError, UnavailableError

API = "https://discord.com/api/v10/webhooks"
USER_AGENT = f"DiscordBot (https://github.com/Lenular91/MineControl, {__version__})"
TIMEOUT = httpx2.Timeout(8.0, connect=5.0)
MAX_WAIT_SECONDS = 3600.0
_LINK = re.compile(
    r"https://(?:(?:ptb|canary)\.)?discord(?:app)?\.com/api/(?:v[0-9]{1,2}/)?webhooks/"
    r"(?P<id>[0-9]{17,20})/(?P<token>[A-Za-z0-9_-]{60,100})",
    re.ASCII,
)
_SECRET = re.compile(r"(/webhooks/[0-9]+/)[^/?\s\"]+")
_UNKNOWN_MESSAGE = 10008
_SILENT = 1 << 12


@dataclass(frozen=True, slots=True)
class Webhook:
    id: str
    token: str = field(repr=False)


def parse_webhook(link: str) -> Webhook:
    match = _LINK.fullmatch(link.strip())
    if match is None:
        raise RuleViolationError("discord_link_invalid", "This is not a Discord webhook link.")
    return Webhook(match["id"], match["token"])


class MessageGoneError(Exception):
    """The message was deleted on Discord: post another one."""


class DiscordGoneError(ConflictError):
    """The webhook does not exist any more: Discord asks not to use it again."""

    def __init__(self) -> None:
        super().__init__("discord_webhook_gone", "Discord does not know this webhook.")


class DiscordRefusedError(ConflictError):
    def __init__(self) -> None:
        super().__init__("discord_refused", "Discord refused the message.")


class DiscordUnreachableError(UnavailableError):
    def __init__(self, wait: float = 60.0) -> None:
        super().__init__("discord_unreachable", "Discord does not answer for now.")
        self.wait = wait  # seconds before trying again


class _HideSecrets(logging.Filter):
    """The HTTP client logs every address, and a webhook's holds its secret."""

    def filter(self, record: logging.LogRecord) -> bool:
        if "/webhooks/" in (message := record.getMessage()):
            record.msg, record.args = _SECRET.sub(r"\1***", message), None
        return True


_hide_secrets = _HideSecrets()


class DiscordClient:
    def __init__(self, http: httpx2.Client) -> None:
        self.http = http
        for name in ("httpx2", "httpcore2.connection", "httpcore2.http11", "httpcore2.http2"):
            logging.getLogger(name).addFilter(_hide_secrets)  # once, however often it is added

    def name(self, webhook: Webhook) -> str:
        """Its name on Discord; also tells whether the link works."""
        name = self._call("GET", webhook).get("name")
        return name[:80] if isinstance(name, str) and name else "Webhook"

    def post(self, webhook: Webhook, message: dict[str, Any], *, silent: bool = False) -> str:
        """The new message's id. silent: nobody's phone rings."""
        if silent:
            message = {**message, "flags": _SILENT}
        answer = self._call("POST", webhook, "?wait=true", message)
        message_id = answer.get("id")
        if not isinstance(message_id, str) or not re.fullmatch(r"[0-9]{1,20}", message_id):
            raise DiscordUnreachableError
        return message_id

    def edit(self, webhook: Webhook, message_id: str, message: dict[str, Any]) -> None:
        self._call("PATCH", webhook, f"/messages/{message_id}", message)

    def delete(self, webhook: Webhook, message_id: str) -> None:
        self._call("DELETE", webhook, f"/messages/{message_id}")

    def _call(
        self, method: str, webhook: Webhook, path: str = "", message: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        try:
            response = self.http.request(
                method,
                f"{API}/{webhook.id}/{webhook.token}{path}",
                json=message,
                headers={"User-Agent": USER_AGENT},
                timeout=TIMEOUT,
                follow_redirects=False,
            )
        except httpx2.HTTPError:
            raise DiscordUnreachableError from None  # its text may hold the address
        try:
            body = response.json() if response.content else {}
        except ValueError:
            body = {}
        if not isinstance(body, dict):
            body = {}
        if response.is_success:
            return body
        if response.status_code == 429:
            raise DiscordUnreachableError(_wait(body.get("retry_after")))
        if response.status_code >= 500:
            raise DiscordUnreachableError
        if response.status_code == 404 and body.get("code") == _UNKNOWN_MESSAGE:
            raise MessageGoneError
        if response.status_code in (401, 404):
            raise DiscordGoneError
        raise DiscordRefusedError


def _wait(seconds: object) -> float:
    if not isinstance(seconds, int | float):
        return 60.0
    return min(max(float(seconds), 1.0), MAX_WAIT_SECONDS)
