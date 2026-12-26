# HUNTER AI Team Architecture — Stage 1

## Current implementation state

The team registry contains eight project roles. It is an honest capability registry, not a claim that eight autonomous AI workers are running.

| Role | Current state | Execution |
|---|---|---|
| Financial analyst | Planned | Not implemented |
| Development planner | Planned | Not implemented |
| Programmer | Planned | Not implemented |
| Web researcher | Planned | Not implemented |
| GitHub engineer | Planned | Not implemented |
| Hunter | Implemented | Deterministic rule-based handler |
| Contrarian analyst | Implemented | Deterministic rule-based handler |
| Challenger | Implemented | Deterministic rule-based handler |

## Orchestrator

`src/nick_ai/orchestrator.py` is the central coordinator for market-event reviews. It invokes the existing three implemented review perspectives, records each role's status and result, and explicitly marks the other five roles as `not_implemented`.

This stage does not create independent background workers, call external LLM agents, or perform autonomous GitHub operations. It does not connect wallets, sign transactions, submit orders, buy, sell, or transfer assets.

## Read-only API

- `GET /api/agents/team` — returns the eight-role registry and implementation counts.
- `GET /api/agents/reviews?limit=50` — coordinates deterministic reviews for recent market events. The limit must be between 1 and 500.

Both endpoints are read-only. Review outputs are heuristic research signals, not investment advice or predictions of profit.

## Next stages

1. Add task contracts, validation, execution records, timeouts, and isolated error handling.
2. Implement and test each planned role one at a time.
3. Add controlled collaboration and evidence hand-offs.
4. Only after backend architecture is validated, resume Android app activation and UI work.
