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


## Token-level whale activity (Pump.fun + PumpSwap)

When `HUNTER_SOLANA_ENABLED=true`, HUNTER also opens two independent read-only Solana WebSocket subscriptions:
- Pump bonding-curve program: `6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P`
- PumpSwap AMM program: `pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA`

The tracker parses successful buy/sell/swap transactions and aggregates observations by token mint: observed buy/sell counts, SOL-denominated quote flow when available, net flow, largest observed trade, and large-trade counts. SOL flow is explicitly labeled in SOL and reports priced versus unpriced event counts. The default large-trade threshold is 5 SOL and can be changed with server-side `HUNTER_WHALE_THRESHOLD_SOL`.

Wallet public keys are used transiently to pair token and quote balance changes within a transaction; they are not stored, returned, or used to build wallet profiles. No follower graph or person-level tracking is performed.

**Data-quality boundary:** wrapped-SOL token-balance deltas are treated as observed quote amounts. Native SOL balance deltas are not counted as trade volume because rent, fees, and other transfers can affect the same transaction. USD price, market cap, liquidity, and five-minute volume are separately sourced market metrics. The whale endpoint attaches the latest available USD market snapshot for the same mint, but these USD market metrics are not represented as the USD value of whale trades and are not added to SOL flow. No SOL-to-USD conversion is invented.

The read-only aggregate endpoint is `GET /api/hunter/whales?limit=50`. Connector status is included in `GET /api/hunter/status`. Public shared Solana RPC is rate-limited and may miss events; this is a best-effort monitor, not guaranteed complete 24/7 coverage.


### Conservative SOL quote accounting

The whale tracker counts SOL volume only when the signer's Wrapped SOL token-balance delta is available. It deliberately does not infer trade volume from the signer's native SOL pre/post balance delta, because transaction fees, rent/account creation, and unrelated transfers can contaminate that figure. If no exact quote-token delta is available, SOL volume and net flow remain null and the observation cannot qualify as a confirmed SOL whale trade. Exact native-SOL trade amounts require decoding the active Pump/PumpSwap instruction or emitted trade event against the current program IDL.



## Market-data consistency and confidence

Pool-sensitive USD metrics are taken from one provider snapshot for the selected pool. HUNTER does not fill missing DEX Screener fields using a different GeckoTerminal pool, because that can combine liquidity from one pool with volume from another. A partial snapshot remains partial.

The assessment reports data coverage separately from evidence confidence. Confidence is a qualitative assessment of evidence reliability, not a probability of profit or price direction. An unusually high five-minute USD volume relative to reported USD liquidity (over 20x) is flagged for verification and lowers evidence confidence even when all fields are populated. The dashboard displays USD market metrics separately from SOL-denominated on-chain quote flow.



## Rolling capital-flow signals (token-level)

The whale endpoint now includes separate 5-minute and 15-minute rolling summaries per token. Each window reports observed trade counts, priced SOL buy/sell flow, net flow, buy-pressure percentage, and large-trade counts. A direction is labeled inflow or outflow only when a priced WSOL balance delta exists; otherwise it remains unknown. These are short-window observations, not proof of net new capital entering the token, and the in-memory event buffer limits historical coverage.

HUNTER deliberately does not link the same public wallet across different tokens or create wallet histories to infer capital rotation. Cross-token wallet correlation would introduce person-level tracking and unreliable attribution. The current phase therefore reports independent token-level flow only; it does not claim to identify where a trader's funds moved next.


## Transaction-level whale trader attribution

The whale tracker exposes a public trader address only when exactly one explicit
transaction signer owns the observed non-WSOL token balance delta. It does not
assume the first account key or fee payer is the trader. Transactions with
multiple eligible signer/token changes are treated as ambiguous and skipped.
Whale trade rows include the address, side, raw token amount, observed WSOL
amount when available, signature, program, timestamp, and attribution confidence.
These records are held only in the bounded in-memory event buffer and are not
used to build cross-token wallet profiles or persistent wallet histories.
A high-confidence attribution still depends on Solana RPC returning complete,
correct parsed token-balance ownership metadata; this is not a guarantee against
all complex router, custody, or multi-party transaction patterns.
