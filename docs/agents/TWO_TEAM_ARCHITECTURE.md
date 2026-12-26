# HUNTER AI — Two-team execution architecture

## 1. Token analysis team

| Role | Current implementation | Function |
|---|---|---|
| Hunter | Implemented | Deterministic market-event review perspective |
| Contrarian | Implemented | Deterministic counterargument/review perspective |
| Challenger | Implemented | Deterministic challenge and evidence review |
| Financial Analyst | Implemented | Separate read-only risk metrics and data-quality summary; not a token vote |

The three voting roles use the WATCH, WAIT, or REJECT vocabulary. Financial Analyst reports risk evidence separately and is excluded from vote synthesis. No role predicts profit or executes trades.

## 2. Project delivery team

| Role | Current implementation | Function |
|---|---|---|
| Development Planner | Implemented | Produces a bounded six-phase project plan |
| Programmer | Implemented | Produces a safe code-task/patch proposal and test plan; does not edit files or execute commands |
| Web Researcher | Implemented | Reviews caller-supplied HTTPS source metadata; does not fetch page content or autonomously crawl |
| GitHub Engineer | Implemented | Reviews caller-supplied repository, PR, branch, and CI metadata; does not independently fetch GitHub state |

Project-team outputs are not market votes and must never be passed into token disposition synthesis.

## Execution model and permissions

- All eight role handlers are deterministic rule-based modules, not independent autonomous background AI agents.
- Only roles with an implemented handler can be invoked; all eight are currently implemented.
- Role output validation is specific to each role's contract.
- Role permissions are read/propose only. Programmer does not apply diffs or run commands. Web Researcher and GitHub Engineer analyze supplied metadata only.
- No role has wallet, signing, order, transfer, merge, or deployment permission.
- Merge and deployment remain user-controlled and require explicit user approval.
- Governance scores completed/failed executions; permanent dismissal requires explicit user approval.
- Token collaboration uses the three eligible voting roles; Financial Analyst and project-delivery roles do not cast token votes.
