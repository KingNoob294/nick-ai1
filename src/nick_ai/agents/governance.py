"""Persistent, evidence-based performance governance for implemented agents."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any


class AgentGovernanceStore:
    """SQLite audit ledger; unimplemented or unassigned agents are never scored."""

    def __init__(self, database_path: str):
        path = Path(database_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.database_path = str(path)
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS agent_task_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    agent_id TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    error TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS agent_governance_state (
                    agent_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL DEFAULT 'active',
                    reason TEXT,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS agent_governance_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)

    def _connect(self):
        return sqlite3.connect(self.database_path)

    def is_suspended(self, agent_id: str) -> bool:
        with self._connect() as db:
            row = db.execute(
                "SELECT status FROM agent_governance_state WHERE agent_id = ?",
                (agent_id,),
            ).fetchone()
        return bool(row and row[0] == "suspended")

    def record_review(self, task_id: str, results: list[dict[str, Any]]) -> None:
        with self._connect() as db:
            for item in results:
                agent_id = item.get("agent_id")
                status = item.get("status")
                if status not in {"completed", "failed"}:
                    continue
                current = db.execute(
                    "SELECT status FROM agent_governance_state WHERE agent_id = ?",
                    (agent_id,),
                ).fetchone()
                if current and current[0] == "suspended":
                    continue
                db.execute(
                    "INSERT OR IGNORE INTO agent_task_metrics(task_id, agent_id, outcome, error) VALUES (?, ?, ?, ?)",
                    (task_id, agent_id, status, item.get("error")),
                )
                rows = db.execute(
                    "SELECT outcome FROM agent_task_metrics WHERE agent_id = ? ORDER BY id DESC LIMIT 10",
                    (agent_id,),
                ).fetchall()
                outcomes = [row[0] for row in rows]
                success_rate = sum(value == "completed" for value in outcomes) / len(outcomes)
                consecutive_failures = 0
                for value in outcomes:
                    if value != "failed":
                        break
                    consecutive_failures += 1
                reason = None
                if len(outcomes) >= 5 and success_rate < 0.5:
                    reason = f"success_rate_below_50_percent_over_{len(outcomes)}_tasks"
                elif consecutive_failures >= 3:
                    reason = "three_consecutive_contract_or_execution_failures"
                if reason:
                    db.execute(
                        """INSERT INTO agent_governance_state(agent_id, status, reason, updated_at)
                           VALUES (?, 'suspended', ?, CURRENT_TIMESTAMP)
                           ON CONFLICT(agent_id) DO UPDATE SET status='suspended',
                           reason=excluded.reason, updated_at=CURRENT_TIMESTAMP""",
                        (agent_id, reason),
                    )
                    db.execute(
                        "INSERT INTO agent_governance_audit(agent_id, action, reason) VALUES (?, 'temporary_suspend', ?)",
                        (agent_id, reason),
                    )

    def reinstate(self, agent_id: str, reason: str) -> bool:
        with self._connect() as db:
            row = db.execute(
                "SELECT status FROM agent_governance_state WHERE agent_id = ?",
                (agent_id,),
            ).fetchone()
            if not row or row[0] != "suspended":
                return False
            db.execute(
                "UPDATE agent_governance_state SET status='active', reason=?, updated_at=CURRENT_TIMESTAMP WHERE agent_id=?",
                (reason, agent_id),
            )
            db.execute(
                "INSERT INTO agent_governance_audit(agent_id, action, reason) VALUES (?, 'reinstate', ?)",
                (agent_id, reason),
            )
        return True

    def report(self) -> dict[str, Any]:
        with self._connect() as db:
            agents = db.execute(
                "SELECT agent_id, status, reason FROM agent_governance_state ORDER BY agent_id"
            ).fetchall()
            metrics = db.execute(
                """SELECT agent_id, COUNT(*), SUM(CASE WHEN outcome='completed' THEN 1 ELSE 0 END)
                   FROM (SELECT agent_id, outcome, id FROM agent_task_metrics
                         ORDER BY id DESC) GROUP BY agent_id"""
            ).fetchall()
            audit = db.execute(
                "SELECT agent_id, action, reason, created_at FROM agent_governance_audit ORDER BY id DESC LIMIT 100"
            ).fetchall()
        state = {row[0]: {"status": row[1], "reason": row[2]} for row in agents}
        scores = {
            row[0]: {"evaluated_tasks": row[1], "successful_tasks": row[2],
                     "success_rate_pct": round(100 * row[2] / row[1], 1) if row[1] else None}
            for row in metrics
        }
        return {
            "agents": {
                key: {**scores.get(key, {"evaluated_tasks": 0, "successful_tasks": 0, "success_rate_pct": None}),
                      **state.get(key, {"status": "active", "reason": None})}
                for key in sorted(set(scores) | set(state))
            },
            "audit": [
                {"agent_id": row[0], "action": row[1], "reason": row[2], "created_at": row[3]}
                for row in audit
            ],
            "policy": {
                "minimum_tasks_for_rate_rule": 5,
                "rolling_window_tasks": 10,
                "temporary_suspend_if_success_rate_below_pct": 50,
                "temporary_suspend_after_consecutive_failures": 3,
                "permanent_dismissal_requires_explicit_user_approval": True,
                "unimplemented_or_unassigned_agents_are_not_scored": True,
            },
        }
