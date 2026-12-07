from assistant.core.events import Event, EventBus


async def test_publish_reaches_all_subscribers():
    bus = EventBus()
    received: list[str] = []

    async def a(event: Event) -> None:
        received.append(f"a:{event.payload['km']}")

    async def b(event: Event) -> None:
        received.append(f"b:{event.payload['km']}")

    bus.subscribe("odometer.updated", a)
    bus.subscribe("odometer.updated", b)
    ok = await bus.publish(Event("odometer.updated", {"km": 12000}, source="test"))
    assert ok == 2
    assert sorted(received) == ["a:12000", "b:12000"]


async def test_failing_handler_does_not_break_others():
    bus = EventBus()
    received: list[int] = []

    async def boom(event: Event) -> None:
        raise RuntimeError("hỏng")

    async def fine(event: Event) -> None:
        received.append(1)

    bus.subscribe("x", boom)
    bus.subscribe("x", fine)
    assert await bus.publish(Event("x")) == 1
    assert received == [1]


async def test_unsubscribe_and_no_subscribers():
    bus = EventBus()

    async def handler(event: Event) -> None:
        raise AssertionError("không được gọi")

    unsubscribe = bus.subscribe("y", handler)
    assert bus.subscribers("y") == 1
    unsubscribe()
    assert bus.subscribers("y") == 0
    assert await bus.publish(Event("y")) == 0
