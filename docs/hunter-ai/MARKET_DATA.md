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
