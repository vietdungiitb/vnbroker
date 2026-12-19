"""W2/W3/W4: DNSE WebSocket lifecycle hardening.

Every test runs against the frame-level fake (``ws_fakes.FakeWS``) which
raises ``ConnectionClosed`` after ``close()`` - the reader loop only
reconnects because of that exception, so a fake that keeps yielding frames
would test nothing.

PONG_DEADLINE_SECONDS is shrunk on the instance: the real value (60 s) is the
server's, not ours, and waiting it out would make the suite useless.
"""
from __future__ import annotations

import asyncio

import pytest
import websockets

from vnbroker.connector.dnse.core.config import DNSEConfig
from vnbroker.connector.dnse.websocket import DNSEWebSocketClient

from .ws_fakes import FakeWS, HandshakeFakeWS


def make_client(**kwargs) -> DNSEWebSocketClient:
    return DNSEWebSocketClient(
        DNSEConfig(api_key="ak-test", api_secret="sk-test"), **kwargs
    )


async def _start_reader(client, fake):
    """Attach the fake and run the real reader loop with reconnect counted."""
    client._ws = fake
    client._authenticated.set()
    client._running = True
    calls = []

    async def fake_maybe_reconnect():
        calls.append(1)

    client._maybe_reconnect = fake_maybe_reconnect
    reader = asyncio.create_task(client._reader_loop())
    return reader, calls


# ------------------------------------------------------------------- W2
def test_slow_pong_closes_the_socket_and_reconnects_exactly_once():
    async def body():
        client = make_client()
        client.PONG_DEADLINE_SECONDS = 0.05
        fake = FakeWS(send_delay=1.0)
        reader, calls = await _start_reader(client, fake)

        fake.push({"action": "ping", "timestamp": 1750000000123})
        await asyncio.wait_for(reader, timeout=5)

        assert fake.closed, "a pong past the deadline must close the socket"
        assert calls == [1], "the reader loop must reconnect exactly once"

    asyncio.run(body())


def test_failing_pong_send_closes_the_socket_and_reconnects_exactly_once():
    async def body():
        client = make_client()
        fake = FakeWS(send_error=RuntimeError("send failed"))
        reader, calls = await _start_reader(client, fake)

        fake.push({"action": "ping"})
        await asyncio.wait_for(reader, timeout=5)

        assert fake.sent == []
        assert fake.closed
        assert calls == [1]

    asyncio.run(body())


def test_a_pong_within_the_deadline_keeps_the_socket_open():
    async def body():
        client = make_client()
        client.PONG_DEADLINE_SECONDS = 1.0
        fake = FakeWS()
        reader, calls = await _start_reader(client, fake)

        fake.push({"action": "ping", "timestamp": 7})
        for _ in range(200):
            if fake.sent:
                break
            await asyncio.sleep(0.01)

        assert fake.sent == [{"action": "pong", "timestamp": 7}]
        assert not fake.closed
        assert calls == []
        reader.cancel()
        with pytest.raises(asyncio.CancelledError):
            await reader

    asyncio.run(body())


# ------------------------------------------------------------------- W3
def test_connection_expired_closes_the_socket_and_reconnects_exactly_once():
    async def body():
        client = make_client()
        fake = FakeWS()
        reader, calls = await _start_reader(client, fake)

        fake.push(
            {
                "action": "connection_expired",
                "code": "MAX_DURATION_EXCEEDED",
                "message": "Connection expired after 8 hours.",
            }
        )
        await asyncio.wait_for(reader, timeout=5)

        assert fake.closed, "the 8h-expired socket must be closed by the client"
        assert calls == [1], "reconnect must happen once, via the reader loop"

    asyncio.run(body())


# ------------------------------------------------------------------- W4
def test_second_connect_cancels_the_first_background_tasks(monkeypatch):
    async def body():
        client = make_client()
        fakes = [HandshakeFakeWS(), HandshakeFakeWS()]

        async def fake_connect(url, **kwargs):
            return fakes.pop(0)

        monkeypatch.setattr(websockets, "connect", fake_connect)

        await client.connect()
        first_reader, first_heartbeat = client._reader_task, client._heartbeat_task
        assert first_reader is not None and first_heartbeat is not None

        await client.connect()

        assert first_reader.done() and first_reader.cancelled()
        assert first_heartbeat.done() and first_heartbeat.cancelled()
        assert client._reader_task is not first_reader
        assert client._heartbeat_task is not first_heartbeat
        assert not client._reader_task.done()
        assert not client._heartbeat_task.done()

        await client.disconnect()

    asyncio.run(body())


def test_reconnect_from_the_reader_loop_leaves_one_reader_and_one_heartbeat(monkeypatch):
    async def body():
        client = make_client()
        client._reconnect_enabled = True
        client._ws = FakeWS()
        client._authenticated.set()
        client._running = True

        async def fake_connect(url, **kwargs):
            return HandshakeFakeWS()

        monkeypatch.setattr(websockets, "connect", fake_connect)

        old_reader = asyncio.create_task(client._reader_loop())
        # A server-side close: the reader sees ConnectionClosed, reconnects.
        client._ws.push(websockets.exceptions.ConnectionClosed(None, None))
        # The reader is the caller of the reconnect: it must not cancel itself.
        await asyncio.wait_for(old_reader, timeout=10)

        assert old_reader.done()
        assert client._reader_task is not old_reader
        assert not client._reader_task.done()
        assert client._heartbeat_task is not None
        assert not client._heartbeat_task.done()

        await client.disconnect()

    asyncio.run(body())


def test_disconnect_cancels_both_background_tasks(monkeypatch):
    async def body():
        client = make_client()

        async def fake_connect(url, **kwargs):
            return HandshakeFakeWS()

        monkeypatch.setattr(websockets, "connect", fake_connect)
        await client.connect()
        # Let both background tasks start and block, so cancellation (not a
        # fast normal return) is what the assertions observe.
        await asyncio.sleep(0)
        reader, heartbeat = client._reader_task, client._heartbeat_task

        await client.disconnect()

        assert reader.done() and reader.cancelled()
        assert heartbeat.done() and heartbeat.cancelled()
        assert client._reader_task is None
        assert client._heartbeat_task is None

    asyncio.run(body())
