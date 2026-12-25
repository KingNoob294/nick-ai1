from fastapi.testclient import TestClient

from nick_ai.config import Settings
from nick_ai.webapp import create_app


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


def test_hunter_dashboard_shows_api_backed_read_only_state(tmp_path):
    app = create_app(make_settings(tmp_path / "hunter.db"))
    response = TestClient(app).get("/hunter")

    assert response.status_code == 200
    assert "HUNTER AI" in response.text
    assert 'fetch("/api/hunter/status"' in response.text
    assert 'fetch("/api/hunter/events?limit=30"' in response.text
    assert "اتصال منبع بازار هنوز برقرار نشده" in response.text
    assert "۰/۸" in response.text
    assert "تعریف‌شده، اجرا نشده" in response.text
    assert "خریدوفروش، اتصال کیف پول، امضای تراکنش و انتقال دارایی" in response.text
