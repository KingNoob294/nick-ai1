from fastapi.testclient import TestClient

from nick_ai.agents.programmer import build_programmer_task
from nick_ai.agents.contracts import validate_role_result
from nick_ai.config import Settings
from nick_ai.webapp import create_app


def test_programmer_builds_bounded_patch_proposal_and_tests():
    result = build_programmer_task(
        "Add input validation to the token event endpoint",
        ["src/nick_ai/webapp.py", "tests/test_hunter_api.py", "src/nick_ai/webapp.py"],
        ["No trading", "No deploy", "No trading"],
        context="FastAPI application",
    )
    assert result["agent_id"] == "programmer"
    assert result["target_files"] == ["src/nick_ai/webapp.py", "tests/test_hunter_api.py"]
    assert len(result["patch_plan"]) == 2
    assert {item["id"] for item in result["tests"]} == {
        "happy_path", "invalid_input", "regression", "permission_boundary"
    }
    assert result["proposal_only"] is True
    assert result["repository_modified"] is False
    assert result["commands_executed"] is False
    assert result["external_actions_executed"] is False
    assert result["trading_enabled"] is False
    assert validate_role_result("programmer", result) == (True, None)


def test_programmer_rejects_empty_objective_and_unsafe_paths():
    try:
        build_programmer_task("  ")
    except ValueError as exc:
        assert "objective" in str(exc)
    else:
        raise AssertionError("empty objective must be rejected")

    unsafe_paths = (
        "../outside.py",
        "/etc/passwd",
        ".env",
        ".env.local",
        ".env.production",
        "config/.env.staging",
        "keys/private.pem",
        ".ssh/id_rsa",
        ".aws/credentials",
    )
    for path in unsafe_paths:
        try:
            build_programmer_task("Review a code change", [path])
        except ValueError:
            pass
        else:
            raise AssertionError(f"unsafe path should be rejected: {path}")


def test_programmer_api_returns_proposal_without_mutating_repository(tmp_path):
    settings = Settings(
        environment="test", log_level="INFO", provider="openai_compatible",
        api_base="https://example.invalid/v1", api_key="test-key", model="fake-model",
        ollama_url="http://localhost:11434", database_path=str(tmp_path / "programmer.db"),
        request_timeout=2, max_history=8, api_token="",
    )
    client = TestClient(create_app(settings))
    response = client.post("/api/agents/programmer", json={
        "objective": "Add a safe parser",
        "target_files": ["src/nick_ai/hunter/models.py"],
        "constraints": ["No external writes"],
    })
    assert response.status_code == 200
    payload = response.json()
    assert payload["agent_id"] == "programmer"
    assert payload["proposal_only"] is True
    assert payload["repository_modified"] is False
    assert payload["trading_enabled"] is False

    invalid = client.post("/api/agents/programmer", json={
        "objective": "Add a parser", "target_files": ["../secrets.txt"],
    })
    assert invalid.status_code == 400
