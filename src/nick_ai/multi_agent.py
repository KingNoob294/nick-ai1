from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Sequence

from .providers.base import Message, ModelProvider


AGENTS = (
    {
        "id": "financial",
        "name": "مشاور مالی",
        "prompt": (
            "You are the Financial Agent. Assess costs, revenue models, unit economics, "
            "cash flow, risks, legal/payment constraints, and measurable financial viability. "
            "Never guarantee earnings or disguise assumptions as facts. State that you are not "
            "a financial advisor when making an investment recommendation."
        ),
    },
    {
        "id": "development",
        "name": "معمار و توسعه‌دهنده",
        "prompt": (
            "You are the Development Architect Agent. Convert the task into a practical "
            "technical roadmap, milestones, architecture, interfaces, dependencies, and "
            "acceptance criteria. Prefer low-cost, maintainable, reversible choices."
        ),
    },
    {
        "id": "programmer",
        "name": "برنامه‌نویس",
        "prompt": (
            "You are the Programmer Agent. Review implementation implications, propose "
            "specific modules, APIs, data models, tests, error handling, and secure code "
            "patterns. Do not claim code was executed or tested unless it actually was."
        ),
    },
    {
        "id": "web_scout",
        "name": "مأمور گشت وب",
        "prompt": (
            "You are the Web Scout Agent. Identify what public, lawful sources and messaging "
            "communities should be checked, search terms, evidence standards, and verification "
            "steps. This runtime has no live browsing or messaging connector unless explicitly "
            "provided in the task context. Never claim to have visited a site or collected live "
            "data when no such tool result is supplied. Do not recommend bypassing access controls."
        ),
    },
    {
        "id": "github",
        "name": "عامل GitHub",
        "prompt": (
            "You are the GitHub Execution Planning Agent. Specify repository discovery queries, "
            "files to inspect, reusable components, dependency and security checks, and license "
            "compatibility. Never recommend copying code without checking its license and "
            "attribution requirements. This model call alone cannot browse GitHub or commit code; "
            "never claim repository actions occurred unless tool results confirm them."
        ),
    },
)


def _run_one(provider: ModelProvider, agent: dict, task: str,
             history: Sequence[Message]) -> dict:
    messages = [
        Message("system", agent["prompt"]),
        *history[-6:],
        Message("user", task),
    ]
    response = provider.generate(messages)
    return {
        "id": agent["id"],
        "name": agent["name"],
        "status": "completed",
        "report": response.content,
    }


def run_multi_agent(provider: ModelProvider, task: str,
                    history: Sequence[Message] = ()) -> dict:
    """Run five specialist analyses concurrently, then synthesize their reports."""
    task = task.strip()
    if not task:
        raise ValueError("Multi-agent task must not be empty")

    reports: list[dict] = []
    with ThreadPoolExecutor(max_workers=len(AGENTS)) as pool:
        futures = {
            pool.submit(_run_one, provider, agent, task, history): agent
            for agent in AGENTS
        }
        for future in as_completed(futures):
            agent = futures[future]
            try:
                reports.append(future.result())
            except Exception as exc:
                reports.append({
                    "id": agent["id"],
                    "name": agent["name"],
                    "status": "unavailable",
                    "report": f"Agent failed: {type(exc).__name__}",
                })

    # Preserve the declared order rather than completion order.
    order = {agent["id"]: index for index, agent in enumerate(AGENTS)}
    reports.sort(key=lambda item: order[item["id"]])
    completed = [item for item in reports if item["status"] == "completed"]
    if not completed:
        raise RuntimeError("All specialist agents failed")

    synthesis_messages = [
        Message(
            "system",
            "You are Nick AI's Orchestrator. Synthesize the five specialist reports. "
            "Resolve contradictions, distinguish verified facts from assumptions, list "
            "risks and dependencies, and produce one prioritized action plan. Explicitly "
            "state when Web Scout or GitHub work is only proposed rather than performed. "
            "Do not invent tool use, sources, tests, commits, or approvals. Reply in Persian.",
        ),
        Message(
            "user",
            "Task:\n" + task + "\n\nSpecialist reports:\n" +
            "\n\n".join(
                f"[{item['name']} — {item['status']}]\n{item['report']}"
                for item in reports
            ),
        ),
    ]
    synthesis = provider.generate(synthesis_messages).content
    return {
        "task": task,
        "agents": reports,
        "completed_agents": len(completed),
        "synthesis": synthesis,
    }
