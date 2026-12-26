"""Execution contracts for HUNTER AI roles.

Contracts describe the current local execution boundary. They do not create
independent workers or grant access to external systems.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class AgentContract:
    agent_id: str
    input_type: str
    required_output_fields: tuple[str, ...]
    timeout_seconds: int
    max_retries: int
    permissions: tuple[str, ...]
    handler_available: bool


_CONTRACTS = (
    AgentContract("financial_analyst", "MarketEvent", ("risk_summary", "evidence"), 10, 0, ("read_market_event",), False),
    AgentContract("development_planner", "ProjectTask", ("plan", "dependencies"), 15, 0, ("read_project_context",), False),
    AgentContract("programmer", "CodeTask", ("patch_plan", "tests"), 30, 0, ("propose_code_changes",), False),
    AgentContract("web_researcher", "ResearchTask", ("findings", "sources"), 30, 0, ("read_approved_public_sources",), False),
    AgentContract("github_engineer", "RepositoryTask", ("review", "ci_status"), 30, 0, ("read_repository_metadata",), False),
    AgentContract("hunter", "MarketEvent", ("vote", "evidence"), 5, 0, ("read_market_event",), True),
    AgentContract("contrarian", "MarketEvent", ("vote", "evidence"), 5, 0, ("read_market_event",), True),
    AgentContract("challenger", "MarketEvent", ("vote", "evidence"), 5, 0, ("read_market_event",), True),
)


def get_agent_contracts() -> list[dict]:
    """Return JSON-compatible contract definitions in stable team order."""
    return [
        {
            **asdict(contract),
            "required_output_fields": list(contract.required_output_fields),
            "permissions": list(contract.permissions),
        }
        for contract in _CONTRACTS
    ]


def validate_role_result(agent_id: str, result: object) -> tuple[bool, str | None]:
    """Validate the minimum output shape declared for a role."""
    contract = next((item for item in _CONTRACTS if item.agent_id == agent_id), None)
    if contract is None:
        return False, "unknown_agent"
    if not contract.handler_available:
        return False, "handler_not_implemented"
    if not isinstance(result, dict):
        return False, "result_must_be_object"
    missing = [field for field in contract.required_output_fields if field not in result]
    if missing:
        return False, "missing_output_fields:" + ",".join(missing)
    if result.get("vote") not in {"WATCH", "WAIT", "REJECT"}:
        return False, "invalid_vote"
    if not isinstance(result.get("evidence"), list):
        return False, "evidence_must_be_list"
    return True, None
