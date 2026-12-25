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
    assert '<link rel="manifest" href="/manifest.webmanifest">' in response.text
    assert 'navigator.serviceWorker.register("/sw.js")' in response.text
    assert 'apiUrl("/api/hunter/status")' in response.text
    assert 'localStorage.setItem("hunterApiBase",value)' in response.text or 'localStorage.setItem("hunterApiBase",value)' .replace(" ", "") in response.text.replace(" ", "")
    assert "مشاهده جزئیات تحلیل" in response.text
    assert "عوامل مثبت" in response.text
    assert "پرچم‌های ریسک" in response.text
    assert "دیدگاه‌های مستقل نقش‌های تحلیلی" in response.text
    assert "خریدوفروش، اتصال کیف پول، امضای تراکنش و انتقال دارایی" in response.text


def test_hunter_pwa_assets_are_served(tmp_path):
    app = create_app(make_settings(tmp_path / "hunter-pwa.db"))
    client = TestClient(app)

    manifest = client.get("/manifest.webmanifest")
    assert manifest.status_code == 200
    assert manifest.json()["display"] == "standalone"
    assert manifest.json()["start_url"] == "/hunter"

    worker = client.get("/sw.js")
    assert worker.status_code == 200
    assert "CACHE_NAME" in worker.text

    icon = client.get("/icons/hunter.svg")
    assert icon.status_code == 200
    assert "<svg" in icon.text
