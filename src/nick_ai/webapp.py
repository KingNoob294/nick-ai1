from __future__ import annotations

import asyncio
import os
from datetime import datetime, timezone
from urllib.parse import urlsplit

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pathlib import Path
from pydantic import BaseModel, Field

from .agent import Agent
from .config import Settings, load_settings
from .memory import MemoryStore
from .hunter.store import MarketEventStore
from .hunter.whale_tracker import RpcTransactionManager, WhaleActivityStore
from .hunter.scoring import assess_token
from .hunter.roles import review_perspectives
from .agents.team import get_team_status
from .agents.contracts import get_agent_contracts
from .agents.governance import AgentGovernanceStore
from .orchestrator import run_team_review
from .providers.registry import build_default_registry
from .research import build_research_plan
from .agents.web_researcher import review_research_sources
from .agents.development_planner import build_development_plan
from .agents.programmer import build_programmer_task
from .agents.github_engineer import review_github_evidence
from .tools import ToolRegistry


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    session_id: str = Field(min_length=8, max_length=80)


class ResearchSourceInput(BaseModel):
    url: str = Field(min_length=8, max_length=2048)
    title: str = Field(default="", max_length=500)
    snippet: str = Field(default="", max_length=4000)
    published_at: str | None = Field(default=None, max_length=64)


class ResearchRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    sources: list[ResearchSourceInput] = Field(default_factory=list, max_length=30)


class ProjectTaskRequest(BaseModel):
    objective: str = Field(min_length=3, max_length=2000)
    constraints: list[str] = Field(default_factory=list, max_length=20)
    context: str = Field(default="", max_length=4000)


class CodeTaskRequest(BaseModel):
    objective: str = Field(min_length=3, max_length=2000)
    target_files: list[str] = Field(default_factory=list, max_length=20)
    constraints: list[str] = Field(default_factory=list, max_length=20)
    context: str = Field(default="", max_length=4000)


