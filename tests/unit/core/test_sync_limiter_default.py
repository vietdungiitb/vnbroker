"""R3: the sync rate limiter stays OFF by default.

Turning it on by default would throttle every sync consumer (300 RPM = 5
req/s) without a measured requirement, and the async path already throttles
through the shared provider limiter. Opt-in is the documented behaviour.
"""
from __future__ import annotations


def test_the_sync_limiter_is_disabled_by_default(monkeypatch):
    from vnbroker.core.utils import client as client_module

    monkeypatch.setattr(client_module, "_rate_limiter", None)
    assert client_module.get_rate_limiter() is None


def test_configure_rate_limiter_enables_it(monkeypatch):
    from vnbroker.core.utils import client as client_module

    monkeypatch.setattr(client_module, "_rate_limiter", None)
    client_module.configure_rate_limiter(5)
    limiter = client_module.get_rate_limiter()
    assert limiter is not None
    assert limiter.rate == 5


def test_send_request_does_not_throttle_when_the_limiter_is_off(monkeypatch):
    from vnbroker.core.utils import client as client_module

    monkeypatch.setattr(client_module, "_rate_limiter", None)

    def forbidden(*args, **kwargs):  # pragma: no cover - only runs on regression
        raise AssertionError("provider limiter must not be touched while disabled")

    monkeypatch.setattr(client_module, "get_provider_limiter", forbidden)
    monkeypatch.setattr(
        client_module, "send_request_direct", lambda *a, **k: {"ok": True}
    )
    assert client_module.send_request("https://example.com", {}) == {"ok": True}
