"""Changes to a running server's players: whitelist, operators, bans, kick (ADR 0017).

Every change is a Minecraft console command, the same in every version since
the first servers, built here from validated parts only: a player name, an
IPv4 address or a one-line reason. Nothing typed by the user is sent as is.

Minecraft validates the command and writes its own list files. MineControl
then reads them again, for up to ``CONFIRM_TIMEOUT`` seconds, to tell whether
the change was applied. A change that does not show up in time (unknown
player, a version that does not save the setting, a busy server) is reported
as sent, not applied; the console says why. A kick leaves no file behind: it
is always reported as sent.
"""

import ipaddress
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

from minecontrol.core.paths import DataLayout
from minecontrol.db.models import EventLevel
from minecontrol.services.errors import ConflictError, RuleViolationError
from minecontrol.services.lifecycle import Lifecycle
from minecontrol.services.player_lists import PlayerLists, read_player_lists

CONFIRM_TIMEOUT = 3.0
CONFIRM_POLL = 0.1
MAX_REASON_LENGTH = 200
_NAME = re.compile(r"[A-Za-z0-9_]{1,16}")
_CONTROL = re.compile("[\x00-\x1f\x7f\u2028\u2029]")


class PlayerAction(StrEnum):
    WHITELIST_ADD = "whitelist_add"
    WHITELIST_REMOVE = "whitelist_remove"
    WHITELIST_ON = "whitelist_on"
    WHITELIST_OFF = "whitelist_off"
    OP = "op"
    DEOP = "deop"
    BAN = "ban"
    PARDON = "pardon"
    BAN_IP = "ban_ip"
    PARDON_IP = "pardon_ip"
    KICK = "kick"


class _Target(StrEnum):
    NONE = "none"
    PLAYER = "player"
    IP = "ip"


@dataclass(frozen=True, slots=True)
class _Spec:
    command: str
    target: _Target
    reason: bool  # takes an optional reason
    applied: Callable[[PlayerLists, str], bool] | None  # None: cannot be checked
    done: str  # journal text once applied ({target})
    asked: str  # journal text when only sent


def _has(names: list[str], target: str) -> bool:
    return target.casefold() in (name.casefold() for name in names)


_SPECS: dict[PlayerAction, _Spec] = {
    PlayerAction.WHITELIST_ADD: _Spec(
        "whitelist add",
        _Target.PLAYER,
        False,
        lambda lists, name: _has([p.name for p in lists.whitelist], name),
        "« {target} » ajouté à la whitelist",
        "Ajout de « {target} » à la whitelist demandé",
    ),
    PlayerAction.WHITELIST_REMOVE: _Spec(
        "whitelist remove",
        _Target.PLAYER,
        False,
        lambda lists, name: not _has([p.name for p in lists.whitelist], name),
        "« {target} » retiré de la whitelist",
        "Retrait de « {target} » de la whitelist demandé",
    ),
    PlayerAction.WHITELIST_ON: _Spec(
        "whitelist on",
        _Target.NONE,
        False,
        lambda lists, _: lists.whitelist_enabled,
        "Whitelist activée",
        "Activation de la whitelist demandée",
    ),
    PlayerAction.WHITELIST_OFF: _Spec(
        "whitelist off",
        _Target.NONE,
        False,
        lambda lists, _: not lists.whitelist_enabled,
        "Whitelist désactivée",
        "Désactivation de la whitelist demandée",
    ),
    PlayerAction.OP: _Spec(
        "op",
        _Target.PLAYER,
        False,
        lambda lists, name: _has([o.name for o in lists.operators], name),
        "« {target} » nommé opérateur",
        "Nomination de « {target} » comme opérateur demandée",
    ),
    PlayerAction.DEOP: _Spec(
        "deop",
        _Target.PLAYER,
        False,
        lambda lists, name: not _has([o.name for o in lists.operators], name),
        "« {target} » n'est plus opérateur",
        "Retrait des droits d'opérateur de « {target} » demandé",
    ),
    PlayerAction.BAN: _Spec(
        "ban",
        _Target.PLAYER,
        True,
        lambda lists, name: _has([b.target for b in lists.banned_players], name),
        "« {target} » banni",
        "Bannissement de « {target} » demandé",
    ),
    PlayerAction.PARDON: _Spec(
        "pardon",
        _Target.PLAYER,
        False,
        lambda lists, name: not _has([b.target for b in lists.banned_players], name),
        "« {target} » débanni",
        "Débannissement de « {target} » demandé",
    ),
    PlayerAction.BAN_IP: _Spec(
        "ban-ip",
        _Target.IP,
        True,
        lambda lists, ip: _has([b.target for b in lists.banned_ips], ip),
        "Adresse {target} bannie",
        "Bannissement de l'adresse {target} demandé",
    ),
    PlayerAction.PARDON_IP: _Spec(
        "pardon-ip",
        _Target.IP,
        False,
        lambda lists, ip: not _has([b.target for b in lists.banned_ips], ip),
        "Adresse {target} débannie",
        "Débannissement de l'adresse {target} demandé",
    ),
    PlayerAction.KICK: _Spec(
        "kick",
        _Target.PLAYER,
        True,
        None,
        "« {target} » expulsé",
        "Expulsion de « {target} » demandée",
    ),
}


