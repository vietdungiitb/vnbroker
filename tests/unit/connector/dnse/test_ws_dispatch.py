"""W5: bounded FIFO dispatch queue that never blocks the reader.

The reader loop must keep reading (and answering pings) while a handler is
busy. Frames are handed to one consumer task through a bounded queue; a full
queue drops and counts instead of blocking the socket.
"""
from __future__ import annotations

import asyncio

import pytest
import websockets

from vnbroker.connector.dnse.core.config import DNSEConfig
from vnbroker.connector.dnse.websocket import DNSEWebSocketClient

from .ws_fakes import HandshakeFakeWS


def make_client(**kwargs) -> DNSEWebSocketClient:
    return DNSEWebSocketClient(
        DNSEConfig(api_key="ak-test", api_secret="sk-test"), **kwargs
    )


# --------------------------------------------------- reader never blocks
def test_a_blocked_handler_does_not_block_pong_or_the_next_frame(monkeypatch):
    async def body():
        client = make_client()
        fake = HandshakeFakeWS()

        async def fake_connect(url, **kwargs):
            return fake

        monkeypatch.setattr(websockets, "connect", fake_connect)

        release = asyncio.Event()
        started = asyncio.Event()
        seen = []

        async def handler(channel, data):
            seen.append(data["seq"])
            if data["seq"] == 1:
                started.set()
                await release.wait()

        client.set_message_handler(handler)
        await client.connect()

        fake.push({"T": 4, "seq": 1})
        await asyncio.wait_for(started.wait(), timeout=5)
        fake.push({"action": "ping", "timestamp": 9})
        fake.push({"T": 4, "seq": 2})

        for _ in range(500):
            if {"action": "pong", "timestamp": 9} in fake.sent:
                break
            await asyncio.sleep(0.01)
        assert {"action": "pong", "timestamp": 9} in fake.sent, (
            "the ping was not answered while the handler was blocked"
        )

        release.set()
        await asyncio.wait_for(client._dispatcher.join(), timeout=5)
        assert seen == [1, 2], "frames must reach the handler in FIFO order"

        await client.disconnect()

    asyncio.run(body())


# ------------------------------------------------------ dispatcher units
def test_fifo_order_is_preserved():
    async def body():
        from vnbroker.connector.dnse.ws_dispatch import MessageDispatcher

        seen = []

        async def handler(channel, data):
            await asyncio.sleep(0)
            seen.append(data["seq"])

        dispatcher = MessageDispatcher(lambda: handler)
        dispatcher.start()
        try:
            for seq in range(5):
                assert dispatcher.submit("4", {"seq": seq}) is True
            await asyncio.wait_for(dispatcher.join(), timeout=5)
        finally:
            await dispatcher.stop()
        assert seen == [0, 1, 2, 3, 4]

    asyncio.run(body())


def test_full_queue_drops_and_counts_instead_of_blocking():
    async def body():
        from vnbroker.connector.dnse.ws_dispatch import MessageDispatcher

        release = asyncio.Event()
        started = asyncio.Event()

        async def handler(channel, data):
            started.set()
            await release.wait()

        dispatcher = MessageDispatcher(lambda: handler, maxsize=1)
        dispatcher.start()
        try:
            assert dispatcher.submit("4", {"seq": 1}) is True
            await asyncio.wait_for(started.wait(), timeout=5)
            assert dispatcher.submit("4", {"seq": 2}) is True
            assert dispatcher.submit("4", {"seq": 3}) is False
            assert dispatcher.dropped == 1
            release.set()
            await asyncio.wait_for(dispatcher.join(), timeout=5)
        finally:
            await dispatcher.stop()

    asyncio.run(body())


def test_handler_exception_does_not_kill_the_consumer():
    async def body():
        from vnbroker.connector.dnse.ws_dispatch import MessageDispatcher

        seen = []

        def handler(channel, data):
            if data["seq"] == 1:
                raise RuntimeError("boom")
            seen.append(data["seq"])

        dispatcher = MessageDispatcher(lambda: handler)
        dispatcher.start()
        try:
            dispatcher.submit("4", {"seq": 1})
            dispatcher.submit("4", {"seq": 2})
            await asyncio.wait_for(dispatcher.join(), timeout=5)
        finally:
            await dispatcher.stop()
        assert seen == [2]

    asyncio.run(body())


def test_sync_handler_is_called_without_being_awaited():
    """B4 constraint 1: sync handlers run directly, only coroutines are awaited."""
    async def body():
        from vnbroker.connector.dnse.ws_dispatch import MessageDispatcher

        seen = []

        def sync_handler(channel, data):
            seen.append(("sync", channel))

        dispatcher = MessageDispatcher(lambda: sync_handler)
        dispatcher.start()
        try:
            dispatcher.submit("4", {"seq": 1})
            await asyncio.wait_for(dispatcher.join(), timeout=5)
        finally:
            await dispatcher.stop()
        assert seen == [("sync", "4")]

    asyncio.run(body())


def test_the_handler_is_read_at_consume_time():
    """Legacy ``setattr(client, "_message_handler", ...)`` must still win."""
    async def body():
        from vnbroker.connector.dnse.ws_dispatch import MessageDispatcher

        box = {"handler": None}
        seen = []

        def late_handler(channel, data):
            seen.append(channel)

        dispatcher = MessageDispatcher(lambda: box["handler"])
        dispatcher.start()
        try:
            dispatcher.submit("4", {"seq": 1})
            await asyncio.wait_for(dispatcher.join(), timeout=5)
            assert seen == [], "a frame with no handler must be dropped"

            box["handler"] = late_handler
            dispatcher.submit("4", {"seq": 2})
            await asyncio.wait_for(dispatcher.join(), timeout=5)
        finally:
            await dispatcher.stop()
        assert seen == ["4"]

    asyncio.run(body())


def test_start_and_stop_are_idempotent():
    async def body():
        from vnbroker.connector.dnse.ws_dispatch import MessageDispatcher

        dispatcher = MessageDispatcher(lambda: None)
        dispatcher.start()
        dispatcher.start()
        await dispatcher.stop()
        await dispatcher.stop()

    asyncio.run(body())


if __name__ == "__main__":  # pragma: no cover
    pytest.main([__file__, "-v"])
