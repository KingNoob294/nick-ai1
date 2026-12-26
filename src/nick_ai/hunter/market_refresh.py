"""Bounded retry scheduler for incomplete read-only market observations."""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass

from .market_data import enrich_market_event
from .models import MarketEvent
from .store import MarketEventStore

LOGGER = logging.getLogger(__name__)
METRIC_FIELDS = (
    "price_usd",
    "market_cap_usd",
    "liquidity_usd",
    "volume_5m_usd",
    "tx_count_5m",
)


@dataclass
class RetryState:
    attempts: int = 0
    next_retry_at: float = 0.0


def is_market_data_incomplete(event: MarketEvent) -> bool:
    return any(getattr(event, field) is None for field in METRIC_FIELDS)


async def refresh_incomplete_events_once(
    event_store: MarketEventStore,
    retry_state: dict[str, RetryState],
    *,
    now: float | None = None,
    batch_size: int = 5,
    max_attempts: int = 5,
    enrich=enrich_market_event,
) -> int:
    """Retry a bounded batch of incomplete events and replace them in place."""
    current_time = time.monotonic() if now is None else now
    refreshed_count = 0
    processed = 0
    active_ids: set[str] = set()

    for event in event_store.latest(500):
        active_ids.add(event.event_id)
        if not is_market_data_incomplete(event):
            retry_state.pop(event.event_id, None)
            continue
        state = retry_state.setdefault(event.event_id, RetryState())
        if state.attempts >= max_attempts or current_time < state.next_retry_at:
            continue
        if processed >= batch_size:
            break

        processed += 1
        try:
            updated = await asyncio.to_thread(enrich, event)
            if updated != event and event_store.replace(event.event_id, updated):
                refreshed_count += 1
        except Exception:
            LOGGER.warning("Scheduled market-data refresh failed", exc_info=True)

        state.attempts += 1
        # Retry waits 60s, then 2, 4 and 8 minutes; five attempts total.
        delay = min(60 * (2 ** (state.attempts - 1)), 480)
        state.next_retry_at = current_time + delay

    # Keep retry metadata bounded to the events still present in the store.
    for event_id in list(retry_state):
        if event_id not in active_ids:
            retry_state.pop(event_id, None)
    return refreshed_count


async def run_market_refresh_loop(
    event_store: MarketEventStore,
    stop_event: asyncio.Event,
    *,
    interval_seconds: float = 30.0,
    batch_size: int = 5,
) -> None:
    """Periodically retry missing metrics without blocking the WebSocket loop."""
    retry_state: dict[str, RetryState] = {}
    while not stop_event.is_set():
        await refresh_incomplete_events_once(
            event_store, retry_state, batch_size=batch_size
        )
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval_seconds)
        except asyncio.TimeoutError:
            pass