@dataclass(frozen=True, slots=True)
class ActionOutcome:
    command: str
    applied: bool  # seen in Minecraft's files; False: sent, not (yet) seen
    lists: PlayerLists


def build_command(action: PlayerAction, target: str | None, reason: str | None) -> str:
    """The console line for an action, or RuleViolationError if a part is invalid."""
    return _build(action, target, reason)[0]


def _build(action: PlayerAction, target: str | None, reason: str | None) -> tuple[str, str]:
    """The console line and its validated target ("" for none)."""
    spec = _SPECS[action]
    parts = [spec.command]
    valid = ""
    if spec.target is _Target.NONE:
        if target:
            raise RuleViolationError("invalid_player_action", "This action takes no target.")
    else:
        valid = _target(spec.target, target)
        parts.append(valid)
    if reason is not None and reason.strip():
        if not spec.reason:
            raise RuleViolationError("invalid_player_action", "This action takes no reason.")
        parts.append(_reason(reason))
    return " ".join(parts), valid


def _target(kind: _Target, target: str | None) -> str:
    value = (target or "").strip()
    if kind is _Target.PLAYER:
        if not _NAME.fullmatch(value):
            raise RuleViolationError(
                "invalid_player_name",
                "A player name has 1 to 16 letters, digits or underscores.",
            )
        return value
    try:
        return str(ipaddress.IPv4Address(value))
    except ValueError as exc:
        raise RuleViolationError(
            "invalid_ip_address", "Type an IPv4 address, such as 203.0.113.7."
        ) from exc


def _reason(reason: str) -> str:
    text = reason.strip()
    if len(text) > MAX_REASON_LENGTH or _CONTROL.search(text):
        raise RuleViolationError(
            "invalid_reason",
            f"A reason fits on one line, at most {MAX_REASON_LENGTH} characters.",
        )
    return text


class PlayerActions:
    def __init__(
        self,
        lifecycle: Lifecycle,
        layout: DataLayout,
        *,
        timeout: float = CONFIRM_TIMEOUT,
        poll: float = CONFIRM_POLL,
    ) -> None:
        self.lifecycle = lifecycle
        self.layout = layout
        self.timeout = timeout
        self.poll = poll

    def apply(
        self, server_id: str, action: PlayerAction, target: str | None, reason: str | None
    ) -> ActionOutcome:
        server = self.lifecycle.servers.get(server_id)
        if (
            action is PlayerAction.WHITELIST_OFF
            and server.open_to_friends
            and not server.allow_public
        ):
            raise ConflictError(
                "close_port_first", "Close the game port before disabling the whitelist."
            )
        spec = _SPECS[action]
        command, shown = _build(action, target, reason)
        self.lifecycle.send_internal(server_id, command)

        folder = self.layout.server_dir(server_id)
        lists = read_player_lists(folder)
        applied = False
        if spec.applied is not None:
            deadline = time.monotonic() + self.timeout
            while not (applied := spec.applied(lists, shown)) and time.monotonic() < deadline:
                time.sleep(self.poll)
                lists = read_player_lists(folder)

        text = (spec.done if applied else spec.asked).format(target=shown)
        events = self.lifecycle.servers.events
        events.record(
            EventLevel.INFO, f"players.{action.value}", f"{text} (« {server.name} »)", server
        )
        self.lifecycle.servers.session.commit()
        return ActionOutcome(command, applied, lists)
