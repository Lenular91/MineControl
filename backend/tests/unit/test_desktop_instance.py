"""One MineControl per Windows session (desktop/instance.py)."""

import uuid

from minecontrol.desktop.instance import SingleInstance


def test_second_instance_is_detected() -> None:
    name = rf"Local\MineControl.Test.{uuid.uuid4().hex}"
    with SingleInstance(name) as first:
        assert first.acquired
        second = SingleInstance(name)
        assert second.acquire() is False
        assert second.acquired is False
        second.release()
    third = SingleInstance(name)
    assert third.acquire() is True
    third.release()
