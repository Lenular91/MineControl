"""What a server tells its Discord channel (ADR 0075).

- Its state: one message, edited in place. Discord slows down whoever edits old
  messages often, so changes close together make a single edit.
- The evening's results, on a minigames server: once nobody has been there for
  ``QUIET`` (such a server can run day and night, so its stop tells nothing), or
  when a new evening starts. If the evening goes on, its message is edited.

An evening starts with the button of that name, or after ``PAUSE`` without a
round. What was published is kept in the database: closing MineControl neither
loses an evening nor publishes it twice.

No database session stays open while Discord is being called.
"""

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from minecontrol.db.database import Database
from minecontrol.db.models import DiscordWebhook, MinigameRound, Server, ServerRun
from minecontrol.db.types import utc_now
from minecontrol.services.discord import (
    DiscordClient,
    DiscordGoneError,
    DiscordRefusedError,
    DiscordUnreachableError,
    MessageGoneError,
    Webhook,
    parse_webhook,
)
from minecontrol.services.discord_texts import results_message, state_message
from minecontrol.services.errors import ConflictError, NotFoundError, ServiceError
from minecontrol.services.lifecycle import Lifecycle, ServerStatus
from minecontrol.services.minigames_scores import PlayedRound, after_round, played_round
from minecontrol.services.servers import ServerService

logger = logging.getLogger(__name__)

TICK_SECONDS = 2.0
BETWEEN_EDITS = timedelta(seconds=20)
QUIET = timedelta(minutes=5)
PAUSE = timedelta(hours=6)
REFUSED = timedelta(minutes=10)  # before trying again


@dataclass(frozen=True, slots=True)
class DiscordView:
    connected: bool = False
    name: str | None = None
    state: bool = False
    results: bool = False
    waiting_rounds: int = 0  # played, not published yet
    problem: str | None = None  # why Discord does not get the messages


@dataclass(slots=True)
class _Memory:
    """What is only known while MineControl runs."""

    shown: dict[str, Any] | None = None  # the state on Discord, without its time
    edited_at: datetime | None = None
    quiet_since: datetime | None = None
    not_before: datetime | None = None
    problem: str | None = None


@dataclass(frozen=True, slots=True)
class _Facts:
    """A server and its webhook, read at once."""

    webhook: Webhook
    name: str
    status: ServerStatus
    since: datetime | None
    max_players: int
    post_state: bool
    post_results: bool
    state_message_id: str | None
    results_message_id: str | None
    results_first_round: int | None
    results_last_round: int
    seen_start: datetime | None  # the evening's start its rounds were read with
    evening_start: datetime | None
    new_rounds: bool


