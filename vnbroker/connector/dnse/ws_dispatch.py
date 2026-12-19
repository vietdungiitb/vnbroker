"""Bounded FIFO dispatch queue for DNSE WebSocket data frames.

The reader loop must never await a user handler: a slow handler used to
block reading, so the server's PING went unanswered and the connection was
closed with 1008 even though the socket was healthy. Frames are queued and a
single consumer task runs them in order; a full queue drops and counts.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Callable, Dict, Optional, Tuple

logger = logging.getLogger(__name__)

#: Bounded on purpose: an unbounded queue turns a slow handler into a memory
#: leak, and dropping is visible through :attr:`MessageDispatcher.dropped`.
DISPATCH_QUEUE_MAXSIZE = 1000

Handler = Callable[[str, Dict[str, Any]], Any]


class MessageDispatcher:
    """Run data frames through one handler from a bounded FIFO queue.

    Args:
        handler_getter: Read the current handler at consume time, so the
            legacy ``client._message_handler = ...`` assignment keeps working.
        maxsize: Queue bound (default :data:`DISPATCH_QUEUE_MAXSIZE`).
    """

    def __init__(
        self,
        handler_getter: Callable[[], Optional[Handler]],
        maxsize: int = DISPATCH_QUEUE_MAXSIZE,
    ) -> None:
        self._handler_getter = handler_getter
        self._queue: asyncio.Queue[Tuple[str, Dict[str, Any]]] = asyncio.Queue(
            maxsize=maxsize
        )
        self._task: Optional[asyncio.Task[None]] = None
        self._dropped = 0

    @property
    def dropped(self) -> int:
        """Frames discarded because the queue was full."""
        return self._dropped

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    def start(self) -> None:
        """Start the consumer task (idempotent)."""
        if self.running:
            return
        self._task = asyncio.create_task(self._consume())

    async def stop(self) -> None:
        """Cancel the consumer task (idempotent)."""
        task, self._task = self._task, None
        if task is None:
            return
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    def submit(self, channel: str, data: Dict[str, Any]) -> bool:
        """Queue one frame without ever blocking the reader.

        Returns:
            True when queued, False when the queue was full (the frame is
            dropped and :attr:`dropped` is incremented).
        """
        try:
            self._queue.put_nowait((channel, data))
        except asyncio.QueueFull:
            self._dropped += 1
            logger.warning(
                "DNSE WebSocket dispatch queue full; dropped frame "
                "(channel=%s, dropped=%d)",
                channel,
                self._dropped,
            )
            return False
        return True

    async def join(self) -> None:
        """Wait until every queued frame has been processed (tests/tools)."""
        await self._queue.join()

    async def _consume(self) -> None:
        while True:
            channel, data = await self._queue.get()
            try:
                handler = self._handler_getter()
                if handler is None:
                    continue
                result = handler(channel, data)
                # B4 constraint: sync handlers run directly, only coroutines
                # are awaited - never force every handler to be async.
                if asyncio.iscoroutine(result):
                    await result
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception(
                    "DNSE WebSocket handler failed for channel %s", channel
                )
            finally:
                self._queue.task_done()
