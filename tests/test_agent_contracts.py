from datetime import datetime, timezone

from nick_ai.agents.contracts import get_agent_contracts, validate_role_result
from nick_ai.agents.team import get_team_groups, get_team_status
from nick_ai.hunter.models import MarketEvent
from nick_ai.orchestrator import run_team_review


def make_event():
    return MarketEvent(
        event_id="contract-event", token_address="mint-contract", source="fixture",
        observed_at=datetime.now(timezone.utc), event_type="snapshot",
        liquidity_usd=20_000, volume_5m_usd=15_000, tx_count_5m=150,
        market_cap_usd=100_000,
    )


def test_contract_registry_covers_all_eight_roles_and_limits_permissions():
    contracts = get_agent_contracts()
    assert len(contracts) == 8
    assert len({item["agent_id"] for item in contracts}) == 8
    assert sum(item["handler_available"] for item in contracts) == 8
    assert {item["team_id"] for item in contracts} == {"token_analysis", "project_delivery"}
    for contract in contracts:
        assert contract["timeout_seconds"] > 0
        assert contract["max_retries"] >= 0
        assert not any(term in permission for permission in contract["permissions"]
                       for term in ("trade", "wallet", "sign", "transfer", "merge", "deploy"))


def test_two_teams_are_separate_and_have_four_roles_each():
    groups = get_team_groups()
    assert len(groups["token_analysis"]["agents"]) == 4
    assert len(groups["project_delivery"]["agents"]) == 4
    assert set(groups["token_analysis"]["agent_ids"]).isdisjoint(
        groups["project_delivery"]["agent_ids"]
    )
    assert get_team_status()["teams"].keys() == groups.keys()


def test_role_specific_contracts_do_not_force_every_role_to_cast_a_token_vote():
    assert validate_role_result("hunter", {"vote": "WATCH", "evidence": []}) == (True, None)
    assert validate_role_result("financial_analyst", {
        "risk_summary": "Elevated concentration risk",
        "metrics": {"liquidity_usd": 12000},
        "evidence": ["pool snapshot"],
    }, require_handler=False) == (True, None)
    assert validate_role_result("development_planner", {
        "plan": [{"id": "scope", "title": "Define scope"}], "dependencies": [],
    }) == (True, None)
    assert validate_role_result("programmer", {
        "patch_plan": [{"target": "src/module.py", "change": "add validator"}],
        "tests": [{"id": "unit", "purpose": "exercise validator"}],
        "proposal_only": True, "repository_modified": False,
        "commands_executed": False, "trading_enabled": False,
    }) == (True, None)
    assert validate_role_result("web_researcher", {
        "findings": ["official docs reviewed"], "sources": ["https://example.org"],
        "analysis_mode": "source_metadata_review_only",
    }) == (True, None)
    assert validate_role_result("github_engineer", {
        "review": "No merge performed",
        "ci_status": "success",
        "evidence": ["run URL"],
        "analysis_mode": "submitted_github_metadata_review_only",
        "proposal_only": True,
        "repository_modified": False,
        "commands_executed": False,
        "external_actions_executed": False,
        "merge_performed": False,
        "deployment_performed": False,
        "trading_enabled": False,
    }, require_handler=False) == (True, None)


def test_role_specific_contracts_reject_wrong_shapes_and_unknown_agents():
    assert validate_role_result("financial_analyst", {
        "risk_summary": "risk", "metrics": [], "evidence": [],
    }, require_handler=False)[1] == "metrics_must_be_object"
    assert validate_role_result("development_planner", {
        "plan": "not a list", "dependencies": [],
    }, require_handler=False)[1] == "plan_and_dependencies_must_be_lists"
    assert validate_role_result("github_engineer", {
        "review": "", "ci_status": "success", "evidence": [],
    }, require_handler=False)[1] == "review_and_ci_status_must_be_nonempty_text"
    assert validate_role_result("programmer", {
        "patch_plan": [], "tests": [], "proposal_only": False,
        "repository_modified": True, "commands_executed": False, "trading_enabled": False,
    }, require_handler=False)[1] == "programmer_must_remain_proposal_only_and_read_only"
    assert validate_role_result("unknown", {})[1] == "unknown_agent"


def test_financial_analyst_handler_is_enabled_and_schema_validated():
    valid, error = validate_role_result("financial_analyst", {
        "risk_summary": "risk", "metrics": {}, "evidence": [],
    })
    assert valid and error is None


def test_orchestrator_runs_only_token_team_roles_and_keeps_project_team_out():
    result = run_team_review(make_event())
    assert result["team_id"] == "token_analysis"
    assert result["status"] == "completed"
    assert result["completed_agents"] == 4
    assert result["completed_vote_agents"] == 3
    assert result["financial_analysis"]["risk_summary"]
    assert result["failed_agents"] == 0
    assert result["not_implemented_agents"] == 0
    assert result["trading_enabled"] is False
    ids = {item["agent_id"] for item in result["agent_results"]}
    assert ids == {"hunter", "contrarian", "challenger", "financial_analyst"}
    assert "programmer" not in ids and "github_engineer" not in ids
    statuses = {item["agent_id"]: item["status"] for item in result["agent_results"]}
    assert statuses["hunter"] == "completed"
    assert statuses["financial_analyst"] == "completed"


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
    assert run_team_review(make_event())["task_id"] != run_team_review(make_event())["task_id"]


def test_financial_analyst_runs_alongside_market_voters_without_casting_a_vote(monkeypatch):
    import nick_ai.orchestrator as orchestrator

    monkeypatch.setattr(orchestrator, "review_perspectives", lambda event: {
        "pre_discussion_votes": {
            "hunter": {"vote": "WATCH", "evidence": ["signal observed"]},
            "contrarian": {"vote": "WATCH", "evidence": ["no rejection trigger"]},
            "challenger": {"vote": "WATCH", "evidence": ["data consistent"]},
        }
    })
    result = orchestrator.run_team_review(make_event())
    assert result["not_implemented_agents"] == 0
    assert result["failed_agents"] == 0
    assert result["completed_agents"] == 4
    assert result["completed_vote_agents"] == 3
    assert result["financial_analysis"]["advisory_only"] is True
    assert result["conservative_disposition"] == "WATCH"


def test_financial_analyst_reports_missing_data_without_inventing_metrics():
    from nick_ai.agents.financial_analyst import analyze_financial_risk

    event = MarketEvent(
        event_id="missing-metrics", token_address="mint-missing", source="fixture",
        observed_at=datetime.now(timezone.utc), event_type="snapshot",
    )
    result = analyze_financial_risk(event)
    assert result["metrics"]["data_coverage_pct"] == 0
    assert result["metrics"]["risk_level"] == "unknown"
    assert result["metrics"]["liquidity_usd"] is None
    assert result["metrics"]["five_minute_volume_to_liquidity"] is None
    assert result["advisory_only"] is True
    assert result["trading_enabled"] is False


def test_financial_analyst_flags_low_liquidity_and_extreme_turnover():
    from nick_ai.agents.financial_analyst import analyze_financial_risk

    event = MarketEvent(
        event_id="risk-fixture", token_address="mint-risk", source="fixture",
        observed_at=datetime.now(timezone.utc), event_type="snapshot",
        liquidity_usd=500, volume_5m_usd=15000, tx_count_5m=120, market_cap_usd=10000,
    )
    result = analyze_financial_risk(event)
    assert result["metrics"]["risk_level"] == "high"
    assert result["metrics"]["five_minute_volume_to_liquidity"] == 30
    assert any("below $1,000" in item for item in result["evidence"])
    assert any("20x" in item for item in result["evidence"])
