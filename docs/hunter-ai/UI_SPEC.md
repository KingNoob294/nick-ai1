# HUNTER AI — Mobile UI specification (v0.1)

## Product direction

A Persian-first, right-to-left, mobile-first dashboard embedded in the existing Nick AI web application. The first release is a responsive web app usable from Android Chrome; a native APK is a later delivery decision.

## Navigation

1. **شکار زنده** — stream status and newly detected tokens.
2. **بررسی توکن** — token profile, score, risk flags, and evidence.
3. **گزارش ایجنت‌ها** — eight role-specific assessments and disagreements.
4. **هشدارها** — saved alert history and filters.
5. **تنظیمات** — data source, refresh behavior, and alert preferences.

## Main dashboard

- Header: HUNTER AI, connection state, last event timestamp.
- Summary row: new launches, candidates under review, rejected candidates.
- Candidate list: token name/symbol when available, mint address, age, observed volume/activity, score, risk state.
- Clear source attribution: official / third-party / on-chain-derived.
- States: connecting, live, stale data, disconnected, rate-limited, and no results.

## Token detail

- Identity: mint address and available metadata.
- Market observations with timestamps and source.
- Score breakdown and missing-data indicators.
- Risk flags shown before any positive recommendation.
- Eight independent opinions with rationale.
- Decision label limited to **بررسی بیشتر / انتظار / رد**. Do not display a guaranteed-profit claim or an automated buy instruction.

## Agent report

For every role show: status, independent assessment, confidence/uncertainty, evidence references, and timestamp. Preliminary opinions must be stored before cross-agent discussion.

## Safety and UX

- No wallet-connect button, buy/sell button, transaction signing, or seed phrase input.
- Never expose API secrets in client-side assets.
- Warnings must explain that scores are heuristic and not probabilities of profit.
- Do not hide stale or missing market data.
