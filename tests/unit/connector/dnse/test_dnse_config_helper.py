"""W6: DNSEConfig.from_env + documented wire format."""
from __future__ import annotations

import pytest

from vnbroker.connector.dnse.core.config import DNSEConfig
from vnbroker.connector.dnse.websocket import DNSEWebSocketClient


def test_from_env_reads_the_three_documented_variables(monkeypatch):
    monkeypatch.setenv("DNSE_API_KEY", "env-key")
    monkeypatch.setenv("DNSE_API_SECRET", "env-secret")
    monkeypatch.setenv("DNSE_BASE_URL", "https://example.test/")
    config = DNSEConfig.from_env()
    assert config.api_key == "env-key"
    assert config.api_secret == "env-secret"
    assert config.base_url == "https://example.test"


def test_from_env_without_base_url_uses_the_default(monkeypatch):
    monkeypatch.setenv("DNSE_API_KEY", "env-key")
    monkeypatch.setenv("DNSE_API_SECRET", "env-secret")
    monkeypatch.delenv("DNSE_BASE_URL", raising=False)
    config = DNSEConfig.from_env()
    assert config.base_url == DNSEConfig("k", "s").base_url


def test_from_env_names_the_missing_variable(monkeypatch):
    monkeypatch.delenv("DNSE_API_KEY", raising=False)
    monkeypatch.setenv("DNSE_API_SECRET", "env-secret")
    with pytest.raises(ValueError, match="DNSE_API_KEY"):
        DNSEConfig.from_env()

    monkeypatch.setenv("DNSE_API_KEY", "env-key")
    monkeypatch.delenv("DNSE_API_SECRET", raising=False)
    with pytest.raises(ValueError, match="DNSE_API_SECRET"):
        DNSEConfig.from_env()


def test_from_env_rejects_blank_values(monkeypatch):
    monkeypatch.setenv("DNSE_API_KEY", "   ")
    monkeypatch.setenv("DNSE_API_SECRET", "env-secret")
    with pytest.raises(ValueError, match="DNSE_API_KEY"):
        DNSEConfig.from_env()


def test_config_documents_its_attributes():
    doc = DNSEConfig.__doc__ or ""
    assert "Attributes:" in doc
    for attribute in (
        "api_key",
        "api_secret",
        "base_url",
        "api_version",
        "timeout_seconds",
    ):
        assert attribute in doc, f"DNSEConfig docstring does not document {attribute}"


def test_wire_name_examples_are_documented_on_subscribe():
    doc = DNSEWebSocketClient.subscribe.__doc__ or ""
    for example in ("tick.G1.json", "top_price.G1.json", "ohlc.1.json"):
        assert example in doc, f"subscribe() docstring is missing the example {example}"
    assert "symbols" in doc


def test_a_colon_shaped_channel_is_rejected_with_the_correct_format():
    client = DNSEWebSocketClient(DNSEConfig(api_key="k", api_secret="s"))
    with pytest.raises(ValueError, match=r"tick\.G1\.json"):
        client._channel_name(
            "tick:G1:VNM",
            board_id="G1",
            resolution=None,
            market_index=None,
            product_group_id=None,
        )