class GitHubReviewRequest(BaseModel):
    objective: str = Field(min_length=3, max_length=2000)
    repository_url: str = Field(min_length=20, max_length=500)
    branch: str = Field(min_length=1, max_length=255)
    pull_request_url: str | None = Field(default=None, max_length=500)
    pull_request_state: str = Field(default="not_provided", max_length=32)
    ci_runs: list[dict] = Field(default_factory=list, max_length=20)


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
    web_dir = Path(os.getenv("NICK_WEB_DIR", str(Path(__file__).resolve().parents[2] / "web")))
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
    app.state.agent_governance = AgentGovernanceStore(f"{settings.database_path}.agents.sqlite3")
    app.state.hunter_whales = WhaleActivityStore()
    app.state.hunter_rpc_manager = RpcTransactionManager()
    app.state.hunter_whale_status = {"pumpfun": "disconnected", "pumpswap": "disconnected"}
    app.state.hunter_connection = "disconnected"
    app.state.hunter_last_event_at = None
    app.state.hunter_stop_event = asyncio.Event()
    app.state.hunter_task = None
    app.state.hunter_refresh_task = None
    app.state.hunter_whale_task = None
    app.state.hunter_stream_enabled = os.getenv("HUNTER_SOLANA_ENABLED", "").lower() == "true"

    def update_hunter_status(connection: str, last_event_at: datetime | None) -> None:
        app.state.hunter_connection = connection
        if last_event_at is not None:
            app.state.hunter_last_event_at = last_event_at.isoformat()

    def update_whale_status(program: str, connection: str) -> None:
        if program in app.state.hunter_whale_status:
            app.state.hunter_whale_status[program] = connection

    @app.on_event("startup")
    async def start_hunter_stream() -> None:
        if not app.state.hunter_stream_enabled:
            return
        from .hunter.solana_pumpfun import run_pumpfun_solana_stream
        from .hunter.whale_tracker import run_whale_tracker
        app.state.hunter_stop_event.clear()
        app.state.hunter_task = asyncio.create_task(
            run_pumpfun_solana_stream(
                app.state.hunter_events,
                app.state.hunter_stop_event,
                update_hunter_status,
                request_manager=app.state.hunter_rpc_manager,
            ),
            name="hunter-pumpfun-solana-readonly",
        )
        from .hunter.market_refresh import run_market_refresh_loop
        app.state.hunter_refresh_task = asyncio.create_task(
            run_market_refresh_loop(app.state.hunter_events, app.state.hunter_stop_event),
            name="hunter-market-data-refresh",
        )
        app.state.hunter_whale_task = asyncio.create_task(
            run_whale_tracker(app.state.hunter_whales, app.state.hunter_stop_event, update_whale_status,
                              request_manager=app.state.hunter_rpc_manager),
            name="hunter-whale-tracker-readonly",
        )

    @app.on_event("shutdown")
    async def stop_hunter_stream() -> None:
        app.state.hunter_stop_event.set()
        tasks = [task for task in (app.state.hunter_task, app.state.hunter_refresh_task, app.state.hunter_whale_task) if task is not None]
        if tasks:
            try:
                await asyncio.wait_for(asyncio.gather(*tasks), timeout=5)
            except asyncio.TimeoutError:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)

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
        return FileResponse(web_dir / "index.html")

    @app.get("/manifest.webmanifest")
    def hunter_manifest():
        return FileResponse(web_dir / "manifest.webmanifest", media_type="application/manifest+json")

    @app.get("/sw.js")
    def hunter_service_worker():
        return FileResponse(web_dir / "sw.js", media_type="application/javascript")

    @app.get("/icons/hunter.svg")
    def hunter_icon():
        return FileResponse(web_dir / "icons" / "hunter.svg", media_type="image/svg+xml")

    @app.get("/hunter")
    def hunter_dashboard():
        """Serve the HUNTER AI mobile dashboard prototype (demo data only)."""
        return FileResponse(web_dir / "hunter.html")

    @app.get("/api/agents/team")
    def agents_team():
        """Return the truthful registry and implementation state of all roles."""
        return get_team_status()

    @app.get("/api/agents/contracts")
    def agents_contracts():
        """Return execution contracts, permission boundaries, and handler availability."""
        return {
            "items": get_agent_contracts(),
            "count": len(get_agent_contracts()),
            "trading_enabled": False,
        }

    @app.post("/api/agents/research")
    def agents_research(payload: ResearchRequest, authorization: str | None = Header(default=None)):
        """Review user-supplied public source metadata; does not fetch arbitrary URLs."""
        authorize(authorization)
        try:
            return review_research_sources(
                payload.question,
                [item.model_dump() for item in payload.sources],
                accessed_at=datetime.now(timezone.utc),
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/agents/plan")
    def agents_plan(payload: ProjectTaskRequest, authorization: str | None = Header(default=None)):
        """Create a bounded, deterministic project plan; no repository changes are made."""
        authorize(authorization)
        try:
            return build_development_plan(
                payload.objective, payload.constraints, context=payload.context
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/agents/programmer")
    def agents_programmer(payload: CodeTaskRequest, authorization: str | None = Header(default=None)):
        """Create a bounded code patch proposal; does not edit repository files or run commands."""
        authorize(authorization)
        try:
            return build_programmer_task(
                payload.objective, payload.target_files, payload.constraints, context=payload.context
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/agents/github-engineer")
    def agents_github_engineer(payload: GitHubReviewRequest, authorization: str | None = Header(default=None)):
        """Review caller-supplied GitHub and CI metadata; never connects or mutates GitHub."""
        authorize(authorization)
        try:
            return review_github_evidence(
                payload.objective,
                payload.repository_url,
                payload.branch,
                pull_request_url=payload.pull_request_url,
                pull_request_state=payload.pull_request_state,
                ci_runs=payload.ci_runs,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/agents/governance")
    def agents_governance():
        """Return persisted performance metrics, supervisor actions, and approval policy."""
        return app.state.agent_governance.report()

    @app.get("/api/agents/reviews")
    def agents_reviews(limit: int = 50):
        """Coordinate implemented review roles for recent market events."""
        if not 1 <= limit <= 500:
            raise HTTPException(status_code=400, detail="limit must be between 1 and 500")
        events = app.state.hunter_events.latest(limit)
        return {
            "items": [run_team_review(event, app.state.agent_governance) for event in events],
            "count": len(events),
            "mode": "deterministic_rule_based",
            "trading_enabled": False,
        }

    @app.get("/api/hunter/status")
    def hunter_status():
        """Return truthful read-only market connector status."""
        enabled = app.state.hunter_stream_enabled
        return {
            "mode": "alert_only",
            "connection": app.state.hunter_connection if enabled else "disconnected",
            "provider": "pumpfun_solana_rpc" if enabled else None,
            "events_count": app.state.hunter_events.count(),
            "last_event_at": app.state.hunter_last_event_at if enabled else None,
            "rpc": app.state.hunter_rpc_manager.stats(),
            "trading_enabled": False,
            "whale_tracker": {
                "enabled": enabled,
                "programs": dict(app.state.hunter_whale_status),
                "observations_count": app.state.hunter_whales.count(),
                "threshold_sol": float(os.getenv("HUNTER_WHALE_THRESHOLD_SOL", "5")),
                "privacy": "bounded in-memory whale trade records include uniquely attributed public trader addresses; no cross-token wallet profiles or persistent wallet history",
            },
        }

    @app.get("/api/hunter/whales")
    def hunter_whales(limit: int = 50):
        """Return token-level Pump.fun/PumpSwap whale activity aggregates."""
        if not 1 <= limit <= 500:
            raise HTTPException(status_code=400, detail="limit must be between 1 and 500")
        rows = app.state.hunter_whales.latest(limit)
        # Attach the latest available USD market snapshot separately. These
        # USD metrics are not converted whale trade amounts and must not be
        # added to or compared as if they were SOL-denominated quote flow.
        market_by_mint = {}
        for event in app.state.hunter_events.latest(500):
            has_market_observation = any(value is not None for value in (
                event.price_usd, event.market_cap_usd, event.liquidity_usd,
                event.volume_5m_usd, event.tx_count_5m,
            ))
            if has_market_observation and event.token_address not in market_by_mint:
                market_by_mint[event.token_address] = {
                    "price_usd": event.price_usd,
                    "market_cap_usd": event.market_cap_usd,
                    "liquidity_usd": event.liquidity_usd,
                    "volume_5m_usd": event.volume_5m_usd,
                    "tx_count_5m": event.tx_count_5m,
                    "market_data_status": event.market_data_status,
                    "market_data_source": event.source,
                    "market_observed_at": event.observed_at.isoformat(),
                }
        items = [
            {**row, "market_metrics_usd": market_by_mint.get(row["token_address"])}
            for row in rows
        ]
        return {
            "items": items,
            "count": len(items),
            "mode": "read_only_token_aggregates",
            "trading_enabled": False,
        }

    @app.get("/api/hunter/events")
    def hunter_events(limit: int = 50):
        """Return the latest normalized market observations."""
        if not 1 <= limit <= 500:
            raise HTTPException(status_code=400, detail="limit must be between 1 and 500")
        items = app.state.hunter_events.latest(limit)
        return {"items": [item.model_dump(mode="json") for item in items], "count": len(items)}

    @app.get("/api/hunter/analysis")
    def hunter_analysis(limit: int = 50):
        """Return transparent heuristic assessments for recent observations."""
        if not 1 <= limit <= 500:
            raise HTTPException(status_code=400, detail="limit must be between 1 and 500")
        items = app.state.hunter_events.latest(limit)
        return {
            "items": [
                {
                    "event": item.model_dump(mode="json"),
                    "assessment": assess_token(item),
                    "perspectives": review_perspectives(item),
                }
                for item in items
            ],
            "count": len(items),
            "mode": "heuristic_research_only",
            "trading_enabled": False,
        }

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
