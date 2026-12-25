from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MarketEvent(BaseModel):
    """Normalized, source-attributed market observation; never an order."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    event_id: str = Field(min_length=1, max_length=160)
    token_address: str = Field(min_length=1, max_length=128)
    name: str | None = Field(default=None, max_length=120)
    symbol: str | None = Field(default=None, max_length=32)
    market_data_status: Literal["pending", "complete", "partial", "unavailable"] = "pending"
    market_data_note: str | None = Field(default=None, max_length=240)
    source: str = Field(min_length=1, max_length=80)
    observed_at: datetime
    event_type: Literal["token_created", "trade", "snapshot"]
    price_usd: float | None = Field(default=None, ge=0)
    market_cap_usd: float | None = Field(default=None, ge=0)
    liquidity_usd: float | None = Field(default=None, ge=0)
    volume_5m_usd: float | None = Field(default=None, ge=0)
    tx_count_5m: int | None = Field(default=None, ge=0)

    @field_validator("observed_at")
    @classmethod
    def timestamp_must_be_timezone_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("observed_at must include a timezone")
        return value.astimezone(timezone.utc)
