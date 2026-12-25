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


## Free USD market-data enrichment (read-only)

New PumpPortal token announcements are enriched server-side, in this order:

1. DEX Screener Solana token-pairs endpoint, matched by the exact base-token mint address.
2. GeckoTerminal Solana token-pools endpoint when DEX Screener has no matching pool, lookup fails, or returns any missing metric. DEX Screener values take priority; GeckoTerminal fills only gaps.

Only explicit provider fields are mapped: USD price, reported market capitalization, USD liquidity, five-minute USD volume, and five-minute buy-plus-sell transaction count. FDV is never substituted for market capitalization; 24-hour volume is never substituted for five-minute volume. The selected pool is the highest-liquidity matching base-token pool. Provider provenance is appended to the event source.

Both services are public APIs with published rate limits; GeckoTerminal's public API is approximately 10 requests/minute and responses are cached for about one minute. This first adapter performs lookups serially in the read-only stream, with bounded HTTP timeouts; it does not subscribe to paid trade feeds. If no pool or metric is available, values remain null and scoring remains provisional or unavailable. Provider failures do not stop token discovery.

Official references:
- DEX Screener API: https://docs.dexscreener.com/api/reference
- GeckoTerminal API v2: https://api.geckoterminal.com/docs/index.html

This adapter is research infrastructure, not an endorsement of either provider's completeness or accuracy. Provider terms, rate limits, and availability must be reviewed before scaling.


## Scheduled refresh of incomplete observations

The server now runs a separate read-only refresh loop alongside the PumpPortal discovery stream. It revisits events with any missing market metric, processes at most five events per cycle, and uses bounded retries with increasing delays between attempts (60 seconds, 2, 4, then 8 minutes). Each event is retried at most five times per process lifetime. Newly discovered metrics replace the existing event by event ID; they do not create duplicate observations. Events that become complete are removed from the retry schedule, and retry metadata is discarded when an event leaves the bounded event store.

The refresh loop uses the same DEX Screener-first / GeckoTerminal-fallback adapter, preserving provider throttling and the rule that missing values remain null. It runs in a separate asyncio task and is stopped during application shutdown. The current event store remains in-memory: retries and observations are reset on process restart, and this feature does not provide durable history. No wallet, trading, signing, or order functionality is involved.
