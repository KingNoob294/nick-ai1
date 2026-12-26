"""Read-only PumpPortal new-token WebSocket stream with bounded reconnects."""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

import websockets

from .pumpportal import PumpPortalPayloadError, parse_new_token
from .store import MarketEventStore
from .market_data import enrich_market_event

LOGGER = logging.getLogger(__name__)
PUMPPORTAL_WS_URL = "wss://pumpportal.fun/api/data"


async def run_new_token_stream(
    event_store: MarketEventStore,
    stop_event: asyncio.Event,
    status_callback: Callable[[str, datetime | None], None],
    *,
    connect: Callable[..., Any] | None = None,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> None:
    """Subscribe to new token announcements; never submit trades or wallet actions.

    Reconnects use capped exponential backoff. Invalid upstream messages are
    discarded, and no SOL-denominated values are converted to USD.
    """
    websocket_connect = connect or websockets.connect
    backoff_seconds = 1
    while not stop_event.is_set():
        status_callback("connecting", None)
        try:
            async with websocket_connect(
                PUMPPORTAL_WS_URL,
                ping_interval=20,
                ping_timeout=20,
                close_timeout=10,
            ) as websocket:
                await websocket.send(json.dumps({"method": "subscribeNewToken"}))
                status_callback("connected", None)
                backoff_seconds = 1
                async for raw_message in websocket:
                    if stop_event.is_set():
                        break
                    try:
                        payload = json.loads(raw_message)
                        event = parse_new_token(payload, datetime.now(timezone.utc))
                    except (json.JSONDecodeError, PumpPortalPayloadError, TypeError, ValueError):
                        LOGGER.debug("Ignoring invalid PumpPortal message")
                        continue
                    try:
                        event = await asyncio.to_thread(enrich_market_event, event)
                    except Exception:
                        LOGGER.warning("Market-data enrichment failed; retaining token identity only", exc_info=True)
                    event_store.add(event)
                    status_callback("connected", event.observed_at)
        except asyncio.CancelledError:
            raise
        except Exception:
            LOGGER.warning("PumpPortal stream disconnected; retrying", exc_info=True)
            status_callback("disconnected", None)

        if stop_event.is_set():
            break
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=backoff_seconds)
        except asyncio.TimeoutError:
            pass
        backoff_seconds = min(backoff_seconds * 2, 30)

    status_callback("disconnected", None)
