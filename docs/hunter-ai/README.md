# HUNTER AI — Android-first research module

HUNTER AI is a research-only token discovery and risk-analysis module inside Nick AI. The first target is an Android-friendly experience backed by the existing FastAPI application.

## Operating boundary

- Mode: **alert-only**. No buying, selling, wallet connection, signing, or transfer execution.
- Initial market: Pump.fun / Solana token-launch data.
- Data collection: read-only public market stream or documented public data source. Third-party sources must be clearly identified as unofficial.
- Secrets: never put provider/API secrets in Android client code, browser bundles, commits, issues, or logs.
- Reliability: Android background execution is best-effort; do not promise uninterrupted 24/7 monitoring from a phone.
- Evidence: every score and alert must show source, observation time, missing data, and reasons.

## Existing application

This repository already contains a FastAPI application and a mobile-friendly Persian chat UI. HUNTER AI should be added as a modular feature and must not replace or break Nick AI's existing chat, provider registry, permission policy, or tests.

## Eight specialist roles

See [AGENTS.md](AGENTS.md).

## Initial screen specification

See [UI_SPEC.md](UI_SPEC.md).

## Delivery plan

See [ROADMAP.md](ROADMAP.md).

## First milestone

1. Preserve the current application and CI.
2. Add HUNTER AI design documents and task tracking.
3. Build a read-only mobile dashboard shell.
4. Add a provider-neutral market-event interface.
5. Add event storage and transparent risk scoring.
6. Add tests and only then connect a live public stream.

No live trading functionality is in scope.


## Android APK build

The repository includes a Capacitor Android wrapper. GitHub Actions builds a debug APK and publishes it as the `hunter-ai-debug-apk` artifact. The APK is a test build, not a Play Store release or signed production package.

To connect the Android app to a deployed Nick AI backend, open the dashboard's server settings and enter its HTTPS base URL (for example, `https://your-host.example`). The API URL is stored locally on the device; no API credential is embedded in the Android bundle. The backend must expose the HUNTER endpoints and permit the app origin through its CORS policy. Use HTTPS only.

The app does not contain a bundled backend server. A reachable backend deployment is required for live API data. No wallet, trading, transaction signing, or transfer capability is included.


## Optional live read-only PumpPortal feed

The backend now contains an opt-in server-side WebSocket consumer for PumpPortal's unofficial public data stream. It subscribes only to `subscribeNewToken`, normalizes token identity fields, stores observations in the bounded in-memory event buffer, and reconnects with capped exponential backoff. Invalid messages are ignored. SOL-denominated fields are not treated as USD values.

Enable it only on a deployed backend by setting `HUNTER_PUMPPORTAL_ENABLED=true` in the server environment and restarting the service. When unset (the default), the connector remains disabled and the API reports disconnected. The Android app never opens the provider WebSocket directly. The provider is unofficial and availability/terms may change. The stream is for research and alerts only; trading, wallets, signing, orders, and transfers remain out of scope.

The feed is not enabled by committing an environment flag: operators must deliberately enable it on the backend. Do not put credentials or secrets in the mobile app or repository.


## Server deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) for the zero-cost Render deployment steps, limits, and health-check validation.
