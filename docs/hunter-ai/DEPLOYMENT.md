# HUNTER AI server deployment (zero-cost test)

The Render Blueprint deploys the combined Nick AI + HUNTER FastAPI application from this repository using the Dockerfile. The service is configured for the **Free** plan and disables automatic deployment.

## Important limits

- The backend uses the public Solana JSON-RPC WebSocket for read-only Pump.fun program log observations. It resolves successful Create/CreateV2 transactions through the public Solana HTTP RPC.
- The whale observer reads Pump.fun and PumpSwap program activity through the configured public Solana RPC. It does not submit transactions.
- Public RPC endpoints are best-effort: rate limits, provider outages, incomplete transaction metadata, and network conditions can cause missing or delayed observations.
- Render's free web service may sleep after inactivity. An outbound WebSocket is not a guarantee of continuous operation on a sleeping free instance.
- HUNTER event stores are in memory. Events are lost whenever the process restarts or the free service sleeps/restarts.
- Free hosting is suitable for integration tests and intermittent observation, not reliable 24/7 monitoring or production alerts.
- Do not select a paid instance or add a payment method for this test setup.

## Deploy from GitHub

1. Sign in to Render with an email account and connect the GitHub account that owns `KingNoob294/nick-ai1`.
2. Open **New → Blueprint** and select this repository.
3. Select branch `feature/hunter-ai-android-foundation` while PR #3 remains unmerged.
4. Review the existing `nick-ai` web service. Confirm the plan is **Free** before creating it. The blueprint sets `HUNTER_SOLANA_ENABLED=true`.
5. If Render asks for the existing `NICK_API_KEY` secret, you may leave it unset only if you do not need the Nick AI chat provider; HUNTER observation endpoints do not require it. Never paste secrets into GitHub.
6. Wait for the deployment to finish. Render will provide an HTTPS service URL.
7. Open `https://YOUR-SERVICE.onrender.com/health`. It should return JSON with `"status":"ok"`.
8. Open `https://YOUR-SERVICE.onrender.com/api/hunter/status`. Expected mode is `alert_only`, provider is `pumpfun_solana_rpc` when enabled, and `trading_enabled` must be `false`.
9. Confirm the API reports the Solana stream as enabled/connected before interpreting a lack of events. A successful deployment alone does not prove a live feed.
10. In the HUNTER Android app, enter the HTTPS service URL in server settings and save it.

## Safety and configuration

- `HUNTER_SOLANA_ENABLED=true` enables the read-only Solana stream. The optional RPC overrides are `SOLANA_RPC_HTTP_URL` and `SOLANA_RPC_WS_URL`; defaults use Solana's public mainnet RPC.
- `HUNTER_WHALE_THRESHOLD_SOL` controls the SOL-denominated whale threshold; the default is 5 SOL.
- The connector observes Pump.fun Create/CreateV2 logs and Pump.fun/PumpSwap transaction activity. It does not connect wallets, sign transactions, submit trades, buy, sell, or transfer assets.
- The legacy `HUNTER_PUMPPORTAL_ENABLED` variable is not used by the current Solana RPC listener and should not be configured as its activation switch.

Do not put API keys, passwords, wallet secrets, or private credentials in GitHub files or the Android app. If the deployment dashboard asks for a payment method or shows a paid plan, stop before confirming; this setup is intended to remain at $0.

## Validation checklist

- [ ] Deployment status is Live.
- [ ] `/health` returns HTTP 200.
- [ ] `/api/hunter/status` returns `mode=alert_only` and `trading_enabled=false`.
- [ ] The provider is `pumpfun_solana_rpc` when the stream is enabled.
- [ ] Stream connection status is confirmed by the API; do not infer it from deployment success alone.
- [ ] The Android app can reach the backend over HTTPS.
- [ ] No paid plan, payment method, or paid data provider was enabled.
