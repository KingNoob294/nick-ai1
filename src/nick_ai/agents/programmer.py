"""Deterministic, bounded code-task decomposition for the Programmer role.

This handler proposes implementation patches and verification cases. It does not
write files, execute commands, commit, merge, or deploy.
"""
from __future__ import annotations

from pathlib import PurePosixPath


_FORBIDDEN_PARTS = {".git", ".env", "secrets", "credentials", "id_rsa"}
_FORBIDDEN_SUFFIXES = {".pem", ".key", ".p12", ".pfx"}


def _is_sensitive_part(part: str) -> bool:
    lowered = part.lower()
    return (
        lowered in _FORBIDDEN_PARTS
        or lowered.startswith(".env.")
        or lowered in {".ssh", ".aws", ".azure", ".gnupg"}
    )


def _normalize_paths(paths: list[str] | None) -> list[str]:
    normalized: list[str] = []
    for raw in paths or []:
        value = str(raw).strip().replace("\\", "/")
        path = PurePosixPath(value)
        parts = path.parts
        if (
            not value
            or value.startswith("/")
            or any(part in {"", ".", ".."} for part in parts)
            or any(_is_sensitive_part(part) for part in parts)
            or path.suffix.lower() in _FORBIDDEN_SUFFIXES
        ):
            raise ValueError("Target paths must be safe repository-relative source or test paths")
        canonical = str(path)
        if canonical not in normalized:
            normalized.append(canonical)
    if len(normalized) > 20:
        raise ValueError("A maximum of 20 target paths is allowed")
    return normalized


def build_programmer_task(
    objective: str,
    target_files: list[str] | None = None,
    constraints: list[str] | None = None,
    *,
    context: str = "",
) -> dict:
    """Return a reviewable patch proposal; never performs repository mutations."""
    normalized_objective = objective.strip()
    if not normalized_objective:
        raise ValueError("Code task objective must not be empty")
    paths = _normalize_paths(target_files)
    normalized_constraints: list[str] = []
    for item in constraints or []:
        value = str(item).strip()
        if value and value not in normalized_constraints:
            normalized_constraints.append(value)
    if len(normalized_constraints) > 20:
        raise ValueError("A maximum of 20 constraints is allowed")

    patch_plan = []
    if paths:
        for path in paths:
            patch_plan.append({
                "target": path,
                "change": "Inspect the current implementation, make the smallest change that satisfies the objective, and preserve existing public interfaces unless explicitly required.",
                "safety_checks": [
                    "Do not add secrets, credentials, private keys, or environment files.",
                    "Do not introduce trading, wallet signing, transfers, merge, or deployment behavior.",
                    "Keep the diff focused and document any compatibility impact.",
                ],
            })
    else:
        patch_plan.append({
            "target": "to_be_selected_after_repository_inspection",
            "change": "Identify the smallest relevant module and propose a focused patch before editing.",
            "safety_checks": [
                "Confirm the target file and existing behavior before modification.",
                "Do not add secrets, credentials, private keys, or environment files.",
                "Do not introduce trading, wallet signing, transfers, merge, or deployment behavior.",
            ],
        })

    tests = [
        {"id": "happy_path", "purpose": "Verify the requested behavior with valid representative input."},
        {"id": "invalid_input", "purpose": "Verify malformed, missing, and out-of-range input is rejected safely."},
        {"id": "regression", "purpose": "Verify existing behavior and public API contracts remain unchanged."},
        {"id": "permission_boundary", "purpose": "Verify no unauthorized external side effect or privileged action is possible."},
    ]
    return {
        "agent_id": "programmer",
        "objective": normalized_objective,
        "context": context.strip() or None,
        "target_files": paths,
        "constraints": normalized_constraints,
        "patch_plan": patch_plan,
        "tests": tests,
        "execution_mode": "deterministic_rule_based",
        "proposal_only": True,
        "repository_modified": False,
        "commands_executed": False,
        "external_actions_executed": False,
        "trading_enabled": False,
        "limitations": [
            "This role creates a structured patch proposal; it does not author or apply source-code diffs.",
            "A human-controlled implementation and CI run are required before review or release.",
        ],
    }
