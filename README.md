# Nick AI

A modular personal AI assistant with a mobile-friendly Persian chat interface, replaceable model providers, persistent conversation history, and a small allow-listed tool system.

## Current capabilities

- FastAPI web server and responsive Persian chat page.
- OpenAI-compatible provider (Hugging Face Inference Providers, OpenRouter, or compatible gateways).
- Ollama provider for a self-hosted model.
- SQLite conversation history, separated by browser session.
- Built-in commands: `/help`, `/time`, safe arithmetic with `/calc 12*(3+4)`, and research mode with `/research <question>`.
- Research planning endpoint: `POST /api/research/plan` returns distinct research strategies, evaluation criteria, validation steps, and fallback rules.
- Research mode asks the configured model to compare multiple approaches, disclose evidence gaps, and recommend reversible experiments.
- Optional Bearer-token protection for the HTTP API.
- Owner-configurable permission policy engine, separate from model prompts. The tool registry now checks each built-in command before execution and emits structured audit events to the application logger. Defaults allow research, public reads, local calculations, and local sandbox actions; higher-impact actions require approval; unknown actions are not auto-approved.
- Automated tests with GitHub Actions.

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
- `GET /api/history/{session_id}` — restore the latest 100 messages for one browser session.
- `DELETE /api/history/{session_id}` — clear one session's stored chat history.

If `NICK_API_TOKEN` is set, send `Authorization: Bearer YOUR_TOKEN` with API requests. The built-in browser page is intended for a private demo with this setting left empty; do not expose a token-protected deployment publicly until a login flow is configured.

## Tests

```bash
pip install -e ".[dev]"
pytest
```

## Research-first architecture and safety

The current research layer creates a structured plan with four complementary strategies: problem decomposition, alternative comparison, evidence review, and controlled experiments. Use `/research <question>` in chat to ask the configured model for a multi-path analysis, or call `POST /api/research/plan` for a deterministic plan without an inference request.

The selected operating model is hybrid: ordinary chat remains direct, research requests use a specialized research prompt, and future specialist model providers can be added behind the provider registry. The selected development model is sandbox-first: experiments must be isolated and reversible; external side effects and deployment require owner approval. This initial increment does not yet execute code changes autonomously, browse the live web, or call other AI providers.

Research outputs must distinguish evidence from assumptions, must not fabricate citations, and must flag facts that need current source verification. Permission policy is configured by the owner through `NICK_AUTO_APPROVED_ACTIONS` and `NICK_APPROVAL_REQUIRED_ACTIONS`, independently of the model prompt. The engine defaults unknown actions to approval-required. Actions involving unauthorized access, credential theft, or bypassing access controls remain denied. The built-in tool registry is wired through the policy engine. Audit events are currently emitted to application logs; durable append-only log storage, signed/expiring owner approval tokens, and an OS-enforced sandbox remain future work. The current built-in tools are limited to help, local time, and calculator; no arbitrary shell or remote system execution is exposed.

## Tests

Run `pytest` after installing the development dependencies. The repository CI workflow is the authoritative remote test result.

Status: research-planning foundation added; live deployment, multi-provider orchestration, sandbox execution, and model credentials still require separate implementation and configuration.


## 24/7 scheduled agent (experimental)

A zero-infrastructure-cost scheduler prototype is available on the
`feature/24-7-agent-scheduler` branch. See
[`docs/24-7-architecture-fa.md`](docs/24-7-architecture-fa.md) for deployment
steps. It uses Cloudflare Workers Cron + D1 to queue and run bounded text
research tasks. The scheduler runs every 15 minutes; it is not a continuously
executing or instant-response process. Model inference still requires an
available provider quota or key, and free inference is not guaranteed.
