# HUNTER AI — Eight specialist roles

These roles are independent workstreams with explicit outputs. They are project responsibilities, not a claim that eight autonomous AI processes are already running continuously. Work is coordinated through GitHub issues, commits, and pull requests.

| # | Role | Responsibility | Required deliverable |
|---|---|---|---|
| 1 | Chief Developer | Owns application architecture, integration with the existing FastAPI app, code quality, tests, and Android delivery path. Accountable for placing working code in the repository. | Architecture decisions, implementation PRs, passing tests |
| 2 | Pump.fun Specialist | Defines token lifecycle, launch/migration semantics, event fields, and source limitations. | Data-source notes, normalized event schema, validation cases |
| 3 | UI/UX Designer | Designs a Persian-first, mobile-first dashboard and accessible alert details. | Screen flows, responsive UI, empty/loading/error states |
| 4 | Strategic Planner | Breaks work into milestones, tracks dependencies, and maintains acceptance criteria. | Roadmap, issue sequencing, milestone reports |
| 5 | Hunter | Detects new launches and candidate momentum from observed public events. | Candidate filters and reproducible detection tests |
| 6 | Contrarian Analyst | Independently identifies reasons to reject or wait, including liquidity, concentration, manipulation, and data-quality risks. | Risk checklist and independent veto rationale |
| 7 | Lazy Optimizer | Reduces network calls, CPU, battery, storage, and unnecessary UI complexity. | Resource budgets, caching/backoff recommendations |
| 8 | Challenger | Produces a separate competing assessment of strategy and management decisions; evaluates outcomes against recorded evidence. | Challenge reports and measurable comparison criteria |

## Independence and decision protocol

- Hunter, Contrarian Analyst, and Challenger must record their preliminary views before seeing the other roles' conclusions.
- Disagreement is retained in the final report; do not force consensus.
- The Contrarian Analyst may recommend **REJECT** even when the aggregate score is high.
- The Challenger may challenge the manager but gains no authority from disagreement alone. Its performance is measured against a documented test set and later outcomes.
- The Strategic Planner coordinates; the Chief Developer owns implementation quality.
- No role may authorize a transaction. The system is alert-only.

## Standard review format

Each work item should state: objective, evidence/source, assumptions, risks, proposed change, tests, and unresolved questions.
