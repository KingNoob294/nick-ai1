# Nick AI

A modular personal AI assistant with a mobile-friendly Persian chat interface, replaceable model providers, persistent conversation history, a permission-checked tool system, and a five-specialist multi-agent workflow.

## Current capabilities

- FastAPI web server and responsive Persian chat page.
- OpenAI-compatible provider (Hugging Face Inference Providers, OpenRouter, or compatible gateways).
- Ollama provider for a self-hosted model.
- SQLite conversation history, separated by browser session.
- Built-in commands: `/help`, `/time`, safe arithmetic with `/calc 12*(3+4)`, research mode with `/research <question>`, and five-agent mode with `/team <task>`.
- Multi-agent orchestration: five specialist model calls run concurrently (financial, development architect, programmer, web scout, and GitHub planning), followed by an orchestrator synthesis call.
- Multi-agent API: `POST /api/multi-agent` with `{"task":"...","session_id":"a-long-random-session-id"}`.
- Research planning endpoint: `POST /api/research/plan` returns distinct research strategies, evaluation criteria, validation steps, and fallback rules.
- Optional Bearer-token protection for the HTTP API.
- Owner-configurable permission policy engine, separate from model prompts. Higher-impact actions require approval; unknown actions are not auto-approved.
- Automated tests with GitHub Actions.

## Multi-agent scope and limitations

The five specialists currently perform concurrent analysis using the configured model provider. The orchestrator combines their reports into one prioritized answer. This is a real multi-call orchestration workflow, but it does not yet create five permanently running services or independent background workers.

The Web Scout role currently produces a source-checking plan; live web and messaging-platform access requires approved connectors/adapters. The GitHub role currently produces repository/code-review plans; direct repository search, file modification, commits, and pull requests require a separately integrated GitHub adapter with narrowly scoped credentials. The model is explicitly instructed not to claim that browsing, messaging, testing, or repository actions occurred unless an external tool confirms them.

A single user request invokes five specialist model calls plus one synthesis call. Provider usage limits and costs therefore apply. The workflow is synchronous from the user's perspective and can take longer than ordinary chat. Failed specialists are reported as unavailable; all specialists failing returns an error.

## Run locally

Requires Python 3.11 or newer.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

Set environment variables from `.env.example` in your shell or hosting dashboard, then run:

```bash
nick-ai
```

Open `http://localhost:8000`.

On Windows, activate the environment with `.venv\\Scripts\\activate`.

## Configure a hosted model

Set these environment variables in the hosting provider:

- `NICK_PROVIDER=openai_compatible`
- `NICK_API_BASE=https://router.huggingface.co/v1`
- `NICK_API_KEY` to your private provider token
- `NICK_MODEL` to a model currently supported by that provider

The model endpoint and model availability depend on the inference provider, account limits, and region. A free tier is not guaranteed to have unlimited or uninterrupted inference. Never commit API tokens to GitHub.

For Ollama, set `NICK_PROVIDER=ollama`, `NICK_OLLAMA_URL` to the reachable Ollama server URL, and `NICK_MODEL` to an installed model name. Ollama must be reachable from the machine running Nick AI; localhost on a cloud host is not your phone.

## Deploy from a phone with Render

1. Sign in to Render and choose **New + → Blueprint**.
2. Connect the GitHub repository `KingNoob294/nick-ai1`.
3. Let Render read `render.yaml` and create the web service.
4. In the service environment settings, add `NICK_API_KEY` as a secret. Choose a supported model/provider and update `NICK_MODEL` if necessary.
5. Wait for deployment, then open the service URL. The chat page is the home page; `/health` checks server status.

The free web service may sleep when idle. Its local filesystem can be temporary, so SQLite history may be lost after a restart or redeploy. Persistent memory for long-term use needs a persistent disk or managed database. Do not put private keys or personal sensitive data into a public demo.

## API

- `GET /health` — service and provider status (never returns the secret).
- `POST /api/chat` — JSON body: `{"message":"Hello","session_id":"a-long-random-session-id"}`.
- `POST /api/multi-agent` — run five specialists in parallel and return their reports plus the orchestrator synthesis.
- `GET /api/history/{session_id}` — restore the latest 100 messages for one browser session.
- `DELETE /api/history/{session_id}` — clear one session's stored chat history.

If `NICK_API_TOKEN` is set, send `Authorization: Bearer YOUR_TOKEN` with API requests. The built-in browser page is intended for a private demo with this setting left empty; do not expose a token-protected deployment publicly until a login flow is configured.

## Tests

```bash
pip install -e ".[dev]"
pytest
```

## Security and operating rules

- Distinguish evidence from assumptions; never fabricate citations or claim live research without source results.
- The permission policy is authoritative for application actions. Unknown actions require approval.
- Never access systems or data without authorization, bypass authentication, or collect credentials.
- Check repository licenses and attribution obligations before reusing code.
- External writes, deployment, account changes, and credential access must require owner approval.
- Keep secrets out of source control and logs.

The multi-agent workflow is an initial orchestration foundation. Persistent independent workers, durable audit storage, live web/messaging adapters, and a permissioned GitHub execution adapter remain separate implementation steps.
