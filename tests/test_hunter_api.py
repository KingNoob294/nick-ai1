from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from nick_ai.config import Settings
from nick_ai.hunter.models import MarketEvent
from nick_ai.hunter.store import MarketEventStore
from nick_ai.webapp import create_app


def make_settings(database_path):
    return Settings(
        environment="test", log_level="INFO", provider="openai_compatible",
        api_base="https://example.invalid/v1", api_key="test-key", model="fake-model",
        ollama_url="http://localhost:11434", database_path=str(database_path),
        request_timeout=2, max_history=8, api_token="",
    )


def sample_event(event_id="evt-1"):
    return MarketEvent(
        event_id=event_id, token_address="mint-example", name="Example", symbol="EX",
        source="fixture", observed_at=datetime.now(timezone.utc), event_type="token_created",
        market_cap_usd=1200,
    )


def test_market_event_requires_timezone_aware_timestamp():
    with pytest.raises(ValidationError):
        MarketEvent(
            event_id="evt", token_address="mint", source="fixture",
            observed_at=datetime(2026, 1, 1), event_type="snapshot",
        )


def test_market_event_rejects_negative_market_values():
    with pytest.raises(ValidationError):
        MarketEvent(
            event_id="evt", token_address="mint", source="fixture",
            observed_at=datetime.now(timezone.utc), event_type="snapshot", price_usd=-1,
        )


def test_event_store_is_bounded_and_returns_newest_first():
    store = MarketEventStore(max_events=2)
    store.add(sample_event("one"))
    store.add(sample_event("two"))
    store.add(sample_event("three"))
    assert [event.event_id for event in store.latest()] == ["three", "two"]
    assert store.count() == 2


def test_hunter_api_reports_disconnected_read_only_state(tmp_path):
    app = create_app(make_settings(tmp_path / "hunter-api.db"))
    client = TestClient(app)

    status = client.get("/api/hunter/status")
    assert status.status_code == 200
    assert status.json() == {
        "mode": "alert_only", "connection": "disconnected", "provider": None,
        "events_count": 0, "last_event_at": None,
        "rpc": {
            "requests": 0, "cache_hits": 0, "deduplicated": 0,
            "rate_limited": 0, "retries": 0, "last_error": None,
            "max_concurrency": 2,
        },
        "trading_enabled": False,
        "whale_tracker": {
            "enabled": False,
            "programs": {"pumpfun": "disconnected", "pumpswap": "disconnected"},
            "observations_count": 0,
            "threshold_sol": 5.0,
            "privacy": (
                "bounded in-memory whale trade records include uniquely attributed "
                "public trader addresses; no cross-token wallet profiles or persistent "
                "wallet history"
            ),
        },
    }

    events = client.get("/api/hunter/events")
    assert events.status_code == 200
    assert events.json() == {"items": [], "count": 0}


def test_hunter_analysis_endpoint_returns_explainable_assessment(tmp_path):
    app = create_app(make_settings(tmp_path / "hunter-analysis.db"))
    app.state.hunter_events.add(sample_event("analysis-event"))
    client = TestClient(app)

    response = client.get("/api/hunter/analysis")
    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] == 1
    assert payload["mode"] == "heuristic_research_only"
    assert payload["trading_enabled"] is False
    assert payload["items"][0]["event"]["event_id"] == "analysis-event"
    assessment = payload["items"][0]["assessment"]
    assert assessment["risk_level"] == "unknown"
    assert "liquidity_usd" in assessment["missing_fields"]
    assert assessment["disclaimer"]
    assert set(payload["items"][0]["perspectives"]["pre_discussion_votes"]) == {
        "hunter", "contrarian", "challenger"
    }
    assert payload["items"][0]["perspectives"]["conservative_disposition"] == "WAIT"


def test_whale_api_returns_empty_read_only_token_aggregates(tmp_path):
    app = create_app(make_settings(tmp_path / "hunter-whales.db"))
    client = TestClient(app)
    response = client.get("/api/hunter/whales")
    assert response.status_code == 200
    assert response.json() == {
        "items": [], "count": 0, "mode": "read_only_token_aggregates",
        "trading_enabled": False,
    }


def test_whale_api_attaches_separate_usd_market_metrics(tmp_path):
    app = create_app(make_settings(tmp_path / "hunter-whales-usd.db"))
    app.state.hunter_events.add(MarketEvent(
        event_id="usd-snapshot", token_address="mint-whale", source="dexscreener",
        observed_at=datetime.now(timezone.utc), event_type="snapshot",
        liquidity_usd=2500, volume_5m_usd=12000, market_cap_usd=50000,
        market_data_status="complete",
    ))
    app.state.hunter_whales.add({
        "token_address": "mint-whale", "side": "buy", "quote_amount_sol": 6.0,
        "quote_source": "wrapped_sol_balance_delta", "is_whale": True,
        "program": "pumpfun", "observed_at": datetime.now(timezone.utc).isoformat(),
    })
    response = TestClient(app).get("/api/hunter/whales")
    assert response.status_code == 200
    row = response.json()["items"][0]
    assert row["market_metrics_usd"]["volume_5m_usd"] == 12000
    assert row["market_metrics_usd"]["liquidity_usd"] == 2500
    assert row["quote_unit"] == "SOL"
    assert row["buy_volume_sol"] == 6.0


def test_agent_contracts_api_exposes_read_only_contracts(tmp_path):
    app = create_app(make_settings(tmp_path / "agent-contracts.db"))
    response = TestClient(app).get("/api/agents/contracts")
    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] == 8
    assert payload["trading_enabled"] is False
    active = [item for item in payload["items"] if item["handler_available"]]
    assert {item["agent_id"] for item in active} == {"hunter", "contrarian", "challenger", "financial_analyst", "web_researcher", "development_planner", "programmer", "github_engineer"}
    assert all("wallet_access" not in item["permissions"] for item in payload["items"])



def test_agent_governance_api_reports_policy_and_empty_audit(tmp_path):
    app = create_app(make_settings(tmp_path / "agent-governance.db"))
    response = TestClient(app).get("/api/agents/governance")
    assert response.status_code == 200
    payload = response.json()
    assert payload["agents"] == {}
    assert payload["audit"] == []
    assert payload["policy"]["permanent_dismissal_requires_explicit_user_approval"] is True
    assert payload["policy"]["unimplemented_or_unassigned_agents_are_not_scored"] is True


def test_agent_reviews_api_exposes_peer_review_and_final_synthesis(tmp_path):
    app = create_app(make_settings(tmp_path / "agent-collaboration.db"))
    app.state.hunter_events.add(MarketEvent(
        event_id="collaboration-api-event", token_address="mint-collaboration-api",
        source="fixture", observed_at=datetime.now(timezone.utc), event_type="snapshot",
        liquidity_usd=20_000, volume_5m_usd=15_000, tx_count_5m=150,
        market_cap_usd=100_000,
    ))
    response = TestClient(app).get("/api/agents/reviews")
    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] == 1
    review = payload["items"][0]
    assert review["collaboration"]["stage"] == "deterministic_peer_review"
    assert review["collaboration"]["review_count"] == 6
    assert review["collaboration"]["votes_changed_by_peer_review"] is False
    assert review["trading_enabled"] is False
