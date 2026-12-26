"""Read-only, deterministic GitHub repository and CI evidence review.

The handler reviews metadata supplied by an authorized caller. It does not call
GitHub, fetch repository contents, write files, create commits, merge, or deploy.
"""
from __future__ import annotations

from urllib.parse import urlsplit


_ALLOWED_CI_STATES = {"success", "failure", "cancelled", "in_progress", "queued", "unknown"}


def _github_url(value: str, *, pull_request: bool = False, allow_subpath: bool = False) -> str:
    raw = value.strip()
    parsed = urlsplit(raw)
    if (
        parsed.scheme != "https"
        or parsed.hostname != "github.com"
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Only canonical HTTPS github.com URLs without credentials or query strings are accepted")
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) < 2 or any(part in {".", ".."} for part in parts):
        raise ValueError("Repository URL must identify an owner and repository")
    if pull_request and (len(parts) != 4 or parts[2] != "pull" or not parts[3].isdigit()):
        raise ValueError("Pull request URL must use https://github.com/OWNER/REPO/pull/NUMBER")
    if not pull_request and not allow_subpath and len(parts) != 2:
        raise ValueError("Repository URL must use https://github.com/OWNER/REPO")
    return f"https://github.com/{'/'.join(parts)}"


def review_github_evidence(
    objective: str,
    repository_url: str,
    branch: str,
    *,
    pull_request_url: str | None = None,
    pull_request_state: str = "not_provided",
    ci_runs: list[dict] | None = None,
) -> dict:
    """Assess caller-supplied repository, PR, and CI metadata without side effects."""
    goal = objective.strip()
    if not goal:
        raise ValueError("GitHub review objective must not be empty")
    repo_url = _github_url(repository_url)
    normalized_branch = branch.strip()
    if (
        not normalized_branch
        or len(normalized_branch) > 255
        or normalized_branch.startswith(("/", "-"))
        or ".." in normalized_branch
        or any(char.isspace() for char in normalized_branch)
    ):
        raise ValueError("Branch must be a non-empty, safe Git reference label")
    if pull_request_state not in {"open", "closed", "merged", "draft", "not_provided", "unknown"}:
        raise ValueError("Unsupported pull request state")
    pr_url = _github_url(pull_request_url, pull_request=True) if pull_request_url else None
    if len(ci_runs or []) > 20:
        raise ValueError("A maximum of 20 CI run records is allowed")

    runs = []
    for index, item in enumerate(ci_runs or []):
        state = str(item.get("status", "unknown")).strip().lower()
        if state not in _ALLOWED_CI_STATES:
            state = "unknown"
        name = str(item.get("name", f"CI run {index + 1}")).strip()[:160]
        url = item.get("url")
        normalized_url = _github_url(str(url), allow_subpath=True) if url else None
        runs.append({"name": name or f"CI run {index + 1}", "status": state, "url": normalized_url})

    failures = sum(item["status"] in {"failure", "cancelled"} for item in runs)
    pending = sum(item["status"] in {"queued", "in_progress", "unknown"} for item in runs)
    successes = sum(item["status"] == "success" for item in runs)
    evidence = [
        f"Repository metadata supplied: {repo_url}",
        f"Branch metadata supplied: {normalized_branch}",
    ]
    if pr_url:
        evidence.append(f"Pull request metadata supplied: {pr_url}")
    evidence.extend(
        f"{item['name']}: {item['status']}" for item in runs
    )

    if failures:
        ci_status = "failure"
        gate = "blocked"
        review = "CI evidence contains failed or cancelled runs; investigate before approval."
    elif pending:
        ci_status = "pending_or_unknown"
        gate = "hold"
        review = "Some CI evidence is queued, running, or unknown; wait for a definitive result."
    elif runs and successes == len(runs):
        ci_status = "success"
        gate = "eligible_for_human_review"
        review = "All supplied CI records report success; this is not an approval to merge or deploy."
    else:
        ci_status = "not_verified"
        gate = "hold"
        review = "No complete successful CI evidence was supplied; verification is still required."

    if pull_request_state == "merged":
        gate = "already_merged_review_only"
    elif pull_request_state == "closed":
        gate = "closed_review_only"

    return {
        "agent_id": "github_engineer",
        "objective": goal,
        "repository_url": repo_url,
        "branch": normalized_branch,
        "pull_request_url": pr_url,
        "pull_request_state": pull_request_state,
        "review": review,
        "ci_status": ci_status,
        "ci_run_count": len(runs),
        "ci_success_count": successes,
        "ci_failure_count": failures,
        "ci_pending_count": pending,
        "release_gate": gate,
        "evidence": evidence,
        "analysis_mode": "submitted_github_metadata_review_only",
        "proposal_only": True,
        "repository_modified": False,
        "commands_executed": False,
        "external_actions_executed": False,
        "merge_performed": False,
        "deployment_performed": False,
        "trading_enabled": False,
        "limitations": [
            "The handler does not connect to GitHub or independently retrieve repository, pull request, or workflow data.",
            "Its conclusions are limited to metadata supplied by the caller and must be checked against the live GitHub records.",
            "A successful CI result only makes a change eligible for human review; it does not authorize merge or deployment.",
        ],
    }
