from datetime import datetime, timezone

from fastapi.testclient import TestClient

from nick_ai.agents.team import get_team_status
from nick_ai.config import Settings
from nick_ai.hunter.models import MarketEvent
from nick_ai.orchestrator import run_team_review
from nick_ai.webapp import create_app


def sample_event(event_id="orchestrator-1"):
    return MarketEvent(
        event_id=event_id,
        token_address="mint-orchestrator",
        source="test_fixture",
        observed_at=datetime.now(timezone.utc),
        event_type="snapshot",
        liquidity_usd=20_000,
        volume_5m_usd=15_000,
        tx_count_5m=150,
        market_cap_usd=100_000,
    )


def test_team_registry_truthfully_reports_eight_roles_and_one_planned():
    status = get_team_status()
    assert status["team_size"] == 8
    assert status["implemented_count"] == 8
    assert status["planned_count"] == 0
    implemented = {agent["id"] for agent in status["agents"] if agent["status"] == "implemented"}
    assert implemented == {"hunter", "contrarian", "challenger", "financial_analyst", "web_researcher", "development_planner", "programmer", "github_engineer"}
    assert status["trading_enabled"] is False
    assert "not independent background AI agents" in status["execution_note"]


def test_orchestrator_runs_only_implemented_handlers():
    result = run_team_review(sample_event())
    assert result["status"] == "completed"
    assert result["execution_mode"] == "deterministic_rule_based"
    assert result["trading_enabled"] is False
    assert result["team_id"] == "token_analysis"
    assert len(result["agent_results"]) == 4

    completed = {item["agent_id"] for item in result["agent_results"] if item["status"] == "completed"}
    planned = {item["agent_id"] for item in result["agent_results"] if item["status"] == "not_implemented"}
    assert completed == {"hunter", "contrarian", "challenger", "financial_analyst"}
    assert planned == set()
    assert result["financial_analysis"]["metrics"]["data_coverage_pct"] == 100
    assert result["financial_analysis"]["risk_summary"]
    assert "programmer" not in {item["agent_id"] for item in result["agent_results"]}


def test_team_and_orchestrator_api_are_read_only_and_bounded(tmp_path):
    settings = Settings(
        environment="test", log_level="INFO", provider="openai_compatible",
        api_base="https://example.invalid/v1", api_key="test-key", model="fake-model",
        ollama_url="http://localhost:11434", database_path=str(tmp_path / "agents.db"),
        request_timeout=2, max_history=8, api_token="",
    )
    app = create_app(settings)
    app.state.hunter_events.add(sample_event("api-event"))
    client = TestClient(app)

    team = client.get("/api/agents/team")
    assert team.status_code == 200
    assert team.json()["team_size"] == 8
    assert team.json()["implemented_count"] == 7

    reviews = client.get("/api/agents/reviews")
    assert reviews.status_code == 200
    payload = reviews.json()
    assert payload["count"] == 1
    assert payload["mode"] == "deterministic_rule_based"
    assert payload["items"][0]["input"]["event_id"] == "api-event"
    assert payload["items"][0]["financial_analysis"]["metrics"]["liquidity_usd"] == 20000
    assert payload["trading_enabled"] is False

    invalid = client.get("/api/agents/reviews?limit=0")
    assert invalid.status_code == 400
