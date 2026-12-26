# HUNTER AI Team Architecture

## Current implementation state

The team registry contains eight implemented role handlers across two teams. "Implemented" means a deterministic rule-based handler and API contract exist; it does not mean eight autonomous AI workers run independently in the background.

| Team | Role | Current state | Execution boundary |
|---|---|---|---|
| Token analysis | Hunter | Implemented | Deterministic rule-based vote perspective |
| Token analysis | Contrarian | Implemented | Deterministic rule-based vote perspective |
| Token analysis | Challenger | Implemented | Deterministic rule-based vote perspective |
| Token analysis | Financial Analyst | Implemented | Separate read-only risk summary; no vote |
| Project delivery | Development Planner | Implemented | Produces project plans only |
| Project delivery | Programmer | Implemented | Produces patch proposals and tests; no file edits or command execution |
| Project delivery | Web Researcher | Implemented | Reviews supplied source metadata; does not fetch page content |
| Project delivery | GitHub Engineer | Implemented | Reviews supplied GitHub metadata; does not fetch GitHub state independently |

## Orchestrator and collaboration

`src/nick_ai/orchestrator.py` coordinates deterministic review handlers. The token disposition uses Hunter, Contrarian, and Challenger. Financial Analyst contributes advisory risk evidence but is excluded from the vote. Project-delivery roles handle project tasks and cannot influence token votes.

Pairwise peer review is a deterministic protocol, not autonomous debate. It records directed reviews and disagreements without rewriting original votes.

## Read-only API

- `GET /api/agents/team` — returns the eight-role registry and implementation counts.
- `GET /api/agents/reviews?limit=50` — returns token reviews and collaboration evidence.
- `GET /api/agents/contracts` — returns role contracts and permission boundaries.
- `POST /api/agents/plan` — creates a project plan proposal.
- `POST /api/agents/programmer` — creates a bounded code-task proposal.
- `POST /api/agents/research` — reviews caller-supplied source metadata.
- `POST /api/agents/github-engineer` — reviews caller-supplied GitHub metadata.

These handlers are deterministic and bounded. The Web Researcher does not fetch or read the linked page. GitHub Engineer does not call GitHub itself. Programmer does not create or apply source diffs. These limitations must be reflected in any user-facing status.

## Safety and governance

The project remains research/alert-only. No role can connect wallets, access private keys, sign transactions, submit orders, buy, sell, or transfer assets. No role can merge a pull request or deploy a service. Permanent role dismissal requires explicit user approval. Merge and deployment remain user-controlled.

## Next stages

1. Validate backend behavior and data-source reliability through CI.
2. Build the debug APK in CI and inspect the artifact; separately perform physical-device testing.
3. Obtain human review of the draft PR before any merge decision.
4. Only after explicit user approval, consider merging or deploying. Neither action is implied by successful tests.
