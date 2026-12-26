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



def test_permission_policy_uses_owner_config(monkeypatch):
    from nick_ai.permissions import PermissionPolicy, PermissionStatus

    monkeypatch.setenv("NICK_AUTO_APPROVED_ACTIONS", "research,custom_read")
    monkeypatch.setenv("NICK_APPROVAL_REQUIRED_ACTIONS", "deploy,modify_project")
    policy = PermissionPolicy.from_env()

    assert policy.evaluate("custom_read").status == PermissionStatus.ALLOWED
    assert policy.evaluate("deploy").status == PermissionStatus.REQUIRES_APPROVAL
    assert policy.evaluate("deploy", owner_approved=True).status == PermissionStatus.ALLOWED


def test_permission_policy_denies_unauthorized_access_even_if_owner_approved(monkeypatch):
    from nick_ai.permissions import PermissionPolicy, PermissionStatus

    monkeypatch.setenv("NICK_AUTO_APPROVED_ACTIONS", "unauthorized_access")
    monkeypatch.setenv("NICK_APPROVAL_REQUIRED_ACTIONS", "")
    decision = PermissionPolicy.from_env().evaluate(
        "unauthorized_access",
        owner_approved=True,
    )
    assert decision.status == PermissionStatus.DENIED


def test_permission_policy_requires_approval_for_unknown_actions(monkeypatch):
    from nick_ai.permissions import PermissionPolicy, PermissionStatus

    monkeypatch.setenv("NICK_AUTO_APPROVED_ACTIONS", "research")
    monkeypatch.setenv("NICK_APPROVAL_REQUIRED_ACTIONS", "")
    assert PermissionPolicy.from_env().evaluate("unknown_action").status == PermissionStatus.REQUIRES_APPROVAL


def test_tool_registry_routes_commands_through_permission_engine(monkeypatch, tmp_path):
    from nick_ai.permissions import PermissionPolicy, PermissionStatus
    from nick_ai.tools import ToolRegistry

    monkeypatch.setenv("NICK_AUTO_APPROVED_ACTIONS", "read_public")
    monkeypatch.setenv("NICK_APPROVAL_REQUIRED_ACTIONS", "local_calculation")
    registry = ToolRegistry(PermissionPolicy.from_env())

    # /time is an approved read-only action.
    assert "زمان محلی سرور" in registry.execute_command("/time")
    # /calc is held because this test policy requires approval for it.
    assert "تأیید مالک" in registry.execute_command("/calc 2+2")

    decision = registry.policy.evaluate("local_calculation")
    assert decision.status == PermissionStatus.REQUIRES_APPROVAL


def test_tool_registry_does_not_run_blocked_operation(monkeypatch):
    from nick_ai.permissions import PermissionPolicy
    from nick_ai.tools import ToolRegistry

    monkeypatch.setenv("NICK_AUTO_APPROVED_ACTIONS", "")
    monkeypatch.setenv("NICK_APPROVAL_REQUIRED_ACTIONS", "dangerous_write")
    registry = ToolRegistry(PermissionPolicy.from_env())
    called = []
    result = registry.execute("dangerous_write", lambda: called.append(True))
    assert result is None
    assert called == []


def test_capacitor_android_origin_can_call_api(tmp_path):
    app = create_app(make_settings(tmp_path / "cors.db"), provider=FakeProvider())
    client = TestClient(app)
    response = client.options(
        "/api/hunter/status",
        headers={
            "Origin": "https://localhost",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "accept",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "https://localhost"


def test_untrusted_origin_is_not_allowed(tmp_path):
    app = create_app(make_settings(tmp_path / "cors-deny.db"), provider=FakeProvider())
    client = TestClient(app)
    response = client.options(
        "/api/hunter/status",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in response.headers
