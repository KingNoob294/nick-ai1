"""Deterministic project planning handler with explicit dependencies and gates."""
from __future__ import annotations


_PHASES = (
    {
        "id": "scope",
        "title": "Define scope and success criteria",
        "purpose": "Turn the objective into a bounded, verifiable deliverable.",
        "actions": [
            "Record the desired outcome and the users or systems affected.",
            "Separate confirmed requirements, assumptions, and open questions.",
            "Define measurable acceptance criteria and explicit exclusions.",
        ],
        "deliverables": ["scope statement", "acceptance criteria", "open questions"],
        "exit_criteria": "The objective, boundaries, and acceptance criteria are explicit.",
    },
    {
        "id": "baseline",
        "title": "Inspect the current baseline",
        "purpose": "Understand existing implementation and constraints before proposing changes.",
        "actions": [
            "Inspect relevant modules, interfaces, configuration, and existing tests.",
            "Identify reusable components, compatibility constraints, and known defects.",
            "Record the baseline commit or other rollback reference when available.",
        ],
        "deliverables": ["baseline notes", "constraints register", "risk list"],
        "exit_criteria": "Relevant existing behavior and constraints are documented.",
    },
    {
        "id": "design",
        "title": "Design the smallest viable change",
        "purpose": "Choose a maintainable implementation path with clear boundaries.",
        "actions": [
            "Define module responsibilities, data contracts, and API boundaries.",
            "Map dependencies and failure handling.",
            "Prefer reversible, incremental changes over broad rewrites.",
        ],
        "deliverables": ["technical design", "interface definitions", "dependency map"],
        "exit_criteria": "The design is consistent with the scope and permission boundaries.",
    },
    {
        "id": "implement",
        "title": "Implement in a controlled branch",
        "purpose": "Deliver the smallest complete vertical slice.",
        "actions": [
            "Create focused changes in the authorized working branch.",
            "Keep secrets out of source control and use configuration for environment-specific values.",
            "Do not merge or deploy without explicit owner approval.",
        ],
        "deliverables": ["implementation changes", "change summary"],
        "exit_criteria": "The implementation matches the approved design and remains reviewable.",
    },
    {
        "id": "verify",
        "title": "Test and validate",
        "purpose": "Verify behavior, regressions, and safety boundaries.",
        "actions": [
            "Add unit and API tests for normal, invalid, and boundary inputs.",
            "Run the full relevant test suite and inspect failures rather than masking them.",
            "Verify read-only and permission restrictions remain enforced.",
        ],
        "deliverables": ["test results", "regression notes", "known limitations"],
        "exit_criteria": "Required tests pass and known limitations are recorded.",
    },
    {
        "id": "review",
        "title": "Independent review and release gate",
        "purpose": "Prepare a decision-ready handoff without performing release actions.",
        "actions": [
            "Review the diff, dependency changes, security impact, and documentation.",
            "Summarize evidence, unresolved risks, and rollback steps.",
            "Request explicit approval before merge, deployment, or external side effects.",
        ],
        "deliverables": ["review summary", "rollback plan", "approval checklist"],
        "exit_criteria": "The owner has enough evidence to approve or reject the next gated action.",
    },
)


def build_development_plan(
    objective: str,
    constraints: list[str] | None = None,
    *,
    context: str = "",
) -> dict:
    """Build a bounded six-phase plan; this function does not execute tasks."""
    normalized_objective = objective.strip()
    if not normalized_objective:
        raise ValueError("Project objective must not be empty")
    normalized_constraints = []
    for item in constraints or []:
        value = str(item).strip()
        if value and value not in normalized_constraints:
            normalized_constraints.append(value)
    if len(normalized_constraints) > 20:
        raise ValueError("A maximum of 20 constraints is allowed")
    normalized_context = context.strip()
    plan = []
    for index, phase in enumerate(_PHASES):
        plan.append({
            **phase,
            "sequence": index + 1,
            "status": "proposed",
            "objective": normalized_objective,
        })
    dependencies = [
        {"from": _PHASES[index - 1]["id"], "to": _PHASES[index]["id"], "type": "blocks"}
        for index in range(1, len(_PHASES))
    ]
    return {
        "agent_id": "development_planner",
        "objective": normalized_objective,
        "context": normalized_context or None,
        "constraints": normalized_constraints,
        "plan": plan,
        "dependencies": dependencies,
        "acceptance_criteria": [
            "Every phase has a concrete deliverable and exit criterion.",
            "Dependencies form an ordered, acyclic sequence.",
            "No merge, deployment, trading, wallet, signing, or transfer action is performed.",
        ],
        "execution_mode": "deterministic_rule_based",
        "planning_only": True,
        "trading_enabled": False,
        "external_actions_executed": False,
    }
