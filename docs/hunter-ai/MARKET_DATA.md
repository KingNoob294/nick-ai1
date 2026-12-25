# HUNTER AI — Market data and discovery

## Primary discovery source: Pump.fun on Solana

HUNTER now uses the public Solana JSON-RPC WebSocket interface to subscribe to logs mentioning the official Pump.fun program:
`6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P`.

The listener accepts only successful transactions whose program logs identify a Pump.fun `Create` or `CreateV2` instruction. It then resolves the transaction through read-only `getTransaction` and extracts the mint from the documented first account of the coin-creation instruction. Events are attributed to `pumpfun_solana_rpc`; the transaction signature is used as the event ID. The implementation deliberately does not infer a token name or symbol when it cannot verify them.

This is a direct connection to Solana RPC for Pump.fun program activity. It is not a paid Pump.fun API subscription and it does not depend on PumpPortal.

## Public RPC limitations

Default endpoints:
- HTTP: `https://api.mainnet.solana.com`
- WebSocket: `wss://api.mainnet.solana.com`

Optional server-side overrides:
- `SOLANA_RPC_HTTP_URL`
- `SOLANA_RPC_WS_URL`

Solana's shared public RPC endpoints are rate-limited and have no service-level guarantee. They are suitable for initial development and low-volume testing, not guaranteed production infrastructure. If the public endpoint blocks traffic or returns rate-limit errors, HUNTER must report the connection failure rather than silently claim that discovery is live. A private RPC service may later be evaluated, but no paid service is required or enabled by this change.

Official references:
- Solana public clusters and limits: https://solana.com/developers/docs/references/clusters
- Solana `logsSubscribe`: https://solana.com/docs/rpc/websocket/logsSubscribe
- Pump.fun coin-creation accounts: https://github.com/pump-fun/pump-public-docs/blob/main/docs/instructions/COIN_CREATION.md

## Market enrichment

After a verified mint is discovered, HUNTER queries public read-only market-data APIs:
1. DEX Screener, matched by exact mint address.
2. GeckoTerminal, used to fill missing metrics when available.

Only explicit USD fields are mapped: USD price, reported market capitalization, USD liquidity, five-minute USD volume, and five-minute buy-plus-sell transaction count. FDV is never substituted for market capitalization; 24-hour volume is never substituted for five-minute volume. Missing metrics remain null.

The scheduled refresh loop retries incomplete observations with bounded batches and backoff. It updates the existing event by ID instead of creating duplicates.

## Status and operating mode

Set `HUNTER_SOLANA_ENABLED=true` on the backend to enable the direct Solana listener. It is disabled by default. The dashboard status reports `pumpfun_solana_rpc` when this listener is enabled.

The older PumpPortal adapter remains in the repository for historical tests/reference, but it is no longer started by the application and is not the primary discovery source.

## Safety and scope

HUNTER is alert-only research software. It does not connect a wallet, request seed phrases or private keys, sign transactions, submit orders, buy or sell tokens, or transfer assets. No trading feed or paid API subscription is enabled.
