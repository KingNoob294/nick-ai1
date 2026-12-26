"""Free, read-only Solana market-data enrichment for HUNTER AI.

DEX Screener is queried first. GeckoTerminal is a low-frequency fallback.
Only explicitly documented USD fields are mapped; FDV is never substituted
for market capitalization and missing metrics remain None.
"""
from __future__ import annotations

import json
import logging
import time
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from .models import MarketEvent

LOGGER = logging.getLogger(__name__)
_RATE_LOCK = Lock()
_LAST_REQUEST_AT: dict[str, float] = {}
USER_AGENT = "NickAI-Hunter/0.1 (+read-only market research)"
DEX_BASE = "https://api.dexscreener.com"
GECKO_BASE = "https://api.geckoterminal.com/api/v2"


def _get_json(url: str, *, timeout: float = 5.0, accept: str = "application/json") -> object:
    request = Request(url, headers={"Accept": accept, "User-Agent": USER_AGENT})
    with urlopen(request, timeout=timeout) as response:
        if response.status != 200:
            raise ValueError(f"market provider returned HTTP {response.status}")
        return json.loads(response.read().decode("utf-8"))


def _number(value: object) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if result >= 0 else None


def _integer(value: object) -> int | None:
    number = _number(value)
    return int(number) if number is not None and number.is_integer() else None


def _sum_txns(value: object) -> int | None:
    if not isinstance(value, dict):
        return None
    buys, sells = _integer(value.get("buys")), _integer(value.get("sells"))
    if buys is None or sells is None:
        return None
    return buys + sells


def _throttle(provider: str, minimum_interval: float) -> None:
    """Serialize calls and stay below each provider public rate limit."""
    with _RATE_LOCK:
        now = time.monotonic()
        wait = minimum_interval - (now - _LAST_REQUEST_AT.get(provider, 0.0))
        if wait > 0:
            time.sleep(wait)
        _LAST_REQUEST_AT[provider] = time.monotonic()


def _dex_snapshot(mint: str) -> dict | None:
    _throttle("dexscreener", 0.21)
    payload = _get_json(f"{DEX_BASE}/token-pairs/v1/solana/{quote(mint, safe='')}")
    if not isinstance(payload, list):
        return None
    # Match the actual mint as the base token; never select a pair by ticker.
    pairs = [
        pair for pair in payload
        if isinstance(pair, dict)
        and isinstance(pair.get("baseToken"), dict)
        and pair["baseToken"].get("address") == mint
    ]
    if not pairs:
        return None
    def liquidity_of(pair: dict) -> float:
        liquidity = pair.get("liquidity")
        return (_number(liquidity.get("usd")) or 0) if isinstance(liquidity, dict) else 0

    pairs.sort(key=liquidity_of, reverse=True)
    pair = pairs[0]
    volume = pair.get("volume") if isinstance(pair.get("volume"), dict) else {}
    txns = pair.get("txns") if isinstance(pair.get("txns"), dict) else {}
    return {
        "name": pair["baseToken"].get("name"),
        "symbol": pair["baseToken"].get("symbol"),
        "price_usd": _number(pair.get("priceUsd")),
        "market_cap_usd": _number(pair.get("marketCap")),
        "liquidity_usd": _number((pair.get("liquidity") or {}).get("usd")),
        "volume_5m_usd": _number(volume.get("m5")),
        "tx_count_5m": _sum_txns(txns.get("m5")),
        "source": "dexscreener",
    }


def _gecko_snapshot(mint: str) -> dict | None:
    # GeckoTerminal public API is approximately 10 requests/minute.
    _throttle("geckoterminal", 6.1)
    url = f"{GECKO_BASE}/networks/solana/tokens/{quote(mint, safe='')}/pools"
    payload = _get_json(url, accept="application/json;version=20230203")
    pools = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(pools, list) or not pools:
        return None
    candidates = []
    for item in pools:
        attrs = item.get("attributes") if isinstance(item, dict) else None
        if isinstance(attrs, dict):
            candidates.append(attrs)
    if not candidates:
        return None
    candidates.sort(key=lambda attrs: _number(attrs.get("reserve_in_usd")) or 0, reverse=True)
    attrs = candidates[0]
    volume = attrs.get("volume_usd") if isinstance(attrs.get("volume_usd"), dict) else {}
    transactions = attrs.get("transactions") if isinstance(attrs.get("transactions"), dict) else {}
    m5 = transactions.get("m5") if isinstance(transactions.get("m5"), dict) else {}
    return {
        "price_usd": _number(attrs.get("base_token_price_usd")),
        "market_cap_usd": _number(attrs.get("market_cap_usd")),
        "liquidity_usd": _number(attrs.get("reserve_in_usd")),
        "volume_5m_usd": _number(volume.get("m5")),
        "tx_count_5m": _sum_txns(m5),
        "source": "geckoterminal",
    }


