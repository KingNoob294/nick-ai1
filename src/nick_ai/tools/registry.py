from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Callable, TypeVar

from ..permissions import PermissionStatus, get_permission_policy

T = TypeVar("T")
logger = logging.getLogger("nick_ai.audit")


class ToolRegistry:
    """Tool execution gateway: every registered action is checked and audited."""

    def __init__(self, policy=None):
        self.policy = policy or get_permission_policy()

    def _audit(self, *, action: str, status: str, reason: str, outcome: str) -> None:
        # Structured application log; production deployments should ship logs to
        # persistent, access-controlled storage.
        logger.info(json.dumps({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action": action,
            "permission_status": status,
            "reason": reason,
            "outcome": outcome,
        }, ensure_ascii=False))

    def execute(
        self,
        action: str,
        operation: Callable[[], T],
        *,
        owner_approved: bool = False,
    ) -> T | None:
        """Run an operation only after policy authorization.

        owner_approved is an internal integration hook, not an HTTP/API input.
        A future approval workflow must validate a signed, expiring owner token
        before passing True here.
        """
        decision = self.policy.evaluate(action, owner_approved=owner_approved)
        if decision.status != PermissionStatus.ALLOWED:
            self._audit(
                action=decision.action,
                status=decision.status.value,
                reason=decision.reason,
                outcome="not_executed",
            )
            return None

        try:
            result = operation()
        except Exception:
            self._audit(
                action=decision.action,
                status=decision.status.value,
                reason=decision.reason,
                outcome="failed",
            )
            raise

        self._audit(
            action=decision.action,
            status=decision.status.value,
            reason=decision.reason,
            outcome="succeeded",
        )
        return result

    def execute_command(self, text: str) -> str | None:
        command = text.strip()
        if command == "/help":
            action = "read_public"
            operation = lambda: "دستورهای آماده: /help ، /time ، /calc 12*(3+4)"
        elif command == "/time":
            from datetime import datetime
            action = "read_public"
            operation = lambda: datetime.now().astimezone().strftime(
                "زمان محلی سرور: %Y-%m-%d %H:%M:%S %Z"
            )
        elif command.startswith("/calc "):
            from .calculator import calculate
            action = "local_calculation"
            expression = command[6:]
            operation = lambda: calculate(expression)
        else:
            return None

        try:
            result = self.execute(action, operation)
        except (ValueError, SyntaxError, ZeroDivisionError, OverflowError) as exc:
            return f"خطای محاسبه: {exc}"

        if result is None:
            return "این عملیات طبق سیاست فعلی مجاز نیست یا به تأیید مالک نیاز دارد."
        return str(result)
