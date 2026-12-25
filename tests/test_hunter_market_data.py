from datetime import datetime, timezone

from nick_ai.hunter import market_data
from nick_ai.hunter.models import MarketEvent


def event():
    return MarketEvent(
        event_id="dex-1", token_address="mint-1", source="pumpportal_unofficial",
        observed_at=datetime.now(timezone.utc), event_type="token_created",
    )


def test_dex_screener_maps_only_explicit_usd_metrics(monkeypatch):
    def fake_get(url, **kwargs):
        assert "/token-pairs/v1/solana/mint-1" in url
        return [{
            "baseToken": {"address": "mint-1", "symbol": "TOK"},
            "priceUsd": "0.025",
            "marketCap": 250000,
            "fdv": 900000,
            "liquidity": {"usd": 12000},
            "volume": {"m5": 1800, "h24": 40000},
            "txns": {"m5": {"buys": 12, "sells": 8}},
        }]
    monkeypatch.setattr(market_data, "_get_json", fake_get)
    enriched = market_data.enrich_market_event(event())
    assert enriched.price_usd == 0.025
    assert enriched.market_cap_usd == 250000
    assert enriched.liquidity_usd == 12000
    assert enriched.volume_5m_usd == 1800
    assert enriched.tx_count_5m == 20
    assert enriched.source.endswith("+dexscreener")


def test_dex_screener_never_substitutes_fdv_for_market_cap(monkeypatch):
    monkeypatch.setattr(market_data, "_get_json", lambda *a, **k: [{
        "baseToken": {"address": "mint-1"}, "fdv": 123456,
        "liquidity": {"usd": 2000},
    }])
    enriched = market_data.enrich_market_event(event())
    assert enriched.market_cap_usd is None
    assert enriched.liquidity_usd == 2000


def test_geckoterminal_is_used_when_dex_has_no_pool(monkeypatch):
    calls = []
    def fake_get(url, **kwargs):
        calls.append(url)
        if "dexscreener" in url:
            return []
        return {"data": [{"attributes": {
            "base_token_price_usd": "0.5",
            "market_cap_usd": "50000",
            "reserve_in_usd": "6000",
            "volume_usd": {"m5": "300"},
            "transactions": {"m5": {"buys": 3, "sells": 2}},
        }}]}
    monkeypatch.setattr(market_data, "_get_json", fake_get)
    enriched = market_data.enrich_market_event(event())
    assert len(calls) == 2
    assert enriched.price_usd == 0.5
    assert enriched.liquidity_usd == 6000
    assert enriched.volume_5m_usd == 300
    assert enriched.tx_count_5m == 5
    assert enriched.source.endswith("+geckoterminal")


def test_provider_failure_preserves_unknown_metrics(monkeypatch):
    def fail(*args, **kwargs):
        raise OSError("offline")
    monkeypatch.setattr(market_data, "_get_json", fail)
    original = event()
    enriched = market_data.enrich_market_event(original)
    assert enriched == original
    assert enriched.price_usd is None


def test_provider_throttle_enforces_minimum_interval(monkeypatch):
    market_data._LAST_REQUEST_AT.clear()
    clock = iter([10.0, 10.0, 10.0, 10.0])
    sleeps = []
    monkeypatch.setattr(market_data.time, "monotonic", lambda: next(clock))
    monkeypatch.setattr(market_data.time, "sleep", sleeps.append)
    market_data._throttle("test-provider", 0.25)
    market_data._throttle("test-provider", 0.25)
    assert sleeps == [0.25]
    market_data._LAST_REQUEST_AT.pop("test-provider", None)
