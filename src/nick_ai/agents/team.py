"""Registry and explicit separation for the two HUNTER AI teams."""
from __future__ import annotations

from copy import deepcopy

from .contracts import PROJECT_DELIVERY_AGENT_IDS, TOKEN_ANALYSIS_AGENT_IDS


_TEAM = (
    {
        "id": "hunter", "team_id": "token_analysis", "name": "شکارچی توکن",
        "purpose": "ارزیابی اولیه توکن با امتیاز و آستانه‌های شفاف.",
        "status": "implemented", "execution_mode": "deterministic_rule_based",
        "capabilities": ["token_triage", "market_thresholds"],
    },
    {
        "id": "contrarian", "team_id": "token_analysis", "name": "تحلیلگر مخالف",
        "purpose": "جست‌وجوی شواهد منفی و شرایط رد یا انتظار.",
        "status": "implemented", "execution_mode": "deterministic_rule_based",
        "capabilities": ["risk_challenge", "rejection_checks"],
    },
    {
        "id": "challenger", "team_id": "token_analysis", "name": "ارزیاب مستقل",
        "purpose": "سنجش کیفیت داده، پوشش شواهد و ناسازگاری شاخص‌ها.",
        "status": "implemented", "execution_mode": "deterministic_rule_based",
        "capabilities": ["data_quality_review", "consistency_checks"],
    },
    {
        "id": "financial_analyst", "team_id": "token_analysis", "name": "تحلیلگر مالی",
        "purpose": "بررسی ریسک، نقدینگی، حجم و جریان سرمایه؛ بدون پیش‌بینی سود یا اجرای معامله.",
        "status": "implemented", "execution_mode": "deterministic_rule_based",
        "capabilities": ["risk_review", "financial_metrics", "liquidity_analysis", "volume_analysis"],
    },
    {
        "id": "development_planner", "team_id": "project_delivery", "name": "برنامه‌ریز توسعه",
        "purpose": "تبدیل نیازمندی‌ها به نقشه فنی، وظایف و وابستگی‌ها.",
        "status": "implemented", "execution_mode": "deterministic_rule_based",
        "capabilities": ["architecture", "task_decomposition", "dependency_mapping", "acceptance_criteria"],
    },
    {
        "id": "programmer", "team_id": "project_delivery", "name": "برنامه‌نویس",
        "purpose": "پیشنهاد و پیاده‌سازی تغییرات کد و آزمون‌ها در شاخه کاری؛ بدون ادغام مستقل.",
        "status": "implemented", "execution_mode": "deterministic_rule_based",
        "capabilities": ["code_task_decomposition", "patch_proposal", "test_design"],
    },
    {
        "id": "web_researcher", "team_id": "project_delivery", "name": "پژوهشگر وب",
        "purpose": "ارزیابی منابع عمومی ارائه‌شده، اعتبار دامنه، تازگی و کیفیت شواهد؛ بدون جعل منبع یا واکشی خودکار.",
        "status": "implemented", "execution_mode": "deterministic_rule_based",
        "capabilities": ["source_metadata_review", "source_quality_flags", "evidence_collection"],
    },
    {
        "id": "github_engineer", "team_id": "project_delivery", "name": "مهندس GitHub",
        "purpose": "بررسی مخزن، شاخه‌ها، درخواست‌های ادغام و CI؛ بدون Merge یا Deploy مستقل.",
        "status": "implemented", "execution_mode": "deterministic_rule_based",
        "capabilities": ["repository_review", "pull_request_review", "ci_evidence_review", "release_gate_assessment"],
    },
)

_TEAM_DEFINITIONS = {
    "token_analysis": {
        "id": "token_analysis", "name": "تیم تحلیل توکن",
        "purpose": "تحلیل رویدادهای بازار و تولید وضعیت WATCH/WAIT/REJECT.",
        "agent_ids": list(TOKEN_ANALYSIS_AGENT_IDS),
        "decision_domain": "token_event_review",
    },
    "project_delivery": {
        "id": "project_delivery", "name": "تیم توسعه و پژوهش پروژه",
        "purpose": "برنامه‌ریزی، کدنویسی پیشنهادی، پژوهش منابع و بررسی GitHub.",
        "agent_ids": list(PROJECT_DELIVERY_AGENT_IDS),
        "decision_domain": "project_task_delivery",
    },
}


def get_team_registry() -> list[dict]:
    return deepcopy(list(_TEAM))


def get_team_groups() -> dict:
    """Return two isolated team definitions with their current role records."""
    by_id = {agent["id"]: agent for agent in get_team_registry()}
    return {
        team_id: {**deepcopy(definition), "agents": [deepcopy(by_id[item]) for item in definition["agent_ids"]]}
        for team_id, definition in _TEAM_DEFINITIONS.items()
    }


def get_team_status() -> dict:
    team = get_team_registry()
    active = [agent for agent in team if agent["status"] == "implemented"]
    planned = [agent for agent in team if agent["status"] == "planned"]
    groups = get_team_groups()
    return {
        "team_size": len(team),
        "implemented_count": len(active),
        "planned_count": len(planned),
        "agents": team,
        "teams": groups,
        "execution_note": (
            "Implemented roles are deterministic rule-based modules, not "
            "independent background AI agents. Planned roles do not execute. "
            "The project-delivery team cannot cast token-market votes."
        ),
        "trading_enabled": False,
    }
