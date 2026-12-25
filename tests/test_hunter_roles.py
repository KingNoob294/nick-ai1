from datetime import datetime, timezone

from nick_ai.hunter.models import MarketEvent
from nick_ai.hunter.roles import review_perspectives


def make_event(**overrides):
    data = {
        "event_id": "role-1",
        "token_address": "mint-role",
        "source": "fixture",
        "observed_at": datetime.now(timezone.utc),
        "event_type": "snapshot",
        "liquidity_usd": 20_000,
        "volume_5m_usd": 15_000,
        "tx_count_5m": 150,
        "market_cap_usd": 100_000,
    }
    data.update(overrides)
    return MarketEvent(**data)


def test_roles_preserve_independent_votes_and_report_disagreement():
    result = review_perspectives(make_event())
    votes = result["pre_discussion_votes"]
    assert set(votes) == {"hunter", "contrarian", "challenger"}
    assert votes["hunter"]["vote"] == "WATCH"
    assert votes["contrarian"]["vote"] == "WAIT"
    assert result["agreement"] == "disagreement"
    assert result["conservative_disposition"] == "WAIT"


def test_unknown_liquidity_causes_wait_not_automatic_rejection():
    result = review_perspectives(make_event(liquidity_usd=None))
    assert result["pre_discussion_votes"]["contrarian"]["vote"] == "WAIT"
    assert result["pre_discussion_votes"]["challenger"]["vote"] == "WAIT"
    assert result["conservative_disposition"] == "WAIT"
    assert "evidence" in result["pre_discussion_votes"]["contrarian"]


def test_hunter_waits_without_a_score_and_explains_why():
    result = review_perspectives(make_event(
        liquidity_usd=None, volume_5m_usd=None, tx_count_5m=None, market_cap_usd=None
    ))
    hunter = result["pre_discussion_votes"]["hunter"]
    assert hunter["vote"] == "WAIT"
    assert "No score generated" in hunter["evidence"][0]
    assert result["conservative_disposition"] == "WAIT"



def test_challenger_waits_when_volume_and_liquidity_are_inconsistent():
    result = review_perspectives(make_event(liquidity_usd=2.3953, volume_5m_usd=191.95))
    challenger = result["pre_discussion_votes"]["challenger"]
    assert challenger["vote"] == "WAIT"
    assert any("exceeds 20x" in item for item in challenger["evidence"])
    # The independent very-low-liquidity hard-reject rule remains in force.
    assert result["conservative_disposition"] == "REJECT"
