from fastapi.testclient import TestClient

from nick_ai.agents.github_engineer import review_github_evidence
from nick_ai.agents.contracts import validate_role_result
from nick_ai.config import Settings
from nick_ai.webapp import create_app


def test_github_engineer_reviews_successful_ci_as_human_review_gate_only():
    result = review_github_evidence(
        "Review the HUNTER AI implementation",
        "https://github.com/KingNoob294/nick-ai1",
        "feature/hunter-ai-android-foundation",
        pull_request_url="https://github.com/KingNoob294/nick-ai1/pull/3",
        pull_request_state="draft",
        ci_runs=[
            {"name": "pytest", "status": "success", "url": "https://github.com/KingNoob294/nick-ai1/actions/runs/123"},
            {"name": "lint", "status": "success"},
        ],
    )
    assert result["agent_id"] == "github_engineer"
    assert result["ci_status"] == "success"
    assert result["release_gate"] == "eligible_for_human_review"
    assert result["ci_success_count"] == 2
    assert result["proposal_only"] is True
    assert result["repository_modified"] is False
    assert result["commands_executed"] is False
    assert result["merge_performed"] is False
    assert result["deployment_performed"] is False
    assert result["trading_enabled"] is False
    assert validate_role_result("github_engineer", result) == (True, None)


def test_github_engineer_holds_for_pending_or_missing_ci_and_blocks_failures():
    pending = review_github_evidence(
        "Check CI", "https://github.com/acme/project", "feature/check",
        ci_runs=[{"name": "tests", "status": "in_progress"}],
    )
    assert pending["ci_status"] == "pending_or_unknown"
    assert pending["release_gate"] == "hold"

    missing = review_github_evidence(
        "Check CI", "https://github.com/acme/project", "main",
    )
    assert missing["ci_status"] == "not_verified"
    assert missing["release_gate"] == "hold"

    failed = review_github_evidence(
        "Check CI", "https://github.com/acme/project", "main",
        ci_runs=[{"name": "tests", "status": "failure"}],
    )
    assert failed["ci_status"] == "failure"
    assert failed["release_gate"] == "blocked"


def test_github_engineer_rejects_noncanonical_urls_and_bad_branch():
    for url in ("http://github.com/acme/project", "https://user:pass@github.com/acme/project",
                "https://evil.example/acme/project", "https://github.com/acme/project/pull/3"):
        try:
            review_github_evidence("Review", url, "main")
        except ValueError:
            pass
        else:
            raise AssertionError(f"unsafe repository URL should be rejected: {url}")

    try:
        review_github_evidence("Review", "https://github.com/acme/project", "../main")
    except ValueError:
        pass
    else:
        raise AssertionError("unsafe branch should be rejected")


def test_github_engineer_api_is_authenticated_and_read_only(tmp_path):
    settings = Settings(
        environment="test", log_level="INFO", provider="openai_compatible",
        api_base="https://example.invalid/v1", api_key="test-key", model="fake-model",
        ollama_url="http://localhost:11434", database_path=str(tmp_path / "github-engineer.db"),
        request_timeout=2, max_history=8, api_token="",
    )
    client = TestClient(create_app(settings))
    response = client.post("/api/agents/github-engineer", json={
        "objective": "Review the repository CI state",
        "repository_url": "https://github.com/acme/project",
        "branch": "feature/review",
        "ci_runs": [{"name": "pytest", "status": "success"}],
    })
    assert response.status_code == 200
    payload = response.json()
    assert payload["agent_id"] == "github_engineer"
    assert payload["ci_status"] == "success"
    assert payload["trading_enabled"] is False
    assert payload["repository_modified"] is False

    invalid = client.post("/api/agents/github-engineer", json={
        "objective": "Review", "repository_url": "https://evil.example/acme/project",
        "branch": "main",
    })
    assert invalid.status_code == 400
