from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class ResearchStrategy:
    name: str
    purpose: str
    actions: tuple[str, ...]
    validation: str
    fallback: str


@dataclass(frozen=True)
class ResearchPlan:
    objective: str
    strategies: tuple[ResearchStrategy, ...]
    evaluation_criteria: tuple[str, ...]
    operating_rules: tuple[str, ...]

    def to_dict(self) -> dict:
        return {
            "objective": self.objective,
            "strategies": [asdict(item) for item in self.strategies],
            "evaluation_criteria": list(self.evaluation_criteria),
            "operating_rules": list(self.operating_rules),
        }


def build_research_plan(question: str) -> ResearchPlan:
    """Create a repeatable, source-conscious plan without executing external actions."""
    objective = question.strip()
    if not objective:
        raise ValueError("Research question must not be empty")

    strategies = (
        ResearchStrategy(
            name="decompose",
            purpose="Break the objective into smaller questions and identify dependencies.",
            actions=(
                "Define the desired outcome and measurable success conditions.",
                "Separate known facts, assumptions, and unanswered questions.",
                "Identify the smallest question that can unblock progress.",
            ),
            validation="Every sub-question is specific, answerable, and linked to the objective.",
            fallback="Narrow the scope and solve the highest-impact sub-question first.",
        ),
        ResearchStrategy(
            name="compare_alternatives",
            purpose="Generate materially different solution paths rather than repeating one approach.",
            actions=(
                "Generate at least three distinct approaches.",
                "Compare feasibility, cost, time, reversibility, and likely failure modes.",
                "Record why each approach may or may not fit the constraints.",
            ),
            validation="Alternatives differ in mechanism and are compared against the same criteria.",
            fallback="Change the underlying method, assumptions, or sequence instead of retrying unchanged.",
        ),
        ResearchStrategy(
            name="evidence_review",
            purpose="Separate reliable evidence from model inference and unsupported claims.",
            actions=(
                "List the evidence required for each important claim.",
                "Prefer primary sources and independently corroborated information.",
                "Mark facts that require current external verification.",
            ),
            validation="Claims have traceable evidence or are explicitly labelled uncertain/unverified.",
            fallback="Reduce confidence, state the evidence gap, and request or seek an authoritative source.",
        ),
        ResearchStrategy(
            name="controlled_experiment",
            purpose="Test the most promising hypothesis in a reversible, isolated environment.",
            actions=(
                "Define a hypothesis, baseline, success metric, and stop condition.",
                "Run only bounded tests with synthetic or authorized data.",
                "Compare results with the baseline and preserve a rollback point.",
            ),
            validation="The result is reproducible and meets the predefined success metric.",
            fallback="Stop the failed experiment, retain logs, revise one variable, and test again.",
        ),
    )
    return ResearchPlan(
        objective=objective,
        strategies=strategies,
        evaluation_criteria=(
            "Evidence quality and recency",
            "Feasibility with available permissions and resources",
            "Expected benefit relative to cost and time",
            "Security, privacy, and legal risk",
            "Reversibility and ease of independent verification",
        ),
        operating_rules=(
            "Do not present guesses as verified facts or fabricate sources.",
            "Permission decisions are made by the external owner-configurable policy engine, not by this plan or the language model.",
            "Actions outside the configured auto-approval list require explicit owner approval; unknown actions are not auto-approved.",
            "Never treat owner configuration as authority to access another party's systems or data without authorization; access must be authorized by the relevant owner.",
            "If a path fails, explain why and propose a materially different alternative within the available authority.",
        ),
    )
