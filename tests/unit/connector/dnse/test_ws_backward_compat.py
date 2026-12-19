"""AC-COMPAT: the 3.11 call paths keep working after the hardening.

These are duplicates of assertions that already live in the untouched
``test_websocket_protocol.py`` / ``test_subscribe_contract.py`` - on purpose.
When the WS code is split into ``ws_channels`` + ``ws_dispatch``, the old
entry points must still resolve from ``websocket``.
"""
from __future__ import annotations

import asyncio
import json

from vnbroker.connector.dnse.core.config import DNSEConfig
from vnbroker.connector.dnse.websocket import (
    CONTROL_ACTIONS,
    DNSEWebSocketClient,
    DNSEWebSocketError,
)


class _FakeWS:
    def __init__(self):
        self.sent = []

    async def send(self, message):
        self.sent.append(message)


def test_the_documented_import_surface_still_resolves():
    assert isinstance(CONTROL_ACTIONS, frozenset)
    assert issubclass(DNSEWebSocketError, RuntimeError)
    assert DNSEWebSocketClient.CHANNEL_ALIASES["trade"] == "tick"
    assert "quote" in DNSEWebSocketClient.CHANNELS


def test_config_constructor_keeps_its_positional_order():
    config = DNSEConfig("key", "secret", "https://example.test/")
    assert config.api_key == "key"
    assert config.api_secret == "secret"
    assert config.base_url == "https://example.test"
    assert config.timeout_seconds == 30.0


def test_subscribe_wire_payload_is_unchanged():
    async def body():
        client = DNSEWebSocketClient(
            DNSEConfig(api_key="k", api_secret="s"), encoding="json"
        )
        fake = _FakeWS()
        client._ws = fake
        client._authenticated.set()
        await client.subscribe(["trade", "quote"], ["acb", "vnm"])
        assert [json.loads(m) for m in fake.sent] == [
            {
                "action": "subscribe",
                "channels": [
                    {"name": "tick.G1.json", "symbols": ["ACB", "VNM"]},
                    {"name": "top_price.G1.json", "symbols": ["ACB", "VNM"]},
                ],
            }
        ]

    asyncio.run(body())


def test_channel_helpers_are_still_callable_on_the_client():
    client = DNSEWebSocketClient(DNSEConfig(api_key="k", api_secret="s"))
    assert client._channel_name(
        "trade", board_id="G1", resolution=None, market_index=None, product_group_id=None
    ) == "tick.G1.json"
    assert client._normalise_symbols(["vnm"]) == ["VNM"]


def test_validate_subscription_args_is_still_reachable():
    import pytest

    with pytest.raises(TypeError):
        DNSEWebSocketClient._validate_subscription_args(
            {"quote": ["ACB"]}, None, caller="subscribe"
        )
