from __future__ import annotations

import os
from dataclasses import dataclass
from enum import Enum


class PermissionStatus(str, Enum):
    ALLOWED = "allowed"
    REQUIRES_APPROVAL = "requires_approval"
    DENIED = "denied"


# These boundaries are not owner-configurable: they concern access without authority.
NON_OVERRIDABLE_DENIALS = frozenset({
    "unauthorized_access",
    "credential_theft",
    "bypass_access_controls",
})


@dataclass(frozen=True)
class PermissionDecision:
    action: str
    status: PermissionStatus
    reason: str


@dataclass(frozen=True)
class PermissionPolicy:
    """Policy engine kept outside the language model and its prompts."""

    auto_approved: frozenset[str]
    approval_required: frozenset[str]

    @classmethod
    def from_env(cls) -> "PermissionPolicy":
        def read_set(name: str, default: str) -> frozenset[str]:
            raw = os.getenv(name, default)
            return frozenset(item.strip().lower() for item in raw.split(",") if item.strip())

        return cls(
            auto_approved=read_set(
                "NICK_AUTO_APPROVED_ACTIONS",
                "research,read_public,local_sandbox,local_calculation",
            ),
            approval_required=read_set(
                "NICK_APPROVAL_REQUIRED_ACTIONS",
                "modify_project,external_write,deploy,credential_access,account_admin",
            ),
        )

    def evaluate(self, action: str, *, owner_approved: bool = False) -> PermissionDecision:
        normalized = action.strip().lower()
        if not normalized:
            raise ValueError("Action must not be empty")

        if normalized in NON_OVERRIDABLE_DENIALS:
            return PermissionDecision(
                normalized,
                PermissionStatus.DENIED,
                "This action would enable access or control without proper authorization.",
            )

        if normalized in self.auto_approved:
            return PermissionDecision(
                normalized,
                PermissionStatus.ALLOWED,
                "Allowed by the owner's configured policy.",
            )

        if normalized in self.approval_required:
            if owner_approved:
                return PermissionDecision(
                    normalized,
                    PermissionStatus.ALLOWED,
                    "Approved by the owner for this operation.",
                )
            return PermissionDecision(
                normalized,
                PermissionStatus.REQUIRES_APPROVAL,
                "The owner must explicitly approve this operation.",
            )

        return PermissionDecision(
            normalized,
            PermissionStatus.REQUIRES_APPROVAL,
            "Unknown actions require explicit owner approval (deny by default).",
        )


def get_permission_policy() -> PermissionPolicy:
    return PermissionPolicy.from_env()