class DiscordPosts:
    def __init__(
        self,
        database: Database,
        client: DiscordClient,
        lifecycle: Callable[[Session], Lifecycle],
        online: Callable[[str], list[str] | None],
        playing: Callable[[str], list[str]],
        now: Callable[[], datetime] = utc_now,
    ) -> None:
        self.database = database
        self.client = client
        self.lifecycle = lifecycle
        self.online = online
        self.playing = playing
        self.now = now
        self._memory: dict[str, _Memory] = {}
        self._sending = threading.Lock()  # one message at a time
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # ------------------------------------------------------------------ settings

    def view(self, server_id: str) -> DiscordView:
        with self.database.session() as session:
            row = self._row(session, server_id)
            if row is None:
                return DiscordView()
            waiting = _waiting(session, server_id, row.results_last_round)
            memory = self._memory.get(server_id, _Memory())
            return DiscordView(
                True, row.name, row.post_state, row.post_results, waiting, memory.problem
            )

    def connect(self, server_id: str, link: str) -> None:
        """Checked with Discord first; replaces the server's webhook, if any."""
        with self.database.session() as session:
            self._row(session, server_id)
        webhook = parse_webhook(link)
        with self._sending:
            name = self.client.name(webhook)
            self._take_away_state(server_id)
            with self.database.session() as session:
                row = self._row(session, server_id)
                if row is not None:
                    session.delete(row)
                    session.flush()
                server = self._server(session, server_id)
                session.add(
                    DiscordWebhook(
                        server_id=server_id,
                        webhook_id=webhook.id,
                        token=webhook.token,
                        name=name,
                        post_state=True,
                        post_results=server.minigames,
                        results_last_round=_last_round(session, server_id),
                        evening_started_at=server.evening_started_at,
                    )
                )
                session.commit()
            self._memory[server_id] = _Memory()

    def configure(self, server_id: str, *, state: bool, results: bool) -> None:
        with self._sending:
            with self.database.session() as session:
                row = self._connected(session, server_id)
                if results and not row.server.minigames:
                    raise NotFoundError("not_minigames", "This server was not made for minigames.")
                hide = row.post_state and not state
            if hide:
                self._take_away_state(server_id, strict=True)
            with self.database.session() as session:
                row = self._connected(session, server_id)
                if results and not row.post_results:  # only what is played from now on
                    row.results_last_round = _last_round(session, server_id)
                    row.evening_started_at = row.server.evening_started_at
                row.post_state, row.post_results = state, results
                session.commit()

    def disconnect(self, server_id: str) -> None:
        """Forgets the link, even when Discord does not answer."""
        with self._sending:
            self._take_away_state(server_id)
            with self.database.session() as session:
                row = self._row(session, server_id)
                if row is not None:
                    session.delete(row)
                    session.commit()
            self._memory.pop(server_id, None)

    def publish(self, server_id: str) -> None:
        """The evening so far, now."""
        with self._sending:
            with self.database.session() as session:
                self._connected(session, server_id)
            memory = self._memory.setdefault(server_id, _Memory())
            try:
                facts = self._facts(server_id)
                if facts is None or not self._results(server_id, facts, everything=True):
                    raise ConflictError("discord_nothing_to_publish", "No new round to publish.")
            except (DiscordGoneError, DiscordRefusedError, DiscordUnreachableError) as exc:
                self._failed(memory, exc)
                raise
            memory.problem = memory.not_before = None

    # ------------------------------------------------------------------ thread

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="discord", daemon=True)
        self._thread.start()

    def shutdown(self) -> None:
        """Called once the servers are stopped: Discord is told so."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=20)
        try:
            self.tick(closing=True)
        except Exception:  # the rest of the closing must go on
            logger.exception("Discord was not told that MineControl closes")

    def _loop(self) -> None:
        while not self._stop.wait(TICK_SECONDS):
            try:
                self.tick()
            except Exception:  # never let it die
                logger.exception("Discord: tick failed")

    # ------------------------------------------------------------------ messages

    def tick(self, *, closing: bool = False) -> None:
        with self.database.session() as session:
            server_ids = list(session.scalars(select(DiscordWebhook.server_id)))
        for server_id in server_ids:
            with self._sending:
                memory = self._memory.setdefault(server_id, _Memory())
                try:
                    self._tell(server_id, memory, closing=closing)
                except (DiscordGoneError, DiscordRefusedError, DiscordUnreachableError) as exc:
                    self._failed(memory, exc)
                    if closing and isinstance(exc, DiscordUnreachableError):
                        return  # do not hold the closing up for each server
                except Exception:
                    logger.exception("Discord was not told about server %s", server_id)

    def _tell(self, server_id: str, memory: _Memory, *, closing: bool) -> None:
        now = self.now()
        facts = self._facts(server_id)
        if facts is None:
            return
        online = self.online(server_id)
        if facts.status is not ServerStatus.STOPPED and online != []:
            memory.quiet_since = None  # someone is there, or nobody knows
        elif memory.quiet_since is None:
            memory.quiet_since = now
        if memory.problem == "discord_webhook_gone":
            return
        if memory.not_before is not None and now < memory.not_before:
            return
        if facts.post_state:
            self._state(server_id, facts, memory, online, at_once=closing)
        if facts.post_results:
            quiet = memory.quiet_since is not None and now - memory.quiet_since >= QUIET
            self._results(server_id, facts, everything=closing or quiet)
        memory.problem = memory.not_before = None

    def _state(
        self,
        server_id: str,
        facts: _Facts,
        memory: _Memory,
        online: list[str] | None,
        *,
        at_once: bool,
    ) -> None:
        now = self.now()
        live = facts.status in (ServerStatus.RUNNING, ServerStatus.ORPHANED)
        message = state_message(
            facts.name,
            facts.status,
            facts.since,
            online if live else None,
            facts.max_players,
            self.playing(server_id) if live and online else [],
            now,
        )
        (embed,) = message["embeds"]
        shown = {key: value for key, value in embed.items() if key != "timestamp"}
        if shown == memory.shown:
            return
        if not at_once and memory.edited_at is not None and now - memory.edited_at < BETWEEN_EDITS:
            return
        sent = self._send(facts.webhook, facts.state_message_id, message, silent=True)
        memory.shown, memory.edited_at = shown, now
        if sent != facts.state_message_id:
            self._keep(server_id, facts, state_message_id=sent)

    def _results(self, server_id: str, facts: _Facts, *, everything: bool) -> bool:
        """Whether something was published. everything: the evening so far too, not
        only the one « Nouvelle soirée » has just closed."""
        restarted = facts.evening_start != facts.seen_start
        if not restarted and not (everything and facts.new_rounds):
            return False
        published = False
        message_id, first_round = facts.results_message_id, facts.results_first_round
        rounds_read = self._rounds(server_id, facts) if facts.new_rounds else []
        for rounds in _evenings(rounds_read, facts.evening_start):
            if rounds[-1].id <= facts.results_last_round:
                continue
            if not everything and not _before(rounds, facts.evening_start):
                continue
            message = results_message(facts.name, rounds)
            if message is not None:
                known = message_id if rounds[0].id == first_round else None
                message_id = self._send(facts.webhook, known, message)
                first_round = rounds[0].id
                published = True
            self._keep(
                server_id,
                facts,
                results_message_id=message_id,
                results_first_round=first_round,
                results_last_round=rounds[-1].id,
            )
        if restarted:
            self._keep(server_id, facts, evening_started_at=facts.evening_start)
        return published

    def _send(
        self,
        webhook: Webhook,
        message_id: str | None,
        message: dict[str, Any],
        *,
        silent: bool = False,
    ) -> str:
        """Edited when it is still there, posted otherwise."""
        if message_id is not None:
            try:
                self.client.edit(webhook, message_id, message)
                return message_id
            except MessageGoneError:
                pass
        return self.client.post(webhook, message, silent=silent)

    def _take_away_state(self, server_id: str, *, strict: bool = False) -> None:
        """Nothing would keep it true any more. strict: a silent Discord is an error."""
        with self.database.session() as session:
            row = self._row(session, server_id)
            if row is None or row.state_message_id is None:
                return
            webhook, message_id = Webhook(row.webhook_id, row.token), row.state_message_id
        try:
            self.client.delete(webhook, message_id)
        except (MessageGoneError, DiscordGoneError):
            pass
        except ServiceError:
            if strict:
                raise
            logger.info("The state of server %s stays on Discord: no answer", server_id)
        with self.database.session() as session:
            row = self._row(session, server_id)
            if row is not None:
                row.state_message_id = None
                session.commit()
        self._memory[server_id] = _Memory()

    def _failed(self, memory: _Memory, exc: ServiceError) -> None:
        if exc.code != memory.problem:
            logger.warning("Discord: %s", exc.code)
        memory.problem = exc.code
        if isinstance(exc, DiscordUnreachableError):
            memory.not_before = self.now() + timedelta(seconds=exc.wait)
        elif isinstance(exc, DiscordRefusedError):
            memory.not_before = self.now() + REFUSED

    # ------------------------------------------------------------------ database

    def _facts(self, server_id: str) -> _Facts | None:
        with self.database.session() as session:
            row = session.get(DiscordWebhook, server_id)
            if row is None:
                return None
            server = row.server
            view = self.lifecycle(session).status(server_id)
            status, since = view.status, None
            if view.process is not None:
                since = view.process.ready_at or view.process.started_at
                if status is ServerStatus.RUNNING and view.process.ready_at is None:
                    status = ServerStatus.STARTING
            else:
                since = session.scalar(
                    select(func.max(ServerRun.stopped_at)).where(ServerRun.server_id == server_id)
                )
            return _Facts(
                Webhook(row.webhook_id, row.token),
                server.name,
                status,
                since,
                server.max_players,
                row.post_state,
                row.post_results,
                row.state_message_id,
                row.results_message_id,
                row.results_first_round,
                row.results_last_round,
                row.evening_started_at,
                server.evening_started_at,
                _waiting(session, server_id, row.results_last_round) > 0,
            )

    def _rounds(self, server_id: str, facts: _Facts) -> list[PlayedRound]:
        """Oldest first, from the evening of the first one that is not published. Read from
        the newest back to the pause before it: the older evenings are over and told."""
        query = select(MinigameRound).where(MinigameRound.server_id == server_id)
        if facts.seen_start is not None:
            query = query.where(MinigameRound.ended_at >= facts.seen_start)
        query = query.order_by(MinigameRound.ended_at.desc(), MinigameRound.id.desc())
        rounds: list[PlayedRound] = []
        with self.database.session() as session:
            waiting = _waiting(session, server_id, facts.results_last_round)
            for row in session.scalars(query.execution_options(yield_per=50)):
                if not waiting and rounds and rounds[-1].ended_at - row.ended_at > PAUSE:
                    break
                rounds.append(played_round(row))
                waiting -= row.id > facts.results_last_round
        return rounds[::-1]

    def _keep(self, server_id: str, facts: _Facts, **values: Any) -> None:
        with self.database.session() as session:
            row = session.get(DiscordWebhook, server_id)
            if row is None or row.token != facts.webhook.token:
                return  # its server was deleted meanwhile
            for name, value in values.items():
                setattr(row, name, value)
            session.commit()

    def _server(self, session: Session, server_id: str) -> Server:
        return ServerService(session, system_memory_mb=0).get(server_id)

    def _row(self, session: Session, server_id: str) -> DiscordWebhook | None:
        self._server(session, server_id)
        return session.get(DiscordWebhook, server_id)

    def _connected(self, session: Session, server_id: str) -> DiscordWebhook:
        row = self._row(session, server_id)
        if row is None:
            raise ConflictError("discord_not_connected", "Give a webhook link first.")
        return row


def _last_round(session: Session, server_id: str) -> int:
    query = select(func.max(MinigameRound.id)).where(MinigameRound.server_id == server_id)
    return session.scalar(query) or 0


def _waiting(session: Session, server_id: str, published: int) -> int:
    """How many rounds came after that one."""
    query = select(func.count()).select_from(MinigameRound)
    return session.scalar(query.where(*after_round(server_id, published))) or 0


def _before(rounds: list[PlayedRound], start: datetime | None) -> bool:
    return start is not None and rounds[-1].ended_at < start


def _evenings(rounds: list[PlayedRound], start: datetime | None) -> list[list[PlayedRound]]:
    """Cut at « Nouvelle soirée » and at each long pause; none is empty."""
    evenings: list[list[PlayedRound]] = []
    for done in rounds:
        last = evenings[-1][-1].ended_at if evenings else None
        if (
            last is None
            or done.ended_at - last > PAUSE
            or (start is not None and last < start <= done.ended_at)
        ):
            evenings.append([])
        evenings[-1].append(done)
    return evenings
