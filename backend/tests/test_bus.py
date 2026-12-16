"""The event bus keeps publishing while clients come and go."""

from __future__ import annotations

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
