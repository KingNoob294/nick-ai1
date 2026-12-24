from nick_ai.config import Settings
from nick_ai.providers.base import ModelResponse
from nick_ai.webapp import create_app
from fastapi.testclient import TestClient


class MultiAgentFakeProvider:
    name = "fake"

    def generate(self, messages):
        system = messages[0].content
        if "Orchestrator" in system:
            return ModelResponse("گزارش نهایی هماهنگ‌کننده", "fake-model", self.name)
        return ModelResponse("گزارش تخصصی آزمایشی", "fake-model", self.name)


def make_settings(database_path):
    return Settings(
        environment="test",
        log_level="INFO",
        provider="openai_compatible",
        api_base="https://example.invalid/v1",
        api_key="test-key",
        model="fake-model",
        ollama_url="http://localhost:11434",
        database_path=str(database_path),
        request_timeout=2,
        max_history=8,
        api_token="",
    )


def test_five_agents_run_and_orchestrator_synthesizes():
    from nick_ai.multi_agent import run_multi_agent

    result = run_multi_agent(MultiAgentFakeProvider(), "Plan a lawful zero-capital project")
    assert result["completed_agents"] == 5
    assert len(result["agents"]) == 5
    assert [agent["id"] for agent in result["agents"]] == [
        "financial", "development", "programmer", "web_scout", "github"
    ]
    assert result["synthesis"] == "گزارش نهایی هماهنگ‌کننده"


def test_multi_agent_api_returns_specialist_reports(tmp_path):
    app = create_app(
        make_settings(tmp_path / "multi-agent.db"),
        provider=MultiAgentFakeProvider(),
    )
    client = TestClient(app)
    response = client.post(
        "/api/multi-agent",
        json={
            "task": "Design the first project milestone",
            "session_id": "multi-agent-session-123",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["completed_agents"] == 5
    assert len(data["agents"]) == 5
    assert data["synthesis"] == "گزارش نهایی هماهنگ‌کننده"
