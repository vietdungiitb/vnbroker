"""Frame-level fake WebSocket transport for DNSE WS tests.

No network, no credentials. Mirrors the shape of the fake already used by
``test_websocket_protocol.py`` but adds the two things the lifecycle tests
need:

* ``recv()`` raises ``websockets.exceptions.ConnectionClosed`` once the
  socket is closed - the reader loop only reconnects because of that
  exception, so a fake that keeps yielding frames would test nothing.
* ``send_delay`` / ``send_error`` model a slow or failing pong without
  waiting the real 60 s ``PONG_DEADLINE_SECONDS``.
"""
from __future__ import annotations

import asyncio
import json
from typing import Any, List, Optional

from websockets.exceptions import ConnectionClosed

#: Queued marker that wakes a blocked ``recv()`` when ``close()`` runs.
_WAKE = object()


class FakeWS:
    """Minimal stand-in for a websockets connection."""

    def __init__(
        self,
        *,
        send_delay: float = 0.0,
        send_error: Optional[BaseException] = None,
    ) -> None:
        self.sent: List[Any] = []
        self.queue: asyncio.Queue = asyncio.Queue()
        self.closed = False
        self.close_calls = 0
        self.send_delay = send_delay
        self.send_error = send_error

    # -- transport -----------------------------------------------------
    async def send(self, raw: Any) -> None:
        if self.send_error is not None:
            raise self.send_error
        if self.send_delay:
            await asyncio.sleep(self.send_delay)
        if isinstance(raw, str):
            self.sent.append(json.loads(raw))
        else:
            self.sent.append(raw)

    async def recv(self) -> Any:
        if self.closed:
            raise ConnectionClosed(None, None)
        item = await self.queue.get()
        if item is _WAKE:
            raise ConnectionClosed(None, None)
        if isinstance(item, BaseException):
            raise item
        if self.closed:
            raise ConnectionClosed(None, None)
        return item

    async def close(self) -> None:
        self.closed = True
        self.close_calls += 1
        self.queue.put_nowait(_WAKE)

    # -- test controls -------------------------------------------------
    def push(self, message: Any) -> None:
        """Queue an inbound frame (dict -> JSON frame, str/exception as-is)."""
        if isinstance(message, dict):
            self.queue.put_nowait(json.dumps(message))
        else:
            self.queue.put_nowait(message)


class HandshakeFakeWS(FakeWS):
    """Fake server that plays ``welcome`` + ``auth_success`` on connect."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.push(
            {
                "action": "welcome",
                "session_id": "conn_test",
                "timestamp": 1750000000,
                "message": "authenticate",
            }
        )
        self.push(
            {
                "action": "auth_success",
                "rate_limit": {"messages_per_second": 100, "subscriptions_max": 100},
            }
        )
