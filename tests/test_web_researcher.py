from datetime import datetime, timezone

from fastapi.testclient import TestClient

from nick_ai.agents.web_researcher import review_research_sources
from nick_ai.config import Settings
from nick_ai.webapp import create_app


def test_researcher_reviews_https_source_metadata_without_claiming_fetch():
    result = review_research_sources(
        "What does the official documentation say?",
        [
            {
                "url": "https://docs.python.org/3/library/urllib.parse.html",
                "title": "URL parsing",
                "snippet": "Documentation excerpt",
                "published_at": "2026-01-01T00:00:00Z",
            },
            {"url": "http://example.org/private", "title": "Not HTTPS"},
        ],
        accessed_at=datetime(2026, 12, 26, tzinfo=timezone.utc),
    )
    assert result["source_count_accepted"] == 1
    assert result["findings"][0]["domain_tier"] == "higher_trust_domain"
    assert result["findings"][0]["freshness"] == "old"
    assert result["findings"][1]["status"] == "rejected"
    assert result["analysis_mode"] == "source_metadata_review_only"
    assert "does not retrieve" in result["limitations"][0]


def test_researcher_deduplicates_and_rejects_credentials_and_bad_dates():
    result = review_research_sources(
        "Check sources",
        [
            {"url": "https://example.org/a", "published_at": "not-a-date"},
            {"url": "https://example.org/a"},
            {"url": "https://user:pass@example.org/secret"},
        ],
        accessed_at=datetime(2026, 12, 26, tzinfo=timezone.utc),
    )
    assert result["source_count_accepted"] == 1
    assert result["findings"][0]["freshness"] == "unknown"
    assert result["findings"][1]["status"] == "duplicate"
    assert result["findings"][2]["status"] == "rejected"


def test_researcher_api_exposes_read_only_review(tmp_path):
    settings = Settings(
        environment="test", log_level="INFO", provider="openai_compatible",
        api_base="https://example.invalid/v1", api_key="test-key", model="fake-model",
        ollama_url="http://localhost:11434", database_path=str(tmp_path / "research.db"),
        request_timeout=2, max_history=8, api_token="",
    )
    client = TestClient(create_app(settings))
    response = client.post("/api/agents/research", json={
        "question": "Find official project documentation",
        "sources": [{"url": "https://docs.github.com/en", "title": "GitHub Docs"}],
    })
    assert response.status_code == 200
    payload = response.json()
    assert payload["source_count_accepted"] == 1
    assert payload["analysis_mode"] == "source_metadata_review_only"
    assert payload["trading_enabled"] is False
