from datetime import datetime, timezone

from nick_ai.agents.contracts import get_agent_contracts, validate_role_result
from nick_ai.hunter.models import MarketEvent
from nick_ai.orchestrator import run_team_review


def make_event():
    return MarketEvent(
        event_id="contract-event",
        token_address="mint-contract",
        source="fixture",
        observed_at=datetime.now(timezone.utc),
        event_type="snapshot",
        liquidity_usd=20_000,
        volume_5m_usd=15_000,
        tx_count_5m=150,
        market_cap_usd=100_000,
    )


def test_contract_registry_covers_all_eight_roles_and_limits_permissions():
    contracts = get_agent_contracts()
    assert len(contracts) == 8
    assert len({item["agent_id"] for item in contracts}) == 8
    assert sum(item["handler_available"] for item in contracts) == 3
    for contract in contracts:
        assert contract["timeout_seconds"] > 0
        assert contract["max_retries"] >= 0
        assert "trade" not in contract["permissions"]
        assert "wallet_access" not in contract["permissions"]


def test_role_result_contract_rejects_missing_or_invalid_fields():
    assert validate_role_result("hunter", {"vote": "WATCH", "evidence": []}) == (True, None)
    valid, error = validate_role_result("hunter", {"vote": "BUY", "evidence": []})
    assert not valid
    assert error == "invalid_vote"
    valid, error = validate_role_result("financial_analyst", {"vote": "WAIT", "evidence": []})
    assert not valid
    assert error == "handler_not_implemented"


def test_orchestrator_returns_three_validated_roles_and_five_planned_roles():
    result = run_team_review(make_event())
    assert result["status"] == "completed"
    assert result["completed_agents"] == 3
    assert result["failed_agents"] == 0
    assert result["not_implemented_agents"] == 5
    assert result["trading_enabled"] is False
    statuses = {item["agent_id"]: item["status"] for item in result["agent_results"]}
    assert statuses["hunter"] == "completed"
    assert statuses["contrarian"] == "completed"
    assert statuses["challenger"] == "completed"
    assert statuses["financial_analyst"] == "not_implemented"


def test_orchestrator_isolates_invalid_role_output_and_fails_conservatively(monkeypatch):
    import nick_ai.orchestrator as orchestrator

    monkeypatch.setattr(orchestrator, "review_perspectives", lambda event: {
        "pre_discussion_votes": {
            "hunter": {"vote": "WATCH", "evidence": []},
            "contrarian": {"vote": "BUY", "evidence": []},
            "challenger": {"vote": "WAIT", "evidence": []},
        }
    })
    result = orchestrator.run_team_review(make_event())
    statuses = {item["agent_id"]: item["status"] for item in result["agent_results"]}
    assert result["status"] == "partial_failed"
    assert statuses["hunter"] == "completed"
    assert statuses["contrarian"] == "failed"
    assert statuses["challenger"] == "completed"
    assert result["conservative_disposition"] == "WAIT"


def test_orchestrator_assigns_unique_task_ids():
    first = run_team_review(make_event())
    second = run_team_review(make_event())
    assert first["task_id"] != second["task_id"]
