"""R1: one pooled requests.Session per DNSEHttpClient + X-RateLimit-* exposure.

Everything runs against fake Session/response objects - no network, no
credentials. ``http_client``'s ``requests`` module is replaced by a shim that
raises on any network attempt, so a regression fails loudly instead of
silently reaching the provider.
"""
from __future__ import annotations

import types

import pytest
import requests as real_requests
from requests.adapters import HTTPAdapter

from vnbroker.connector.dnse.client import DNSEClient
from vnbroker.connector.dnse.core.config import DNSEConfig
from vnbroker.connector.dnse.core.errors import DNSERateLimitError
from vnbroker.connector.dnse.core.http_client import DNSEHttpClient

HTTP_CLIENT_REQUESTS = "vnbroker.connector.dnse.core.http_client.requests"


def _forbid_network(monkeypatch, *, session=None):
    """Replace http_client's requests module with a network-proof shim."""

    def forbidden(*args, **kwargs):
        raise AssertionError("unit test attempted a real HTTP request")

    shim = types.SimpleNamespace(
        Session=session or forbidden,
        request=forbidden,
        RequestException=real_requests.RequestException,
    )
    monkeypatch.setattr(HTTP_CLIENT_REQUESTS, shim)
    return shim


class FakeResponse:
    def __init__(self, status_code=200, payload=None, headers=None, text=None):
        self.status_code = status_code
        self._payload = {"ok": True} if payload is None else payload
        self.headers = headers or {}
        self.text = '{"ok": true}' if text is None else text

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, response=None):
        self.response = response or FakeResponse()
        self.calls = []
        self.mounted = []
        self.closed = False

    def mount(self, prefix, adapter):
        self.mounted.append((prefix, adapter))

    def request(self, **kwargs):
        self.calls.append(kwargs)
        return self.response

    def close(self):
        self.closed = True


# ------------------------------------------------------------- session reuse
def test_two_requests_reuse_one_session(monkeypatch):
    _forbid_network(monkeypatch)
    http = DNSEHttpClient(DNSEConfig(api_key="k", api_secret="s"))
    session = FakeSession()
    http._session = session

    http.request("GET", "/market/quotes")
    http.request("GET", "/market/quotes")

    assert len(session.calls) == 2


def test_the_session_is_created_once_and_mounts_a_pooled_adapter(monkeypatch):
    created = []

    def session_factory():
        session = FakeSession()
        created.append(session)
        return session

    _forbid_network(monkeypatch, session=session_factory)
    http = DNSEHttpClient(DNSEConfig(api_key="k", api_secret="s"))

    http.request("GET", "/market/quotes")
    http.request("GET", "/market/quotes")

    assert len(created) == 1, "each request must not build a new connection pool"
    assert len(created[0].calls) == 2

    mounted = dict(created[0].mounted)
    assert set(mounted) == {"http://", "https://"}
    adapter = mounted["https://"]
    assert isinstance(adapter, HTTPAdapter)
    assert adapter._pool_connections == 10
    assert adapter._pool_maxsize == 20


def test_get_session_supports_instances_built_with___new__():
    """R8: test_write_gate_layer builds DNSEHttpClient via __new__."""
    http = DNSEHttpClient.__new__(DNSEHttpClient)
    http._config = DNSEConfig(api_key="k", api_secret="s")
    http._write_enabled = False
    assert http.last_rate_limit == {}
    session = http._get_session()
    assert session is http._get_session()
    http.close()


def test_close_closes_the_session_and_is_idempotent():
    http = DNSEHttpClient(DNSEConfig(api_key="k", api_secret="s"))
    http._session = FakeSession()
    session = http._session
    http.close()
    assert session.closed
    http.close()


# ------------------------------------------------------------ rate-limit map
def test_last_rate_limit_reads_the_three_headers(monkeypatch):
    _forbid_network(monkeypatch)
    http = DNSEHttpClient(DNSEConfig(api_key="k", api_secret="s"))
    http._session = FakeSession(
        FakeResponse(
            headers={
                "X-RateLimit-Limit": "300",
                "X-RateLimit-Remaining": "299",
                "X-RateLimit-Reset": "1760000000",
            }
        )
    )
    http.request("GET", "/market/quotes")
    assert http.last_rate_limit == {
        "X-RateLimit-Limit": "300",
        "X-RateLimit-Remaining": "299",
        "X-RateLimit-Reset": "1760000000",
    }


def test_last_rate_limit_returns_a_copy(monkeypatch):
    _forbid_network(monkeypatch)
    http = DNSEHttpClient(DNSEConfig(api_key="k", api_secret="s"))
    http._session = FakeSession(FakeResponse(headers={"X-RateLimit-Limit": "300"}))
    http.request("GET", "/market/quotes")
    http.last_rate_limit["X-RateLimit-Limit"] = "0"
    assert http.last_rate_limit["X-RateLimit-Limit"] == "300"


def test_missing_headers_leave_keys_absent_without_keyerror(monkeypatch):
    _forbid_network(monkeypatch)
    http = DNSEHttpClient(DNSEConfig(api_key="k", api_secret="s"))
    http._session = FakeSession(FakeResponse(headers={"X-RateLimit-Limit": "300"}))
    http.request("GET", "/market/quotes")
    assert http.last_rate_limit == {"X-RateLimit-Limit": "300"}
    assert "X-RateLimit-Remaining" not in http.last_rate_limit


def test_error_response_still_updates_the_rate_limit_map(monkeypatch):
    _forbid_network(monkeypatch)
    http = DNSEHttpClient(DNSEConfig(api_key="k", api_secret="s"))
    http._session = FakeSession(
        FakeResponse(
            status_code=429,
            payload={"message": "slow down"},
            headers={"X-RateLimit-Remaining": "0"},
            text='{"message": "slow down"}',
        )
    )
    with pytest.raises(DNSERateLimitError):
        http.request("GET", "/market/quotes")
    assert http.last_rate_limit == {"X-RateLimit-Remaining": "0"}


# ------------------------------------------------------------- DNSEClient
def test_dnse_client_exposes_last_rate_limit(monkeypatch):
    _forbid_network(monkeypatch)
    client = DNSEClient(api_key="k", api_secret="s")
    client._http._session = FakeSession(
        FakeResponse(headers={"X-RateLimit-Limit": "300"})
    )
    client._http.request("GET", "/market/quotes")
    assert client.last_rate_limit == {"X-RateLimit-Limit": "300"}


def test_dnse_client_close_closes_the_http_session():
    client = DNSEClient(api_key="k", api_secret="s")
    client._http._session = FakeSession()
    session = client._http._session
    client.close()
    assert session.closed
    client.close()
