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
            "baseToken": {"address": "mint-1", "name": "Token Example", "symbol": "TOK"},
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
    assert enriched.name == "Token Example"
    assert enriched.symbol == "TOK"
    assert enriched.market_data_status == "complete"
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
    assert enriched.price_usd is None
    assert enriched.market_data_status == "unavailable"
    assert "cannot yet be distinguished" in enriched.market_data_note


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


def test_store_replace_updates_event_without_duplicate():
    from nick_ai.hunter.store import MarketEventStore
    store = MarketEventStore()
    original = event()
    store.add(original)
    updated = original.model_copy(update={"price_usd": 0.01})
    assert store.replace(original.event_id, updated)
    assert store.count() == 1
    assert store.latest(1)[0].price_usd == 0.01

def test_scheduled_refresh_retries_incomplete_event_and_replaces_it():
    import asyncio
    from nick_ai.hunter.market_refresh import refresh_incomplete_events_once
    from nick_ai.hunter.store import MarketEventStore
    store = MarketEventStore()
    original = event()
    store.add(original)
    state = {}
    def fake_enrich(item):
        return item.model_copy(update={"price_usd": 0.02})
    refreshed = asyncio.run(refresh_incomplete_events_once(store, state, now=100.0, enrich=fake_enrich))
    assert refreshed == 1
    assert store.count() == 1
    assert store.latest(1)[0].price_usd == 0.02
    assert state[original.event_id].attempts == 1
    refreshed = asyncio.run(refresh_incomplete_events_once(store, state, now=120.0, enrich=fake_enrich))
    assert refreshed == 0
    assert state[original.event_id].attempts == 1

def test_refresh_scheduler_stops_retrying_complete_event():
    import asyncio
    from nick_ai.hunter.market_refresh import refresh_incomplete_events_once
    from nick_ai.hunter.store import MarketEventStore
    store = MarketEventStore()
    complete = event().model_copy(update={"price_usd": 1.0, "market_cap_usd": 2.0, "liquidity_usd": 3.0, "volume_5m_usd": 4.0, "tx_count_5m": 5})
    store.add(complete)
    state = {}
    refreshed = asyncio.run(refresh_incomplete_events_once(store, state, now=100.0, enrich=lambda item: item))
    assert refreshed == 0
    assert complete.event_id not in state

def test_gecko_does_not_mix_pool_metrics_when_dex_returns_partial_snapshot(monkeypatch):
    calls = []
    def fake_get(url, **kwargs):
        calls.append(url)
        if "dexscreener" in url:
            return [{
                "baseToken": {"address": "mint-1"},
                "priceUsd": "0.25",
                "liquidity": {"usd": 1500},
            }]
        return {"data": [{"attributes": {
            "base_token_price_usd": "0.20",
            "market_cap_usd": "45000",
            "reserve_in_usd": "9000",
            "volume_usd": {"m5": "700"},
            "transactions": {"m5": {"buys": 4, "sells": 3}},
        }}]}
    monkeypatch.setattr(market_data, "_get_json", fake_get)
    enriched = market_data.enrich_market_event(event())
    assert len(calls) == 1
    # Keep one pool/provider snapshot; do not combine unlike pool metrics.
    assert enriched.price_usd == 0.25
    assert enriched.liquidity_usd == 1500
    assert enriched.market_cap_usd is None
    assert enriched.volume_5m_usd is None
    assert enriched.tx_count_5m is None
    assert enriched.market_data_status == "partial"
    assert enriched.source.endswith("+dexscreener")



def test_refresh_does_not_switch_provider_for_existing_partial_snapshot(monkeypatch):
    calls = []
    def fake_get(url, **kwargs):
        calls.append(url)
        if "dexscreener" in url:
            return []
        raise AssertionError("GeckoTerminal must not be mixed into an existing DEX event")
    monkeypatch.setattr(market_data, "_get_json", fake_get)
    original = event().model_copy(update={
        "source": "pumpfun_solana_rpc+dexscreener",
        "liquidity_usd": 1500,
        "market_data_status": "partial",
    })
    refreshed = market_data.enrich_market_event(original)
    assert len(calls) == 1
    assert "dexscreener" in calls[0]
    assert refreshed.liquidity_usd == 1500
    assert refreshed.volume_5m_usd is None
    assert "geckoterminal" not in refreshed.source
