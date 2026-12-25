"""Read-only PumpPortal payload normalization.

This module deliberately parses only documented token identity fields. It does
not infer USD prices, market caps, liquidity, or trade direction from unknown
payload fields.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from .models import MarketEvent


class PumpPortalPayloadError(ValueError):
    """Raised when an upstream message cannot be safely normalized."""


def parse_new_token(payload: dict[str, Any], observed_at: datetime) -> MarketEvent:
    """Normalize a PumpPortal new-token message into a source-attributed event."""
    if not isinstance(payload, dict):
        raise PumpPortalPayloadError("message must be a JSON object")

    mint = payload.get("mint")
    if not isinstance(mint, str) or not mint.strip():
        raise PumpPortalPayloadError("message is missing a valid mint")

    signature = payload.get("signature")
    event_id = signature if isinstance(signature, str) and signature else f"pumpportal:{mint}:{observed_at.isoformat()}"

    name = payload.get("name")
    symbol = payload.get("symbol")
    return MarketEvent(
        event_id=event_id,
        token_address=mint,
        name=name if isinstance(name, str) else None,
        symbol=symbol if isinstance(symbol, str) else None,
        source="pumpportal_unofficial",
        observed_at=observed_at,
        event_type="token_created",
    )
