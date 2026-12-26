# HUNTER AI — Two-team execution architecture

## 1. Token analysis team
Roles: Hunter, Contrarian, Challenger, Financial Analyst.

This team consumes market events. Its only decision vocabulary is WATCH, WAIT, or
REJECT. Financial Analyst is assigned to this team but remains planned until a
real handler is implemented and tested. No role predicts profit or executes trades.

## 2. Project delivery team
Roles: Development Planner, Programmer, Web Researcher, GitHub Engineer.

This team consumes project, code, research, or repository tasks. Its outputs are
plans, proposed code changes, sourced findings, and repository/CI reviews. These
outputs are not market votes and must never be passed into token disposition
synthesis.

## Execution and permission boundaries
- Only roles with an implemented handler may execute.
- Role output validation is specific to each role's contract.
- The project team has no merge, deploy, wallet, signing, order, or transfer permission.
- Programmer changes are proposals/branch work; GitHub Engineer reports repository
  and CI state. Merge and deployment remain user-controlled.
- Governance scores only completed/failed executions; planned roles are not scored.
- Permanent dismissal requires explicit user approval.
- The current three implemented roles are deterministic rule-based modules, not
  independent background AI agents.
