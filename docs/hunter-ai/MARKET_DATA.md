# HUNTER AI — Market data foundation

## Current implementation

- Provider-neutral MarketEvent schema with source attribution and timezone-aware observation timestamps.
- Non-negative validation for market metrics; unknown metrics remain null rather than being fabricated.
- Bounded, thread-safe in-memory event buffer for the first iteration.
- Read-only status and event-list endpoints: /api/hunter/status and /api/hunter/events.
- The API reports disconnected until a reviewed provider adapter is explicitly configured.

## Current limitations

No live Pump.fun or PumpPortal connection is active yet. The in-memory buffer is not durable and is reset when the application restarts. The next work item is a read-only provider adapter with fixture-based protocol tests, rate-limit/reconnect handling, and clear unofficial-source attribution. No trading endpoints, wallet credentials, transaction signing, or order submission are permitted.
