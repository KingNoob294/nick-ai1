"""Independent deterministic review perspectives for HUNTER triage.

These are transparent rule-based roles, not autonomous LLM agents.
"""
from __future__ import annotations

from .models import MarketEvent
from .scoring import assess_token


def review_perspectives(event: MarketEvent) -> dict:
    assessment = assess_token(event)
    score = assessment["score"]
    liquidity = event.liquidity_usd
    volume = event.volume_5m_usd
    tx_count = event.tx_count_5m

    hunter_vote = "WATCH" if (
        score is not None and score >= 65 and liquidity is not None
        and liquidity >= 2_500 and assessment["confidence"] != "low"
    ) else "WAIT"
    hunter_evidence = [
        f"Composite heuristic score: {score}/100."
        if score is not None
        else "No score generated because all required market metrics are missing.",
        "Liquidity and activity thresholds determine whether the token enters watch status.",
    ]

    contrarian_reasons = []
    if liquidity is None:
        contrarian_reasons.append("Liquidity is unknown; this is uncertainty, not a confirmed failure.")
    elif liquidity < 2_500:
        contrarian_reasons.append("Liquidity is below $2,500.")
    if volume == 0:
        contrarian_reasons.append("No recent volume is reported.")
    if tx_count is not None and tx_count < 5:
        contrarian_reasons.append("Fewer than five recent transactions are reported.")
    if assessment["risk_level"] == "high":
        contrarian_reasons.append("The overall risk classifier is high based on measured conditions.")
    hard_reject = (
        (liquidity is not None and liquidity < 1_000)
        or (volume == 0 and tx_count is not None and tx_count < 5)
    )
    contrarian_vote = "REJECT" if hard_reject else "WAIT"
    if not contrarian_reasons:
        contrarian_reasons.append("No hard rejection trigger was found, but independent confirmation is still required.")

    challenger_reasons = []
    if assessment["data_coverage"] < 75:
        challenger_reasons.append("Less than 75% of required market fields are available.")
    if assessment["confidence"] == "low":
        challenger_reasons.append(assessment.get("confidence_basis", "Evidence reliability is too low for a confident assessment."))
    for flag in assessment.get("consistency_flags", []):
        challenger_reasons.append(flag)
    if not challenger_reasons:
        challenger_reasons.append("Check source quality, timestamp freshness, and whether reported metrics are independently verifiable.")
    challenger_vote = "WAIT" if assessment["confidence"] == "low" or assessment["risk_level"] in {"high", "unknown"} or assessment.get("consistency_flags") else "WATCH"

    votes = {
        "hunter": {"vote": hunter_vote, "evidence": hunter_evidence},
        "contrarian": {"vote": contrarian_vote, "evidence": contrarian_reasons},
        "challenger": {"vote": challenger_vote, "evidence": challenger_reasons},
    }
    distinct = {entry["vote"] for entry in votes.values()}
    if len(distinct) == 1:
        agreement = "unanimous"
    else:
        agreement = "disagreement"

    if "REJECT" in distinct:
        disposition = "REJECT"
    elif "WAIT" in distinct:
        disposition = "WAIT"
    else:
        disposition = "WATCH"

    return {
        "pre_discussion_votes": votes,
        "agreement": agreement,
        "conservative_disposition": disposition,
        "note": "Rule-based independent perspectives; no discussion, trade, or investment recommendation is performed.",
    }
