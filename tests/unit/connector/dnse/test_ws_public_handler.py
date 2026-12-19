"""W1: public callback API for the DNSE WebSocket client.

The consumer (vninvest) had to ``setattr(client, "_message_handler", ...)``
because there was no public hook. These tests pin the public surface while
proving the old paths keep working.
"""
from __future__ import annotations

import asyncio
import inspect

import pytest

from vnbroker.connector.dnse.core.config import DNSEConfig
from vnbroker.connector.dnse.websocket import DNSEWebSocketClient

from .ws_fakes import FakeWS


def make_client(**kwargs) -> DNSEWebSocketClient:
    return DNSEWebSocketClient(
        DNSEConfig(api_key="ak-test", api_secret="sk-test"), **kwargs
    )


def _connected(client: DNSEWebSocketClient) -> FakeWS:
    fake = FakeWS()
    client._ws = fake
    client._authenticated.set()
    return fake


def test_on_message_is_a_keyword_only_constructor_parameter():
    parameter = inspect.signature(DNSEWebSocketClient.__init__).parameters["on_message"]
    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
    assert parameter.default is None


def test_on_message_receives_data_frames():
    async def body():
        seen = []
        client = make_client(
            on_message=lambda channel, data: seen.append((channel, data))
        )
        _connected(client)
        await client._handle_message({"T": 4, "symbol": "ACB"})
        assert seen == [("4", {"T": 4, "symbol": "ACB"})]

    asyncio.run(body())


def test_set_message_handler_replaces_the_callback():
    async def body():
        seen_a, seen_b = [], []
        client = make_client(on_message=lambda channel, data: seen_a.append(channel))
        _connected(client)
        client.set_message_handler(lambda channel, data: seen_b.append(channel))
        await client._handle_message({"T": 4})
        assert seen_a == []
        assert seen_b == ["4"]

    asyncio.run(body())


def test_set_message_handler_none_removes_the_callback():
    async def body():
        seen = []
        client = make_client(on_message=lambda channel, data: seen.append(channel))
        _connected(client)
        client.set_message_handler(None)
        await client._handle_message({"T": 4})
        assert seen == []

    asyncio.run(body())


def test_legacy_setattr_still_routes_frames():
    async def body():
        seen = []
        client = make_client()
        _connected(client)
        client._message_handler = lambda channel, data: seen.append(channel)
        await client._handle_message({"T": 15})
        assert seen == ["15"]

    asyncio.run(body())


def test_legacy_run_handler_still_routes_frames():
    async def body():
        seen = []
        client = make_client()
        _connected(client)
        client._running = True
        runner = asyncio.create_task(client.run(lambda channel, data: seen.append(channel)))
        await asyncio.sleep(0.05)
        await client._handle_message({"T": 4})
        client._running = False
        await runner
        assert seen == ["4"]

    asyncio.run(body())


def test_async_handler_is_awaited():
    async def body():
        seen = []

        async def handler(channel, data):
            await asyncio.sleep(0)
            seen.append(channel)

        client = make_client(on_message=handler)
        _connected(client)
        await client._handle_message({"T": 4})
        assert seen == ["4"]

    asyncio.run(body())


def test_frames_without_a_T_field_are_still_dropped():
    async def body():
        seen = []
        client = make_client(on_message=lambda channel, data: seen.append(channel))
        _connected(client)
        await client._handle_message({"symbol": "ACB"})
        assert seen == []

    asyncio.run(body())


if __name__ == "__main__":  # pragma: no cover
    pytest.main([__file__, "-v"])
