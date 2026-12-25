# HUNTER AI — Mobile UI specification (v0.2)

## Product direction
A Persian-first, right-to-left, mobile-first dashboard embedded in Nick AI. The Android-first interface uses a restrained futuristic visual language, with a robot scan visualizer that only animates across actual API-returned events.

## Navigation
1. **شکار زنده** — stream status and newly detected tokens.
2. **بررسی توکن** — expandable token profile, score, risk flags, evidence, and missing-data indicators.
3. **گزارش نقش‌ها** — the three currently implemented deterministic perspectives (Hunter, Contrarian, Challenger), with explicit evidence and disagreement state.
4. **تنظیمات اتصال** — HTTPS backend URL and refresh behavior.

## Main dashboard
- Header: HUNTER AI and truthful connection state.
- Summary: event count, high-risk count, and analyzed event count.
- Candidate list: token name/symbol, mint address, source, event type, timestamp, score, risk, and conservative disposition.
- Each candidate exposes an inline detail view without navigating away from the dashboard.
- Detail view shows available market metrics, data coverage/confidence, positive factors, risk flags, missing fields, role votes, and their evidence.
- Missing metrics are labeled unavailable; no synthetic market data is shown.
- Robot scan animation cycles only through actual events returned by the API; with no events or an unavailable API it remains in standby.

## Role honesty
Eight roles are represented in the wider product plan, but only three deterministic rule-based perspectives currently contribute to token analysis. They are not separate autonomous AI models and must not be presented as such.

## Safety and UX
- No wallet-connect button, buy/sell button, transaction signing, or seed phrase input.
- Never expose API secrets in client-side assets.
- Warnings explain that scores are heuristic and not probabilities of profit.
- Do not hide stale or missing market data.
- The APK contains the client UI only; a separately deployed HTTPS backend is required for live market data.
