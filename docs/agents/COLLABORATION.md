# Agent collaboration and peer review

## Current execution model

The orchestrator registers eight roles across two teams. Implemented handlers are deterministic, rule-based modules; they are not eight independent autonomous AI workers running in the background.

The token-analysis team contains Hunter, Contrarian, Challenger, and Financial Analyst. Hunter, Contrarian, and Challenger provide the WATCH, WAIT, or REJECT review perspectives used for token disposition. Financial Analyst provides a separate read-only risk summary and is not a fourth vote.

The project-delivery team contains Development Planner, Programmer, Web Researcher, and GitHub Engineer. These roles produce bounded plans, code-task proposals, source-metadata reviews, and reviews of GitHub metadata supplied by the caller. They do not independently crawl the web, fetch GitHub state, edit repository files, execute commands, merge, or deploy.

## Pairwise peer review

The collaboration stage performs directed cross-review among completed voting roles. Each role reviews the evidence and vote of each other eligible voting role. With three completed voting roles, it produces six directed peer-review records.

The report records agreement or disagreement, reviewed evidence, and disagreement pairs. Peer review does not silently rewrite an original vote, fabricate evidence, or claim free-form autonomous debate. `votes_changed_by_peer_review` remains false. Financial Analyst and project-delivery roles are excluded from token vote synthesis.

## Decision synthesis

- Any explicit REJECT vote keeps the conservative result at REJECT.
- Otherwise, any WAIT, disagreement, failed role, or suspended implemented voting role results in WAIT.
- WATCH is possible only when all eligible voting roles agree on WATCH and no eligible role is failed or suspended.
- If no eligible voting role returns a valid result, the result is WAIT.
- Financial Analyst's risk summary is advisory evidence, not a vote.

## Governance and safety

Governance scores completed/failed implemented role executions; planned or suspended roles are not treated as successful work. Reinstatement is audited. Permanent dismissal requires explicit user approval.

The system is research/alert-only. It does not execute trades, connect wallets, sign transactions, submit orders, or transfer assets. Merge and deployment remain user-controlled. All role handlers currently use deterministic rule-based logic; no claim of independent background autonomy or per-role LLM deliberation is made.

## API surfaces

- `GET /api/agents/team` — role registry and implementation counts.
- `GET /api/agents/reviews` — token review and peer-review results.
- `GET /api/agents/contracts` — role input/output contracts and permissions.
- Role-specific planning, research, programmer, and GitHub-metadata review endpoints accept caller-supplied task data; they do not grant the roles additional permissions.
