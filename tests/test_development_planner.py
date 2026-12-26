from fastapi.testclient import TestClient

from nick_ai.agents.development_planner import build_development_plan
from nick_ai.agents.contracts import validate_role_result
from nick_ai.config import Settings
from nick_ai.webapp import create_app


def test_planner_creates_ordered_phases_and_dependencies():
    result = build_development_plan(
        "Implement a read-only Android token monitor",
        ["No trading", "Use existing FastAPI backend", "No trading"],
        context="Current project uses a separate API service",
    )
    assert result["agent_id"] == "development_planner"
    assert len(result["plan"]) == 6
    assert len(result["dependencies"]) == 5
    assert result["plan"][0]["id"] == "scope"
    assert result["plan"][-1]["id"] == "review"
    assert result["constraints"] == ["No trading", "Use existing FastAPI backend"]
    assert result["planning_only"] is True
    assert result["external_actions_executed"] is False
    assert result["trading_enabled"] is False
    assert validate_role_result("development_planner", {
        "plan": result["plan"], "dependencies": result["dependencies"],
    }) == (True, None)


def test_planner_rejects_empty_objective():
    try:
        build_development_plan("   ")
    except ValueError as exc:
        assert "objective" in str(exc)
    else:
        raise AssertionError("empty objective must be rejected")


def test_planner_api_returns_plan_without_executing_changes(tmp_path):
    settings = Settings(
        environment="test", log_level="INFO", provider="openai_compatible",
        api_base="https://example.invalid/v1", api_key="test-key", model="fake-model",
        ollama_url="http://localhost:11434", database_path=str(tmp_path / "planner.db"),
        request_timeout=2, max_history=8, api_token="",
    )
    client = TestClient(create_app(settings))
    response = client.post("/api/agents/plan", json={
        "objective": "Add a safe project planning role",
        "constraints": ["No merge", "No deploy"],
    })
    assert response.status_code == 200
    payload = response.json()
    assert payload["agent_id"] == "development_planner"
    assert len(payload["plan"]) == 6
    assert payload["external_actions_executed"] is False
    assert payload["trading_enabled"] is False
