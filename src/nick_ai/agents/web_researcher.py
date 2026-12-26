"""Read-only, deterministic review of user-submitted public research sources.

This handler evaluates source metadata only. It never fetches URLs, bypasses access
controls, or treats an unverified claim as a fact.
"""
from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import urlsplit


_TRUSTED_SUFFIXES = (
    ".gov", ".gov.uk", ".europa.eu", ".who.int", ".un.org",
    ".edu", ".ac.uk", ".github.com", ".docs.python.org",
)
_PRIMARY_HOSTS = {
    "docs.python.org", "fastapi.tiangolo.com", "docs.github.com",
    "solana.com", "pump.fun", "www.sec.gov", "sec.gov",
}


def _source_tier(host: str) -> str:
    if host in _PRIMARY_HOSTS or any(host.endswith(suffix) for suffix in _TRUSTED_SUFFIXES):
        return "higher_trust_domain"
    return "unverified_domain"


def review_research_sources(
    question: str,
    sources: list[dict],
    *,
    accessed_at: datetime | None = None,
) -> dict:
    """Return traceable metadata findings for up to 30 supplied HTTPS sources."""
    objective = question.strip()
    if not objective:
        raise ValueError("Research question must not be empty")
    if len(sources) > 30:
        raise ValueError("A maximum of 30 sources is allowed")
    now = accessed_at or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("accessed_at must be timezone-aware")

    findings: list[dict] = []
    normalized_sources: list[dict] = []
    seen: set[str] = set()
    for index, item in enumerate(sources):
        raw_url = str(item.get("url", "")).strip()
        parsed = urlsplit(raw_url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            findings.append({
                "source_index": index,
                "status": "rejected",
                "reason": "Only public HTTPS URLs without embedded credentials are accepted.",
            })
            continue
        canonical = raw_url.rstrip("/")
        if canonical in seen:
            findings.append({
                "source_index": index,
                "status": "duplicate",
                "reason": "This URL was already supplied; duplicate evidence is not counted twice.",
            })
            continue
        seen.add(canonical)
        host = (parsed.hostname or "").lower()
        tier = _source_tier(host)
        published_at = item.get("published_at")
        age_days = None
        freshness = "unknown"
        date_issue = None
        if published_at:
            try:
                published = datetime.fromisoformat(str(published_at).replace("Z", "+00:00"))
                if published.tzinfo is None:
                    raise ValueError("timezone missing")
                age_days = max(0, (now - published.astimezone(timezone.utc)).days)
                freshness = "recent" if age_days <= 30 else "aging" if age_days <= 365 else "old"
            except (TypeError, ValueError):
                date_issue = "Publication date is invalid or lacks a timezone."
        title = str(item.get("title", "")).strip()
        snippet = str(item.get("snippet", "")).strip()
        flags = []
        if tier == "unverified_domain":
            flags.append("Domain authority has not been independently established.")
        if freshness == "unknown":
            flags.append("Publication date is missing or could not be validated.")
        if freshness == "old":
            flags.append("Source is more than one year old; current claims need newer corroboration.")
        if date_issue:
            flags.append(date_issue)
        normalized_sources.append({
            "url": canonical,
            "host": host,
            "title": title or None,
            "published_at": published_at,
            "domain_tier": tier,
            "freshness": freshness,
            "age_days": age_days,
            "flags": flags,
        })
        findings.append({
            "source_index": index,
            "status": "reviewed_metadata_only",
            "host": host,
            "domain_tier": tier,
            "freshness": freshness,
            "title_present": bool(title),
            "snippet_present": bool(snippet),
            "flags": flags,
        })

    return {
        "question": objective,
        "findings": findings,
        "sources": normalized_sources,
        "source_count_submitted": len(sources),
        "source_count_accepted": len(normalized_sources),
        "analysis_mode": "source_metadata_review_only",
        "limitations": [
            "The handler does not retrieve or read webpage contents; it reviews only supplied URL, title, snippet, and publication date metadata.",
            "A trusted-looking domain suffix is a heuristic, not proof that a page is authentic, accurate, or relevant.",
            "Claims require direct reading and independent corroboration before being treated as verified.",
        ],
        "trading_enabled": False,
    }
