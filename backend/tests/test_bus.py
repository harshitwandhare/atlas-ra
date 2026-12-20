"""The event bus keeps publishing while clients come and go."""

from __future__ import annotations

import pytest

from atlas.api.main import Bus
from atlas.events import AgentEvent, EventType


class _Client:
    def __init__(self, on_send=lambda: None) -> None:
        self.sent: list[str] = []
        self._on_send = on_send

    async def accept(self) -> None:
        return None

    async def send_text(self, data: str) -> None:
        self._on_send()
        self.sent.append(data)


async def test_a_client_leaving_mid_publish_does_not_break_the_send() -> None:
    bus = Bus()
    other = _Client()
    leaver = _Client(on_send=lambda: bus.disconnect(other))
    await bus.connect(leaver)
    await bus.connect(other)

    await bus.publish(AgentEvent(type=EventType.MESSAGE_DELTA, task_id="t1"))

    assert len(leaver.sent) == 1


async def test_a_client_that_fails_to_receive_is_dropped() -> None:
    bus = Bus()

    class _Broken(_Client):
        async def send_text(self, data: str) -> None:
            raise RuntimeError("socket closed")

    broken, healthy = _Broken(), _Client()
    await bus.connect(broken)
    await bus.connect(healthy)

    await bus.publish(AgentEvent(type=EventType.MESSAGE_DELTA, task_id="t1"))
    await bus.publish(AgentEvent(type=EventType.MESSAGE_DELTA, task_id="t1"))

    assert len(healthy.sent) == 2
    assert bus._clients == {healthy}


async def test_ws_endpoint_unregisters_a_socket_that_dies_on_ping(monkeypatch) -> None:
    from atlas.api import main

    class _Dying(_Client):
        async def send_text(self, data: str) -> None:
            raise RuntimeError("Cannot call send once a close message has been sent")

    async def _no_wait(_seconds: float) -> None:
        return None

    monkeypatch.setattr(main.asyncio, "sleep", _no_wait)
    ws = _Dying()

    with pytest.raises(RuntimeError):
        await main.ws_events(ws)  # type: ignore[arg-type]

    assert ws not in main.bus._clients
