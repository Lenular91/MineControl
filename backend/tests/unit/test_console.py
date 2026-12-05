import asyncio
import threading

from minecontrol.services.console import MAX_LINE_CHARS, TRUNCATED, ConsoleHub, clean

SERVER = "a" * 32
TIMEOUT = 5


# --------------------------------------------------------------------------- cleaning


def test_clean_removes_colours_and_control_characters() -> None:
    assert clean("\x1b[33;1m[WARN]\x1b[m Bonjour\x07 é ✓") == "[WARN] Bonjour é ✓"
    assert clean("\x1b]0;titre\x07texte") == "texte"
    assert clean("a\tb\x00c") == "a    bc"


def test_clean_cuts_very_long_lines() -> None:
    text = clean("x" * (MAX_LINE_CHARS * 2))
    assert len(text) == MAX_LINE_CHARS and text.endswith(TRUNCATED)


# --------------------------------------------------------------------------- buffer


def test_lines_are_numbered_and_read_after_a_position() -> None:
    hub = ConsoleHub()
    hub.begin(SERVER)
    first = hub.append(SERVER, "un")
    hub.append(SERVER, "deux")

    everything = hub.read(SERVER)
    assert everything.reset and everything.live and everything.run == 1
    assert [line.text for line in everything.lines] == ["un", "deux"]

    after = hub.read(SERVER, run=1, after=first.seq)
    assert not after.reset
    assert [line.text for line in after.lines] == ["deux"]
    assert hub.lines(SERVER) == ["un", "deux"]


def test_a_new_run_starts_over() -> None:
    hub = ConsoleHub()
    hub.begin(SERVER)
    last = hub.append(SERVER, "ancienne exécution")
    hub.end(SERVER)
    assert not hub.read(SERVER, run=1, after=last.seq).live  # kept after the exit

    hub.begin(SERVER)
    read = hub.read(SERVER, run=1, after=last.seq)
    assert read.reset and read.run == 2 and read.lines == () and read.live


def test_a_reader_that_fell_behind_gets_the_whole_buffer() -> None:
    hub = ConsoleHub(max_lines=3)
    hub.begin(SERVER)
    first = hub.append(SERVER, "1")
    for text in "2345":
        hub.append(SERVER, text)

    read = hub.read(SERVER, run=1, after=first.seq)

    assert read.reset
    assert [line.text for line in read.lines] == ["3", "4", "5"]


def test_an_empty_buffer_is_not_a_reset() -> None:
    hub = ConsoleHub()
    hub.begin(SERVER)
    assert not hub.read(SERVER, run=1, after=0).reset


def test_unknown_or_deleted_server() -> None:
    hub = ConsoleHub()
    read = hub.read(SERVER)
    assert (read.run, read.lines, read.live) == (0, (), False)

    hub.begin(SERVER)
    hub.append(SERVER, "x")
    hub.forget(SERVER)
    assert hub.read(SERVER, run=1).reset
    assert hub.lines(SERVER) == []


# --------------------------------------------------------------------------- subscribers


def test_a_subscriber_is_woken_up_from_another_thread() -> None:
    hub = ConsoleHub()
    hub.begin(SERVER)

    async def scenario() -> list[str]:
        subscription = hub.subscribe(SERVER)
        try:
            writer = threading.Thread(
                target=lambda: [hub.append(SERVER, str(index)) for index in range(500)]
            )
            writer.start()
            seen: list[str] = []
            run, after = 1, 0
            while len(seen) < 500:
                await asyncio.wait_for(subscription.wait(), TIMEOUT)
                read = hub.read(SERVER, run=run, after=after)
                assert not read.reset
                seen.extend(line.text for line in read.lines)
                if read.lines:
                    after = read.lines[-1].seq
            writer.join()
            return seen
        finally:
            subscription.close()

    assert asyncio.run(scenario()) == [str(index) for index in range(500)]


def test_many_lines_wake_a_subscriber_once() -> None:
    hub = ConsoleHub()

    async def scenario() -> int:
        subscription = hub.subscribe(SERVER)
        try:
            await asyncio.to_thread(lambda: [hub.append(SERVER, "x") for _ in range(100)])
            await asyncio.wait_for(subscription.wait(), TIMEOUT)
            wakes = 1
            try:
                await asyncio.wait_for(subscription.wait(), 0.1)
                wakes += 1
            except TimeoutError:
                pass
            return wakes
        finally:
            subscription.close()

    assert asyncio.run(scenario()) == 1


def test_a_closed_subscription_is_not_woken_up() -> None:
    hub = ConsoleHub()

    async def scenario() -> bool:
        subscription = hub.subscribe(SERVER)
        subscription.close()
        hub.append(SERVER, "x")
        try:
            await asyncio.wait_for(subscription.wait(), 0.1)
        except TimeoutError:
            return False
        return True

    assert asyncio.run(scenario()) is False
    assert hub._subscribers == {}


def test_subscribers_of_other_servers_are_not_woken_up() -> None:
    hub = ConsoleHub()

    async def scenario() -> bool:
        subscription = hub.subscribe("b" * 32)
        try:
            hub.append(SERVER, "x")
            await asyncio.wait_for(subscription.wait(), 0.1)
        except TimeoutError:
            return False
        finally:
            subscription.close()
        return True

    assert asyncio.run(scenario()) is False
