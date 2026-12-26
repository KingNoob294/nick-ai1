from datetime import datetime, timezone

from nick_ai.hunter.models import MarketEvent
from nick_ai.hunter.scoring import assess_token


def make_event(**overrides):
    data = {
        "event_id": "score-1",
        "token_address": "mint-score",
        "source": "fixture",
        "observed_at": datetime.now(timezone.utc),
        "event_type": "snapshot",
        "liquidity_usd": 15_000,
        "volume_5m_usd": 12_000,
        "tx_count_5m": 120,
        "market_cap_usd": 80_000,
    }
    data.update(overrides)
    return MarketEvent(**data)


def test_assessment_rewards_liquidity_volume_and_activity():
    result = assess_token(make_event())
    assert result["score"] == 100
    assert result["score_status"] == "complete"
    assert result["risk_level"] == "low"
    assert result["confidence"] == "high"
    assert result["data_coverage"] == 100
    assert result["positive_factors"]


def test_missing_liquidity_is_unknown_not_confirmed_high_risk():
    result = assess_token(make_event(liquidity_usd=None))
    assert result["risk_level"] == "unknown"
    assert result["confidence"] == "medium"
    assert result["score_status"] == "provisional"
    assert "liquidity_usd" in result["missing_fields"]
    assert result["risk_flags"]


def test_very_low_liquidity_reduces_score_and_flags_risk():
    result = assess_token(make_event(liquidity_usd=200))
    baseline = assess_token(make_event(liquidity_usd=15_000))
    assert result["score"] < baseline["score"]
    assert result["risk_level"] == "high"
    assert any("liquidity" in flag.lower() for flag in result["risk_flags"])


def test_zero_coverage_does_not_emit_a_baseline_score():
    result = assess_token(make_event(
        liquidity_usd=None, volume_5m_usd=None, tx_count_5m=None, market_cap_usd=None
    ))
    assert result["score"] is None
    assert result["score_status"] == "insufficient_data"
    assert result["data_coverage"] == 0
    assert len(result["missing_fields"]) == 4
    assert result["confidence"] == "low"



def test_volume_liquidity_anomaly_lowers_evidence_confidence_not_data_coverage():
    result = assess_token(make_event(liquidity_usd=2.3953, volume_5m_usd=191.95))
    assert result["data_coverage"] == 100
    assert result["data_quality_status"] == "inconsistent"
    assert result["confidence"] == "low"
    assert result["consistency_flags"]
    assert "not a probability of profit" in result["confidence_basis"]
