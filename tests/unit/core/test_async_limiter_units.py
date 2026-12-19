"""R2: the async limiter takes tokens/second, not requests/minute.

``get_provider_limiter`` documents and implements ``rate`` as *tokens added
per second* (``rate_limiter.py``), but ``async_send_request`` passed
``Config.RATE_LIMIT_RPM`` straight in - a 60x-too-fast bucket. The unit is
pinned both by capture and by measuring the bucket.
"""
from __future__ import annotations

import asyncio
import time

from vnbroker.config import Config
from vnbroker.core.utils.rate_limiter import TokenBucketRateLimiter


def test_async_request_passes_rpm_as_tokens_per_second(monkeypatch):
    from vnbroker.core.utils import async_client

    captured = {}

    class DummyLimiter:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

    def fake_get_provider_limiter(provider, rate, capacity=None):
        captured["provider"] = provider
        captured["rate"] = rate
        return DummyLimiter()

    async def fake_send_with_retry(**kwargs):
        return {"ok": True}

    async def fake_get_client(proxy_url=None):
        return object()

    monkeypatch.setattr(async_client, "get_provider_limiter", fake_get_provider_limiter)
    monkeypatch.setattr(async_client, "_send_with_retry", fake_send_with_retry)
    monkeypatch.setattr(async_client.async_client_mgr, "get_client", fake_get_client)

    result = asyncio.run(
        async_client.async_send_request(
            "https://example.com/market/quotes", {"accept": "application/json"}
        )
    )

    assert result == {"ok": True}
    assert captured["provider"] == "example.com"
    assert captured["rate"] == Config.RATE_LIMIT_RPM / 60.0


def test_token_bucket_rate_is_tokens_per_second():
    """rate=50 must mean 50 tokens/s: the second token costs ~0.02 s."""
    limiter = TokenBucketRateLimiter(rate=50, capacity=1)
    assert limiter.acquire(1.0) is True
    start = time.monotonic()
    limiter.wait(1.0)
    elapsed = time.monotonic() - start
    assert elapsed >= 0.015, (
        f"expected ~0.02s for one token at 50 tokens/s, measured {elapsed:.4f}s"
    )
    assert elapsed < 2.0
