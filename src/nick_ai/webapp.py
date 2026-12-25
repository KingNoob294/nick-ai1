from __future__ import annotations

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pathlib import Path
from pydantic import BaseModel, Field

from .agent import Agent
from .config import Settings, load_settings
from .memory import MemoryStore
from .hunter.store import MarketEventStore
from .providers.registry import build_default_registry
from .research import build_research_plan
from .tools import ToolRegistry


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    session_id: str = Field(min_length=8, max_length=80)


class ChatResponse(BaseModel):
    reply: str
    session_id: str
    provider: str
    model: str


def create_app(
    settings: Settings | None = None,
    provider=None,
    memory: MemoryStore | None = None,
) -> FastAPI:
    settings = settings or load_settings()
    registry = build_default_registry(
        provider_name=settings.provider,
        api_base=settings.api_base,
        api_key=settings.api_key,
        model=settings.model,
        ollama_url=settings.ollama_url,
        timeout=settings.request_timeout,
    )
    selected_provider = provider or registry.get(settings.provider)
    store = memory or MemoryStore(settings.database_path)
    tools = ToolRegistry()

    app = FastAPI(title="Nick AI", version="0.3.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["https://localhost", "capacitor://localhost"],
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Accept", "Authorization", "Content-Type"],
    )
    app.state.memory = store
    app.state.provider = selected_provider
    app.state.hunter_events = MarketEventStore()

    def authorize(authorization: str | None) -> None:
        if settings.api_token and authorization != f"Bearer {settings.api_token}":
            raise HTTPException(status_code=401, detail="Unauthorized")

    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "app": "Nick AI",
            "provider": selected_provider.name,
            "model": settings.model,
            "api_key_configured": bool(settings.api_key) or settings.provider == "ollama",
        }

    @app.get("/")
    def home():
        return FileResponse(Path(__file__).resolve().parents[2] / "web" / "index.html")

    @app.get("/manifest.webmanifest")
    def hunter_manifest():
        return FileResponse(Path(__file__).resolve().parents[2] / "web" / "manifest.webmanifest", media_type="application/manifest+json")

    @app.get("/sw.js")
    def hunter_service_worker():
        return FileResponse(Path(__file__).resolve().parents[2] / "web" / "sw.js", media_type="application/javascript")

    @app.get("/icons/hunter.svg")
    def hunter_icon():
        return FileResponse(Path(__file__).resolve().parents[2] / "web" / "icons" / "hunter.svg", media_type="image/svg+xml")

    @app.get("/hunter")
    def hunter_dashboard():
        """Serve the HUNTER AI mobile dashboard prototype (demo data only)."""
        return FileResponse(Path(__file__).resolve().parents[2] / "web" / "hunter.html")

    @app.get("/api/hunter/status")
    def hunter_status():
        """Return truthful read-only market connector status."""
        return {
            "mode": "alert_only",
            "connection": "disconnected",
            "provider": None,
            "events_count": app.state.hunter_events.count(),
            "trading_enabled": False,
        }

    @app.get("/api/hunter/events")
    def hunter_events(limit: int = 50):
        """Return the latest normalized market observations."""
        if not 1 <= limit <= 500:
            raise HTTPException(status_code=400, detail="limit must be between 1 and 500")
        items = app.state.hunter_events.latest(limit)
        return {"items": [item.model_dump(mode="json") for item in items], "count": len(items)}

    @app.get("/api/history/{session_id}")
    def get_history(
        session_id: str,
        authorization: str | None = Header(default=None),
    ):
        authorize(authorization)
        if not 8 <= len(session_id) <= 80:
            raise HTTPException(status_code=400, detail="Invalid session id")
        messages = store.history(session_id, limit=100)
        return {
            "session_id": session_id,
            "messages": [
                {"role": message.role, "content": message.content}
                for message in messages
                if message.role in {"user", "assistant"}
            ],
        }

    @app.post("/api/chat", response_model=ChatResponse)
    def chat(payload: ChatRequest, authorization: str | None = Header(default=None)):
        authorize(authorization)
        command_result = tools.execute_command(payload.message)
        if command_result is not None:
            store.add(payload.session_id, "user", payload.message)
            store.add(payload.session_id, "assistant", command_result)
            return ChatResponse(
                reply=command_result,
                session_id=payload.session_id,
                provider="local-tool",
                model="built-in",
            )

        history = store.history(payload.session_id, settings.max_history)
        try:
            if payload.message.startswith("/research "):
                question = payload.message[len("/research "):].strip()
                if not question:
                    raise HTTPException(status_code=400, detail="Research question is required")
                reply = Agent(selected_provider).run_research(question, history)
            else:
                reply = Agent(selected_provider).run(payload.message, history)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=502, detail="The model provider could not complete the request") from exc
        store.add(payload.session_id, "user", payload.message)
        store.add(payload.session_id, "assistant", reply)
        return ChatResponse(
            reply=reply,
            session_id=payload.session_id,
            provider=selected_provider.name,
            model=settings.model,
        )

    @app.post("/api/research/plan")
    def research_plan(payload: ChatRequest, authorization: str | None = Header(default=None)):
        authorize(authorization)
        try:
            plan = build_research_plan(payload.message)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return plan.to_dict()

    @app.delete("/api/history/{session_id}")
    def clear_history(session_id: str, authorization: str | None = Header(default=None)):
        authorize(authorization)
        if not 8 <= len(session_id) <= 80:
            raise HTTPException(status_code=400, detail="Invalid session id")
        store.clear(session_id)
        return {"status": "cleared"}

    return app


app = create_app()
