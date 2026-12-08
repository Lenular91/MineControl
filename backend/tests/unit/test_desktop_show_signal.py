"""A second launch wakes the running instance (desktop/show_signal.py)."""

import threading
import uuid

from minecontrol.desktop.show_signal import ShowSignal


def _name() -> str:
    return rf"Local\MineControl.Test.{uuid.uuid4().hex}"


def test_show_signal_wakes_the_running_instance() -> None:
    name = _name()
    woken = threading.Event()
    running = ShowSignal(name)
    running.listen(woken.set)
    try:
        assert ShowSignal(name).notify() is True
        assert woken.wait(2.0)
        woken.clear()
        assert ShowSignal(name).notify() is True
        assert woken.wait(2.0)
    finally:
        running.close()


def test_notify_without_listener_returns_false() -> None:
    assert ShowSignal(_name()).notify() is False
