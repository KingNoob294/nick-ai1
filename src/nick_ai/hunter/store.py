from __future__ import annotations

from collections import deque
from threading import Lock

from .models import MarketEvent


class MarketEventStore:
    """Small bounded in-memory event buffer; persistence can be added later."""

    def __init__(self, max_events: int = 500) -> None:
        if max_events < 1:
            raise ValueError("max_events must be positive")
        self._events: deque[MarketEvent] = deque(maxlen=max_events)
        self._lock = Lock()

    def add(self, event: MarketEvent) -> None:
        with self._lock:
            self._events.append(event)

    def replace(self, event_id: str, replacement: MarketEvent) -> bool:
        """Replace an existing observation by ID without adding a duplicate."""
        with self._lock:
            for index, event in enumerate(self._events):
                if event.event_id == event_id:
                    self._events[index] = replacement
                    return True
        return False

    def latest(self, limit: int = 50) -> list[MarketEvent]:
        if not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500")
        with self._lock:
            return list(reversed(list(self._events)[-limit:]))

    def count(self) -> int:
        with self._lock:
            return len(self._events)
