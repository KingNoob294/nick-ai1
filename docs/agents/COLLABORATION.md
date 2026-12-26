# Agent collaboration and peer review

## Current execution model

The orchestrator runs the three implemented review roles (Hunter, Contrarian, Challenger) using deterministic, rule-based handlers. The other five registered roles remain planned and are not represented as active workers.

Each implemented role first produces its own independent vote and evidence. The collaboration stage then performs a pairwise cross-review: every completed role reviews the evidence and vote of each other completed role. The report records agreement or disagreement, the reviewed evidence, and disagreement pairs.

Peer review does not silently rewrite an agent's original vote, fabricate evidence, or claim free-form autonomous debate. It is an auditable deterministic protocol. With three completed roles, it produces six directed peer-review records.

## Decision synthesis

- Any explicit REJECT vote keeps the conservative result at REJECT.
- Otherwise, any WAIT, disagreement, failed role, or suspended implemented role results in WAIT.
- WATCH is possible only when all available implemented roles agree on WATCH and no role is failed or suspended.
- If no implemented role returns a valid result, the result is WAIT.

The API endpoint GET /api/agents/reviews returns the independent role results and a collaboration object containing peer reviews, vote counts, disagreement pairs, and the final disposition.

## Safety and limitations

This system is research/alert-only. It does not execute trades, connect wallets, sign transactions, or submit orders. Peer review is deterministic and does not use a separate LLM call per role. Five planned roles must be implemented and tested before they can participate in collaboration. Performance governance continues to score only completed, implemented roles.