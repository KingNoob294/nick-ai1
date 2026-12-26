"""Central coordinator for the currently implemented HUNTER review roles.

This first-stage orchestrator coordinates deterministic local handlers only.
It does not launch autonomous agents, call an LLM, trade, or access wallets.
"""
from __future__ import annotations

from datetime import datetime, timezone

from .hunter.roles import review_perspectives
from .hunter.models import MarketEvent
from .agents.team import get_team_status


def run_team_review(event: MarketEvent) -> dict:
    """Run available role handlers for one market event and report all roles."""
    perspectives = review_perspectives(event)
    votes = perspectives["pre_discussion_votes"]
    registry = get_team_status()["agents"]

    results = []
    for agent in registry:
        agent_id = agent["id"]
        if agent_id in votes:
            results.append({
                "agent_id": agent_id,
                "status": "completed",
                "execution_mode": "deterministic_rule_based",
                "result": votes[agent_id],
            })
        else:
            results.append({
                "agent_id": agent_id,
                "status": "not_implemented",
                "execution_mode": "not_implemented",
                "result": None,
            })

    return {
        "task_id": f"market-review:{event.event_id}",
        "status": "completed",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "input": {
            "event_id": event.event_id,
            "token_address": event.token_address,
        },
        "execution_mode": "deterministic_rule_based",
        "agent_results": results,
        "agreement": perspectives["agreement"],
        "conservative_disposition": perspectives["conservative_disposition"],
        "note": perspectives["note"],
        "trading_enabled": False,
    }
