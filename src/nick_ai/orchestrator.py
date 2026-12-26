"""Central coordinator for deterministic HUNTER review handlers."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from .agents.contracts import get_agent_contracts, validate_role_result
from .agents.collaboration import run_peer_review
from .agents.team import get_team_status
from .hunter.models import MarketEvent
from .hunter.roles import review_perspectives


def run_team_review(event: MarketEvent, governance=None) -> dict:
    """Run available handlers, enforce governance, and isolate invalid outputs."""
    task_id = f"review-{uuid4().hex}"
    perspectives = review_perspectives(event)
    votes = perspectives.get("pre_discussion_votes", {})
    contracts = {item["agent_id"]: item for item in get_agent_contracts()}
    registry = get_team_status()["agents"]

    results = []
    completed_votes = {}
    failed_count = 0
    suspended_count = 0
    for agent in registry:
        agent_id = agent["id"]
        contract = contracts[agent_id]
        if governance is not None and governance.is_suspended(agent_id):
            suspended_count += 1
            results.append({
                "agent_id": agent_id,
                "status": "suspended",
                "execution_mode": "governance_blocked",
                "contract": contract,
                "result": None,
                "error": "temporarily_suspended_by_supervisor",
            })
            continue
        if not contract["handler_available"]:
            results.append({
                "agent_id": agent_id,
                "status": "not_implemented",
                "execution_mode": "not_implemented",
                "contract": contract,
                "result": None,
                "error": None,
            })
            continue

        role_result = votes.get(agent_id)
        valid, error = validate_role_result(agent_id, role_result)
        if valid:
            completed_votes[agent_id] = role_result
            results.append({
                "agent_id": agent_id,
                "status": "completed",
                "execution_mode": "deterministic_rule_based",
                "contract": contract,
                "result": role_result,
                "error": None,
            })
        else:
            failed_count += 1
            results.append({
                "agent_id": agent_id,
                "status": "failed",
                "execution_mode": "deterministic_rule_based",
                "contract": contract,
                "result": None,
                "error": error,
            })

    active_count = len(completed_votes) + failed_count
    collaboration = run_peer_review(results)
    if governance is not None:
        governance.record_review(f"event-{event.event_id}", results)
    task_status = "completed" if failed_count == 0 else (
        "failed" if len(completed_votes) == 0 else "partial_failed"
    )
    votes_set = {item["vote"] for item in completed_votes.values()}
    if not votes_set:
        agreement = "unavailable"
    else:
        agreement = "unanimous" if len(votes_set) == 1 and len(completed_votes) == active_count else "disagreement"

    disposition = collaboration["final_disposition"]
    # Preserve the conservative fail-closed behavior without overriding an explicit REJECT.
    if (failed_count or suspended_count) and disposition != "REJECT":
        disposition = "WAIT"
    collaboration["final_disposition"] = disposition

    return {
        "task_id": task_id,
        "status": task_status,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "input": {"event_id": event.event_id, "token_address": event.token_address},
        "execution_mode": "deterministic_rule_based",
        "agent_results": results,
        "completed_agents": len(completed_votes),
        "failed_agents": failed_count,
        "not_implemented_agents": len(registry) - active_count - suspended_count,
        "suspended_agents": suspended_count,
        "agreement": agreement,
        "collaboration": collaboration,
        "conservative_disposition": disposition,
        "note": (
            "Outputs are contract-validated deterministic rule-based reviews. "
            "Missing, invalid, or suspended active-role results force a conservative WAIT "
            "unless an implemented role explicitly returns REJECT. "
            "No discussion, trade, or investment recommendation is performed."
        ),
        "trading_enabled": False,
    }
