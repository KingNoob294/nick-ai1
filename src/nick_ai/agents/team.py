"""Registry for the eight HUNTER AI project roles.

Only roles with an implemented handler are marked executable. The current
implemented handlers are deterministic rule-based review perspectives.
"""
from __future__ import annotations

from copy import deepcopy


_TEAM = (
    {
        "id": "financial_analyst",
        "name": "تحلیلگر مالی",
        "purpose": "بررسی ریسک، نقدینگی و شواهد مالی؛ بدون توصیه یا اجرای معامله.",
        "status": "planned",
        "execution_mode": "not_implemented",
        "capabilities": ["risk_review", "financial_metrics"],
    },
    {
        "id": "development_planner",
        "name": "برنامه‌ریز توسعه",
        "purpose": "تبدیل نیازمندی‌ها به نقشه فنی و مراحل توسعه.",
        "status": "planned",
        "execution_mode": "not_implemented",
        "capabilities": ["architecture", "planning"],
    },
    {
        "id": "programmer",
        "name": "برنامه‌نویس",
        "purpose": "پیاده‌سازی تغییرات کد و آزمون‌های نرم‌افزار.",
        "status": "planned",
        "execution_mode": "not_implemented",
        "capabilities": ["implementation", "testing"],
    },
    {
        "id": "web_researcher",
        "name": "پژوهشگر وب",
        "purpose": "گردآوری و ارزیابی اطلاعات از منابع مجاز و مستند.",
        "status": "planned",
        "execution_mode": "not_implemented",
        "capabilities": ["source_research", "evidence_collection"],
    },
    {
        "id": "github_engineer",
        "name": "مهندس GitHub",
        "purpose": "مدیریت تغییرات مخزن، بررسی کد و هماهنگی گردش کار GitHub.",
        "status": "planned",
        "execution_mode": "not_implemented",
        "capabilities": ["repository_review", "ci_coordination"],
    },
    {
        "id": "hunter",
        "name": "شکارچی توکن",
        "purpose": "ارزیابی اولیه توکن با امتیاز و آستانه‌های شفاف.",
        "status": "implemented",
        "execution_mode": "deterministic_rule_based",
        "capabilities": ["token_triage", "market_thresholds"],
    },
    {
        "id": "contrarian",
        "name": "تحلیلگر مخالف",
        "purpose": "جست‌وجوی شواهد منفی و شرایط رد یا انتظار.",
        "status": "implemented",
        "execution_mode": "deterministic_rule_based",
        "capabilities": ["risk_challenge", "rejection_checks"],
    },
    {
        "id": "challenger",
        "name": "ارزیاب مستقل",
        "purpose": "سنجش کیفیت داده، پوشش شواهد و ناسازگاری شاخص‌ها.",
        "status": "implemented",
        "execution_mode": "deterministic_rule_based",
        "capabilities": ["data_quality_review", "consistency_checks"],
    },
)


def get_team_registry() -> list[dict]:
    """Return a defensive copy of the role registry."""
    return deepcopy(list(_TEAM))


def get_team_status() -> dict:
    team = get_team_registry()
    active = [agent for agent in team if agent["status"] == "implemented"]
    planned = [agent for agent in team if agent["status"] == "planned"]
    return {
        "team_size": len(team),
        "implemented_count": len(active),
        "planned_count": len(planned),
        "agents": team,
        "execution_note": (
            "Implemented roles are deterministic rule-based modules, not "
            "independent background AI agents. Planned roles do not execute."
        ),
        "trading_enabled": False,
    }
