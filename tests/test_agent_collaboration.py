from datetime import datetime, timezone

from nick_ai.agents.collaboration import run_peer_review
from nick_ai.hunter.models import MarketEvent
from nick_ai.orchestrator import run_team_review


def make_event():
    return MarketEvent(
        event_id="collaboration-event",
        token_address="mint-collaboration",
        source="fixture",
        observed_at=datetime.now(timezone.utc),
        event_type="snapshot",
        liquidity_usd=20_000,
        volume_5m_usd=15_000,
        tx_count_5m=150,
        market_cap_usd=100_000,
    )


def test_peer_review_cross_checks_each_completed_role_without_changing_votes():
    results = [
        {"agent_id": "hunter", "status": "completed", "result": {"vote": "WATCH", "evidence": ["liquidity adequate"]}},
        {"agent_id": "contrarian", "status": "completed", "result": {"vote": "WAIT", "evidence": ["confirmation needed"]}},
        {"agent_id": "challenger", "status": "completed", "result": {"vote": "WAIT", "evidence": ["verify data"]}},
        {"agent_id": "financial_analyst", "status": "not_implemented", "result": None},
    ]
    report = run_peer_review(results)
    assert report["review_count"] == 6
    assert report["vote_counts"] == {"WATCH": 1, "WAIT": 2}
    assert report["agreement"] == "disagreement"
    assert report["final_disposition"] == "WAIT"
    assert report["votes_changed_by_peer_review"] is False
    assert all(item["reviewer"] != "financial_analyst" for item in report["reviews"])


def test_peer_review_with_no_completed_roles_fails_closed_to_wait():
    report = run_peer_review([
        {"agent_id": "hunter", "status": "suspended", "result": None},
        {"agent_id": "financial_analyst", "status": "not_implemented", "result": None},
    ])
    assert report["review_count"] == 0
    assert report["agreement"] == "unavailable"
    assert report["final_disposition"] == "WAIT"


def test_orchestrator_includes_peer_review_and_final_synthesis():
    result = run_team_review(make_event())
    assert result["collaboration"]["stage"] == "deterministic_peer_review"
    assert result["collaboration"]["review_count"] == 6
    assert result["collaboration"]["votes_changed_by_peer_review"] is False
    assert result["conservative_disposition"] == result["collaboration"]["final_disposition"]
