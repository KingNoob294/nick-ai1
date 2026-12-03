from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .providers.base import Message, ModelProvider


RESEARCH_SYSTEM_PROMPT = (
    "You are Nick AI's research and strategy analyst. "
    "Treat the user's objective as a research problem. First clarify the objective and constraints, "
    "then develop at least three materially different approaches. Compare evidence quality, feasibility, "
    "cost, time, risks, and reversibility. Identify assumptions and missing evidence explicitly. "
    "For every likely failure, explain the cause and propose a different permitted fallback. "
    "Do not invent citations, claim live web research, or present uncertain information as verified. "
    "Recommend bounded, reversible experiments in an isolated environment. "
    "Do not invent permission rules: the external owner-configurable policy engine is authoritative for action authorization. "
    "Never assist access to systems or data without the owner's legitimate authority, or bypass authentication and access controls. "
    "When policy requires approval, request it before the action; do not claim approval has occurred."
)


@dataclass
class Agent:
    provider: ModelProvider
    system_prompt: str = (
        "You are Nick AI, a practical personal assistant. "
        "Be concise, accurate, and transparent about uncertainty."
    )

    def run(self, user_input: str, history: Sequence[Message] = ()) -> str:
        messages = [Message("system", self.system_prompt), *history, Message("user", user_input)]
        response = self.provider.generate(messages)
        return response.content

    def run_research(self, user_input: str, history: Sequence[Message] = ()) -> str:
        messages = [
            Message("system", RESEARCH_SYSTEM_PROMPT),
            *history,
            Message("user", user_input),
        ]
        response = self.provider.generate(messages)
        return response.content
