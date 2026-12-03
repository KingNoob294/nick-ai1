from nick_ai.config import Settings
from nick_ai.providers.base import Message, ModelResponse
from nick_ai.webapp import create_app
from fastapi.testclient import TestClient


class FakeProvider:
    name = "fake"

    def generate(self, messages):
        assert messages[-1].role == "user"
        return ModelResponse("پاسخ آزمایشی نیک", "fake-model", self.name)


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


def test_health_and_chat(tmp_path):
    app = create_app(make_settings(tmp_path / "test.db"), provider=FakeProvider())
    client = TestClient(app)
    assert client.get("/health").json()["status"] == "ok"
    response = client.post(
        "/api/chat",
        json={"message": "سلام", "session_id": "test-session-123"},
    )
    assert response.status_code == 200
    assert response.json()["reply"] == "پاسخ آزمایشی نیک"


def test_builtin_command(tmp_path):
    app = create_app(make_settings(tmp_path / "tools.db"), provider=FakeProvider())
    client = TestClient(app)
    response = client.post(
        "/api/chat",
        json={"message": "/calc 5*5", "session_id": "test-session-456"},
    )
    assert response.status_code == 200
    assert response.json()["reply"] == "25"
    assert response.json()["provider"] == "local-tool"


def test_history_endpoint_restores_conversation(tmp_path):
    app = create_app(make_settings(tmp_path / "history.db"), provider=FakeProvider())
    client = TestClient(app)
    session_id = "history-session-789"

    sent = client.post(
        "/api/chat",
        json={"message": "سلام نیک", "session_id": session_id},
    )
    assert sent.status_code == 200

    history = client.get(f"/api/history/{session_id}")
    assert history.status_code == 200
    assert history.json()["messages"] == [
        {"role": "user", "content": "سلام نیک"},
        {"role": "assistant", "content": "پاسخ آزمایشی نیک"},
    ]


def test_history_endpoint_rejects_invalid_session_id(tmp_path):
    app = create_app(make_settings(tmp_path / "invalid-history.db"), provider=FakeProvider())
    client = TestClient(app)
    response = client.get("/api/history/short")
    assert response.status_code == 400



def test_research_plan_returns_distinct_strategies(tmp_path):
    app = create_app(make_settings(tmp_path / "research-plan.db"), provider=FakeProvider())
    client = TestClient(app)
    response = client.post(
        "/api/research/plan",
        json={"message": "Find a low-cost way to validate a business idea", "session_id": "research-plan-123"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["objective"] == "Find a low-cost way to validate a business idea"
    assert len(data["strategies"]) >= 3
    assert any("authorized" in rule for rule in data["operating_rules"])


def test_research_command_uses_research_mode(tmp_path):
    class RecordingProvider(FakeProvider):
        def generate(self, messages):
            self.messages = messages
            return ModelResponse("تحلیل چندمسیره", "fake-model", self.name)

    provider = RecordingProvider()
    app = create_app(make_settings(tmp_path / "research-chat.db"), provider=provider)
    client = TestClient(app)
    response = client.post(
        "/api/chat",
        json={"message": "/research Compare three lawful ways to test a product", "session_id": "research-chat-123"},
    )
    assert response.status_code == 200
    assert response.json()["reply"] == "تحلیل چندمسیره"
    assert "research and strategy analyst" in provider.messages[0].content
    assert provider.messages[-1].content == "Compare three lawful ways to test a product"
