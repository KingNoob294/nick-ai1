"""Read-only, deterministic financial risk analysis for token market events.

This module describes observed market conditions. It does not forecast returns,
rank tokens, issue trade instructions, or infer missing market data.
"""
from __future__ import annotations

from ..hunter.models import MarketEvent


def analyze_financial_risk(event: MarketEvent) -> dict:
    """Summarize liquidity, short-window activity, valuation context and data quality."""
    fields = {
        "liquidity_usd": event.liquidity_usd,
        "volume_5m_usd": event.volume_5m_usd,
        "tx_count_5m": event.tx_count_5m,
        "market_cap_usd": event.market_cap_usd,
    }
    missing = [name for name, value in fields.items() if value is None]
    coverage = round((len(fields) - len(missing)) / len(fields) * 100)
    liquidity = event.liquidity_usd
    volume = event.volume_5m_usd
    tx_count = event.tx_count_5m
    market_cap = event.market_cap_usd
    flags: list[str] = []
    evidence: list[str] = [
        f"Input source: {event.source}.",
        f"Observation timestamp: {event.observed_at.isoformat()}.",
    ]

    if liquidity is None:
        flags.append("Liquidity is unavailable; exit capacity cannot be assessed.")
    elif liquidity < 1_000:
        flags.append("Reported pool liquidity is below $1,000.")
    elif liquidity < 2_500:
        flags.append("Reported pool liquidity is below $2,500.")
    elif liquidity < 10_000:
        flags.append("Reported pool liquidity is below $10,000.")
    else:
        evidence.append("Reported pool liquidity is at least $10,000.")

    turnover = None
    if liquidity is not None and volume is not None:
        if liquidity > 0:
            turnover = round(volume / liquidity, 4)
            if turnover > 20:
                flags.append("Five-minute volume exceeds 20x reported liquidity; verify pool and source consistency.")
            elif turnover > 5:
                flags.append("Five-minute volume exceeds 5x reported liquidity; short-window turnover is unusually high.")
        elif volume > 0:
            flags.append("Positive five-minute volume is reported against zero liquidity.")

    if volume is None:
        flags.append("Five-minute USD volume is unavailable.")
    elif volume == 0:
        flags.append("No five-minute USD volume is reported.")

    if tx_count is None:
        flags.append("Five-minute transaction count is unavailable.")
    elif tx_count < 5:
        flags.append("Fewer than five transactions are reported in five minutes.")

    liquidity_to_market_cap_pct = None
    if liquidity is not None and market_cap is not None and market_cap > 0:
        liquidity_to_market_cap_pct = round(liquidity / market_cap * 100, 4)

    if market_cap is None:
        flags.append("Market capitalization is unavailable.")
    elif market_cap <= 0:
        flags.append("Reported market capitalization is zero or invalid.")

    if missing:
        risk_level = "unknown" if len(missing) == len(fields) else "incomplete"
    elif liquidity is not None and liquidity < 1_000:
        risk_level = "high"
    elif flags:
        risk_level = "elevated"
    else:
        risk_level = "observed_metrics_without_flag"

    if event.market_data_status in {"partial", "unavailable", "pending"} and event.market_data_status != "complete":
        data_quality = event.market_data_status
    elif missing:
        data_quality = "partial"
    else:
        data_quality = "complete"

    metrics = {
        **fields,
        "five_minute_volume_to_liquidity": turnover,
        "liquidity_to_market_cap_pct": liquidity_to_market_cap_pct,
        "data_coverage_pct": coverage,
        "missing_fields": missing,
        "data_quality": data_quality,
        "risk_level": risk_level,
    }
    evidence.extend(f"{name}={value!r}" for name, value in fields.items())
    evidence.extend(flags)
    if event.market_data_note:
        evidence.append(f"Market data note: {event.market_data_note}")

    summary = (
        f"Observed risk level: {risk_level}; market-data coverage: {coverage}%. "
        + ("Key cautions: " + " ".join(flags) if flags else "No configured risk flag was triggered by the available metrics.")
        + " This is a snapshot assessment, not a prediction of returns or a trading recommendation."
    )
    return {
        "risk_summary": summary,
        "metrics": metrics,
        "evidence": evidence,
        "analysis_mode": "deterministic_rule_based",
        "advisory_only": True,
        "trading_enabled": False,
    }