def enrich_market_event(event: MarketEvent) -> MarketEvent:
    """Enrich an event using one provider's pool snapshot only.

    Once an event has a provider provenance marker, refreshes stay on that
    provider. GeckoTerminal is a fallback only for events with no prior
    provider data and no matching DEX Screener pool.
    """
    snapshots: list[dict] = []
    metric_keys = ("price_usd", "market_cap_usd", "liquidity_usd", "volume_5m_usd", "tx_count_5m")
    has_existing_metrics = any(getattr(event, key) is not None for key in metric_keys)
    preferred_provider = (
        "geckoterminal" if "geckoterminal" in event.source and "dexscreener" not in event.source
        else "dexscreener" if "dexscreener" in event.source
        else None
    )

    if preferred_provider == "geckoterminal":
        try:
            gecko = _gecko_snapshot(event.token_address)
            if gecko:
                snapshots.append(gecko)
        except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError, OSError):
            LOGGER.info("GeckoTerminal refresh failed; preserving prior metrics", exc_info=True)
    else:
        try:
            dex = _dex_snapshot(event.token_address)
            if dex:
                snapshots.append(dex)
        except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError, OSError):
            LOGGER.info("DEX Screener lookup failed; preserving unknown metrics", exc_info=True)

    # Never switch provider for an event after a partial snapshot exists.
    # Only use GeckoTerminal as the initial fallback when no provider metrics
    # have previously been attached to this event.
    if not snapshots and preferred_provider is None and not has_existing_metrics:
        try:
            gecko = _gecko_snapshot(event.token_address)
            if gecko:
                snapshots.append(gecko)
        except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError, OSError):
            LOGGER.info("GeckoTerminal lookup failed; preserving unknown metrics", exc_info=True)

    # Use one provider snapshot for pool-sensitive metrics. Existing event
    # values always win, and provider provenance records the selected source.
    merged: dict[str, object] = {}
    providers: list[str] = []
    for snapshot in snapshots:
        provider = str(snapshot.get("source", ""))
        if provider and provider not in providers:
            providers.append(provider)
        for key in metric_keys:
            if merged.get(key) is None and snapshot.get(key) is not None:
                merged[key] = snapshot[key]

    changes = {
        key: value
        for key, value in merged.items()
        if getattr(event, key) is None
    }
    # Metadata is sourced only from a pair matched by the exact mint address.
    for key in ("name", "symbol"):
        value = next((snapshot.get(key) for snapshot in snapshots if snapshot.get(key)), None)
        if getattr(event, key) is None and isinstance(value, str) and value.strip():
            changes[key] = value.strip()[:120 if key == "name" else 32]

    final_values = {key: changes.get(key, getattr(event, key)) for key in metric_keys}
    known_metrics = sum(value is not None for value in final_values.values())
    if known_metrics == len(metric_keys):
        data_status = "complete"
        data_note = "All tracked market metrics are available."
    elif known_metrics:
        data_status = "partial"
        data_note = "Some market metrics are available; missing fields remain unknown."
    else:
        data_status = "unavailable"
        data_note = "No usable market metrics returned. No pool, indexing delay, and provider failure cannot yet be distinguished."

    changes["market_data_status"] = data_status
    changes["market_data_note"] = data_note
    provenance = "+".join(providers)
    if not changes and event.market_data_status == data_status and event.market_data_note == data_note:
        return event
    return event.model_copy(update={
        "source": f"{event.source}+{provenance}" if provenance and provenance not in event.source else event.source,
        **changes,
    })
