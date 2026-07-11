"""In-process event bus for streaming agent activity to the UI over SSE.

One run == one contract analysis. Each run has a buffer of past events (so a
late SSE subscriber can replay) plus live subscriber queues. The orchestrator
publishes events; the SSE endpoint subscribes.
"""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class Event:
    type: str  # status | thought | clause | finding | summary | token | error | done
    message: str = ""
    agent: str | None = None  # legal | compliance | financial | classifier | executive | system
    phase: str | None = None
    data: dict[str, Any] | None = None
    ts: float = field(default_factory=lambda: time.time())
    seq: int | None = None  # monotonic order within a run (for replay/dedupe)

    def to_dict(self) -> dict:
        return asdict(self)


class _Run:
    def __init__(self) -> None:
        self.buffer: list[Event] = []
        self.subscribers: set[asyncio.Queue] = set()
        self.done: bool = False


class EventBus:
    def __init__(self) -> None:
        self._runs: dict[str, _Run] = {}

    def _run(self, run_id: str) -> _Run:
        return self._runs.setdefault(run_id, _Run())

    async def publish(self, run_id: str, event: Event) -> None:
        run = self._run(run_id)
        run.buffer.append(event)
        if event.type == "done" or event.type == "error":
            run.done = True
        for q in list(run.subscribers):
            await q.put(event)

    def publish_threadsafe(self, run_id: str, event: Event, loop: asyncio.AbstractEventLoop) -> None:
        asyncio.run_coroutine_threadsafe(self.publish(run_id, event), loop)

    async def subscribe(self, run_id: str, replay: bool = True) -> asyncio.Queue:
        run = self._run(run_id)
        q: asyncio.Queue = asyncio.Queue()
        # Replay buffered events first so a late subscriber sees full history.
        # Pass replay=False when the caller will replay from the database instead.
        if replay:
            for ev in run.buffer:
                await q.put(ev)
        run.subscribers.add(q)
        return q

    def unsubscribe(self, run_id: str, q: asyncio.Queue) -> None:
        run = self._runs.get(run_id)
        if run:
            run.subscribers.discard(q)

    def is_done(self, run_id: str) -> bool:
        run = self._runs.get(run_id)
        return bool(run and run.done)

    def force_done(self, run_id: str) -> None:
        """Mark a run terminal so SSE tail loops exit immediately."""
        run = self._runs.get(run_id)
        if run:
            run.done = True

    def reset_run(self, run_id: str) -> None:
        """Clear terminal state so a resumed or re-run analysis can stream again."""
        run = self._runs.get(run_id)
        if run:
            run.done = False


bus = EventBus()
