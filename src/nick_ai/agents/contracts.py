"""Execution contracts for the two HUNTER AI teams.

Contracts define typed boundaries and permissions. They do not create autonomous
workers or grant external access.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class AgentContract:
    agent_id: str
    team_id: str
    input_type: str
    required_output_fields: tuple[str, ...]
    timeout_seconds: int
    max_retries: int
    permissions: tuple[str, ...]
    handler_available: bool


_CONTRACTS = (
    # Token analysis team: only this team participates in token dispositions.
    AgentContract("hunter", "token_analysis", "MarketEvent", ("vote", "evidence"), 5, 0, ("read_market_event",), True),
    AgentContract("contrarian", "token_analysis", "MarketEvent", ("vote", "evidence"), 5, 0, ("read_market_event",), True),
    AgentContract("challenger", "token_analysis", "MarketEvent", ("vote", "evidence"), 5, 0, ("read_market_event",), True),
    AgentContract("financial_analyst", "token_analysis", "MarketEvent", ("risk_summary", "metrics", "evidence"), 10, 0, ("read_market_event",), True),
    # Project delivery team: outputs are plans/reviews, never token votes.
    AgentContract("development_planner", "project_delivery", "ProjectTask", ("plan", "dependencies"), 15, 0, ("read_project_context", "propose_project_plan"), True),
    AgentContract("programmer", "project_delivery", "CodeTask", ("patch_plan", "tests"), 30, 0, ("read_project_context", "propose_code_changes"), True),
    AgentContract("web_researcher", "project_delivery", "ResearchTask", ("findings", "sources"), 30, 0, ("review_submitted_public_source_metadata",), True),
    AgentContract("github_engineer", "project_delivery", "RepositoryTask", ("review", "ci_status", "evidence"), 30, 0, ("read_repository_metadata", "review_submitted_github_metadata"), True),
)

TOKEN_ANALYSIS_AGENT_IDS = ("hunter", "contrarian", "challenger", "financial_analyst")
PROJECT_DELIVERY_AGENT_IDS = ("development_planner", "programmer", "web_researcher", "github_engineer")
_ALLOWED_VOTES = {"WATCH", "WAIT", "REJECT"}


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


def _nonempty_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_role_result(agent_id: str, result: object, *, require_handler: bool = True) -> tuple[bool, str | None]:
    """Validate output against the role-specific schema, not a shared vote schema."""
    contract = next((item for item in _CONTRACTS if item.agent_id == agent_id), None)
    if contract is None:
        return False, "unknown_agent"
    if require_handler and not contract.handler_available:
        return False, "handler_not_implemented"
    if not isinstance(result, dict):
        return False, "result_must_be_object"
    missing = [field for field in contract.required_output_fields if field not in result]
    if missing:
        return False, "missing_output_fields:" + ",".join(missing)

    if contract.team_id == "token_analysis":
        if not isinstance(result.get("evidence"), list):
            return False, "evidence_must_be_list"
        if agent_id == "financial_analyst":
            if not _nonempty_text(result.get("risk_summary")):
                return False, "risk_summary_must_be_nonempty_text"
            if not isinstance(result.get("metrics"), dict):
                return False, "metrics_must_be_object"
        elif result.get("vote") not in _ALLOWED_VOTES:
            return False, "invalid_vote"
    else:
        if agent_id == "development_planner" and (
            not isinstance(result.get("plan"), list) or not isinstance(result.get("dependencies"), list)
        ):
            return False, "plan_and_dependencies_must_be_lists"
        if agent_id == "programmer":
            if not isinstance(result.get("patch_plan"), list) or not isinstance(result.get("tests"), list):
                return False, "patch_plan_and_tests_must_be_lists"
            if (
                result.get("proposal_only") is not True
                or result.get("repository_modified") is not False
                or result.get("commands_executed") is not False
                or result.get("trading_enabled") is not False
            ):
                return False, "programmer_must_remain_proposal_only_and_read_only"
        if agent_id == "web_researcher" and (
            not isinstance(result.get("findings"), list) or not isinstance(result.get("sources"), list)
        ):
            return False, "findings_and_sources_must_be_lists"
        if agent_id == "web_researcher":
            if not isinstance(result.get("findings"), list) or not isinstance(result.get("sources"), list):
                return False, "findings_and_sources_must_be_lists"
            if result.get("analysis_mode") != "source_metadata_review_only":
                return False, "invalid_research_analysis_mode"
        if agent_id == "github_engineer":
            if not _nonempty_text(result.get("review")) or not _nonempty_text(result.get("ci_status")):
                return False, "review_and_ci_status_must_be_nonempty_text"
            if not isinstance(result.get("evidence"), list):
                return False, "evidence_must_be_list"
            if (
                result.get("analysis_mode") != "submitted_github_metadata_review_only"
                or result.get("proposal_only") is not True
                or result.get("repository_modified") is not False
                or result.get("commands_executed") is not False
                or result.get("external_actions_executed") is not False
                or result.get("merge_performed") is not False
                or result.get("deployment_performed") is not False
                or result.get("trading_enabled") is not False
            ):
                return False, "github_engineer_must_remain_read_only_and_proposal_only"
    return True, None
