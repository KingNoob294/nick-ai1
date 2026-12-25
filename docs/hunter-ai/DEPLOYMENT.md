# HUNTER AI server deployment (zero-cost test)

The existing Render Blueprint deploys the combined Nick AI + HUNTER FastAPI application from this repository using the Dockerfile. The service is configured for the **Free** plan.

## Important limits

- Render's free web service sleeps after 15 minutes without inbound HTTP requests or inbound WebSocket messages. A later request wakes it; the first response can take about a minute.
- The PumpPortal connection is an outbound WebSocket maintained by the backend. It is not a guarantee of continuous operation on a sleeping free instance.
- HUNTER's event store is in memory. Events are lost whenever the process restarts or the free service sleeps/restarts.
- Free hosting is suitable for integration tests and intermittent observation, not reliable 24/7 monitoring or production alerts.
- Do not select a paid instance or add a payment method for this test setup.

## Deploy from GitHub

1. Sign in to Render with an email account and connect the GitHub account that owns `KingNoob294/nick-ai1`.
2. Open **New → Blueprint** and select this repository.
3. Select branch `feature/hunter-ai-android-foundation` while PR #3 remains unmerged.
4. Review the existing `nick-ai` web service. Confirm the plan is **Free** before creating it. The blueprint enables the HUNTER feed on the server.
5. If Render asks for the existing `NICK_API_KEY` secret, you may leave it unset only if you do not need the Nick AI chat provider; HUNTER endpoints do not require it. Never paste secrets into GitHub.
6. Wait for the deployment to finish. Render will provide an HTTPS service URL.
7. Open `https://YOUR-SERVICE.onrender.com/health`. It should return JSON with `"status":"ok"`.
8. Open `https://YOUR-SERVICE.onrender.com/api/hunter/status`. Expected mode is `alert_only`, with `"trading_enabled":false`.
9. In the HUNTER Android app, enter the HTTPS service URL in server settings and save it.

## Safety and configuration

The blueprint enables `HUNTER_PUMPPORTAL_ENABLED=true` on the server only. The client never connects to PumpPortal. The connector subscribes only to new-token observations. It does not submit trades, connect wallets, sign transactions, or transfer assets.

Do not put API keys, passwords, wallet secrets, or private credentials in GitHub files or the Android app. If the deployment dashboard asks for a payment method or shows a paid plan, stop before confirming and report the screen; this setup is intended to remain at $0.

## Validation checklist

- [ ] Deployment status is Live.
- [ ] `/health` returns HTTP 200.
- [ ] `/api/hunter/status` returns `mode=alert_only` and `trading_enabled=false`.
- [ ] The Android app can reach the backend over HTTPS.
- [ ] Live feed status is confirmed by the API; do not infer it from deployment success alone.
