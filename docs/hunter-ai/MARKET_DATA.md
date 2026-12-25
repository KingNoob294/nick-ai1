# HUNTER AI — Market data foundation

## Current implementation

- Provider-neutral MarketEvent schema with source attribution and timezone-aware observation timestamps.
- Non-negative validation for market metrics; unknown metrics remain null rather than being fabricated.
- Bounded, thread-safe in-memory event buffer for the first iteration.
- Read-only status and event-list endpoints: /api/hunter/status and /api/hunter/events.
- The API reports disconnected until a reviewed provider adapter is explicitly configured.

## Current limitations

No live Pump.fun or PumpPortal connection is active yet. The in-memory buffer is not durable and is reset when the application restarts. The next work item is a read-only provider adapter with fixture-based protocol tests, rate-limit/reconnect handling, and clear unofficial-source attribution. No trading endpoints, wallet credentials, transaction signing, or order submission are permitted.


## PumpPortal adapter boundary

The first parser accepts only documented token identity fields (mint, name, symbol, and optional signature) from new-token messages. It intentionally does not convert SOL-denominated or undocumented fields into USD metrics. The parser is fixture-tested but is not yet a running WebSocket client. A live connection, reconnect policy, and server-side secret configuration remain separate gated work; no paid trade subscriptions are used.

## Android installation

The dashboard now exposes a web app manifest, a minimal service worker, and an app icon. On an HTTPS deployment, Android Chrome can offer installation as a standalone PWA. The service worker caches only the app shell; /api/ responses remain network-only so stale market data is not presented as live. This is not yet a signed APK/AAB.



## Live market metrics: provider constraint and safe operating mode

The production PumpPortal connection currently uses only `subscribeNewToken`, which is the free token-creation stream. PumpPortal's current documentation states that `subscribeTokenTrade` requires an API key and a linked wallet funded with at least 0.02 SOL; streamed trade messages are metered at 0.01 SOL per 10,000 events. HUNTER does not enable this paid stream, request wallet credentials, or incur these charges.

Until a separately reviewed and approved market-data source is configured, price, USD liquidity, five-minute USD volume, and transaction counts remain unknown. Unknown values must remain null. The scoring engine now returns no numeric score when coverage is zero and marks partial-data scores as provisional. Role perspectives must WAIT when no score can be produced; the conservative disposition remains risk-first.

No USD conversion is inferred from SOL-denominated fields. No wallet, order, transaction-signing, or trading functionality is introduced.
