"""Deterministic, explainable token triage; not investment advice or prediction."""
from __future__ import annotations

from dataclasses import asdict, dataclass

from .models import MarketEvent


@dataclass(frozen=True)
class TokenAssessment:
    score: int | None
    score_status: str
    risk_level: str
    confidence: str
    data_coverage: int
    data_quality_status: str
    consistency_flags: tuple[str, ...]
    confidence_basis: str
    positive_factors: tuple[str, ...]
    risk_flags: tuple[str, ...]
    missing_fields: tuple[str, ...]
    disclaimer: str = "Heuristic research triage only; not a prediction or recommendation."


def assess_token(event: MarketEvent) -> dict:
    """Score only supplied USD-normalized fields; never infer missing values."""
    score = 50
    positive: list[str] = []
    risks: list[str] = []
    missing: list[str] = []
    known = 0
    total = 4

    if event.liquidity_usd is None:
        missing.append("liquidity_usd")
        risks.append("Liquidity data unavailable; liquidity risk cannot be assessed.")
    else:
        known += 1
        if event.liquidity_usd >= 10_000:
            score += 20
            positive.append("Liquidity is at least $10,000.")
        elif event.liquidity_usd >= 2_500:
            score += 10
            positive.append("Liquidity is at least $2,500.")
        elif event.liquidity_usd < 1_000:
            score -= 20
            risks.append("Very low reported liquidity (below $1,000).")
        else:
            score -= 8
            risks.append("Limited reported liquidity (below $2,500).")

    if event.volume_5m_usd is None:
        missing.append("volume_5m_usd")
    else:
        known += 1
        if event.volume_5m_usd >= 10_000:
            score += 15
            positive.append("Five-minute volume is at least $10,000.")
        elif event.volume_5m_usd >= 1_000:
            score += 8
            positive.append("Five-minute volume is at least $1,000.")
        elif event.volume_5m_usd == 0:
            score -= 8
            risks.append("No five-minute trading volume reported.")

    if event.tx_count_5m is None:
        missing.append("tx_count_5m")
    else:
        known += 1
        if event.tx_count_5m >= 100:
            score += 15
            positive.append("At least 100 transactions reported in five minutes.")
        elif event.tx_count_5m >= 20:
            score += 8
            positive.append("At least 20 transactions reported in five minutes.")
        elif event.tx_count_5m < 5:
            score -= 8
            risks.append("Very low transaction count in the last five minutes.")

    if event.market_cap_usd is None:
        missing.append("market_cap_usd")
    else:
        known += 1
        if event.market_cap_usd <= 0:
            risks.append("Market capitalization is zero or invalid.")
        elif event.market_cap_usd > 1_000_000:
            score -= 5
            risks.append("Reported market capitalization exceeds $1 million.")

    coverage = round(known / total * 100)
    # Detect implausible turnover relative to the reported pool liquidity.
    # This is a data-consistency warning, not proof of manipulation.
    consistency_flags: list[str] = []
    if event.liquidity_usd is not None and event.volume_5m_usd is not None:
        if event.liquidity_usd == 0 and event.volume_5m_usd > 0:
            consistency_flags.append("Positive five-minute volume is reported against zero liquidity.")
        elif event.liquidity_usd > 0 and event.volume_5m_usd > event.liquidity_usd * 20:
            consistency_flags.append("Five-minute USD volume exceeds 20x reported USD liquidity; verify pool and source consistency.")
    # Missing observations are uncertainty, not proof of elevated market risk.
    measured_high_risk = event.liquidity_usd is not None and event.liquidity_usd < 1_000
    measured_medium_risk = (
        (event.liquidity_usd is not None and event.liquidity_usd < 2_500)
        or event.volume_5m_usd == 0
        or (event.tx_count_5m is not None and event.tx_count_5m < 5)
        or (event.market_cap_usd is not None and event.market_cap_usd <= 0)
    )
    if measured_high_risk:
        risk = "high"
    elif measured_medium_risk:
        risk = "medium"
    elif missing:
        risk = "unknown"
    elif risks:
        risk = "medium"
    else:
        risk = "low"

    # Confidence describes evidence reliability, never expected return.
    # Complete fields can still be internally inconsistent.
    confidence = (
        "low" if consistency_flags or coverage < 50
        else "medium" if coverage < 100
        else "high"
    )
    data_quality_status = (
        "inconsistent" if consistency_flags
        else "consistent" if known == total
        else "partial" if known
        else "unknown"
    )
    confidence_basis = (
        "Market metrics contain a consistency warning; confidence is evidence reliability, not a probability of profit."
        if consistency_flags
        else "Based on availability of required market fields; not a probability of profit."
    )
    score_status = "insufficient_data" if known == 0 else "provisional" if known < total else "complete"
    reported_score = None if known == 0 else max(0, min(100, score))
    assessment = TokenAssessment(
        score=reported_score,
        score_status=score_status,
        risk_level=risk,
        confidence=confidence,
        data_coverage=coverage,
        data_quality_status=data_quality_status,
        consistency_flags=tuple(consistency_flags),
        confidence_basis=confidence_basis,
        positive_factors=tuple(positive),
        risk_flags=tuple(risks),
        missing_fields=tuple(missing),
    )
    return asdict(assessment)
