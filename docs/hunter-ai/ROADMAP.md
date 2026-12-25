# HUNTER AI — Roadmap

## Milestone 0 — Foundation (current)
- [x] Verify GitHub repository access.
- [x] Create isolated feature branch.
- [x] Define eight specialist roles and alert-only boundary.
- [x] Specify first mobile dashboard.
- [ ] Review the existing app structure before implementation.
- [ ] Create GitHub issues for the implementation workstreams.

## Milestone 1 — Mobile dashboard shell
- Add a HUNTER AI page without changing existing Nick AI chat behavior.
- Implement RTL Persian layout and responsive states.
- Use mock/sample data clearly labelled as demo data.
- Add UI tests or route tests.

Acceptance: dashboard loads on a narrow Android viewport; disconnected and empty states are understandable; no trading controls exist.

## Milestone 2 — Market data foundation
- Define a provider-neutral event schema.
- Implement a read-only connector behind a server-side interface.
- Add reconnect/backoff, rate-limit handling, timestamps, and source attribution.
- Store events in the existing persistence strategy or a dedicated repository module.

Acceptance: connector tests use fixtures; malformed/stale events are rejected or marked; secrets are not shipped to the client.

## Milestone 3 — Independent analysis
- Implement transparent score components and explicit missing-data handling.
- Implement separate Hunter, Contrarian, and Challenger assessments.
- Preserve pre-discussion votes and evidence.

Acceptance: deterministic tests cover score calculation, hard risk vetoes, and disagreement preservation.

## Milestone 4 — Alerts and Android reliability
- Add browser notifications or an approved notification channel.
- Document Android battery/background limits.
- Add health/status and reconnect controls.

Acceptance: users can distinguish live, stale, and disconnected states; no claim of guaranteed 24/7 phone execution.

## Milestone 5 — Release hardening
- Run full test suite and security review.
- Review data-source terms and rate limits.
- Prepare Android packaging only after the web/mobile module is stable.

## Out of scope
- Automated trading, wallet custody, private-key handling, transaction signing, paid trading endpoints, or guaranteed-profit predictions.


## Android delivery update

The first Android delivery target is an installable Progressive Web App (PWA) served by the existing FastAPI application. The dashboard now has a web manifest, service worker, and icon routes. Android Chrome installation requires HTTPS in the deployed environment. The service worker caches only static shell resources and deliberately bypasses API responses.

A native APK/AAB remains a subsequent packaging milestone (Capacitor or a native Android shell). It must be built and tested in CI before being described as available. Background monitoring remains best-effort and server-side, not guaranteed by the phone.


## Native Android APK milestone

A Capacitor wrapper and GitHub Actions debug-APK workflow have been added. The workflow builds a test APK artifact; this is not yet a signed release. The Android app supports a user-configured HTTPS backend base URL saved locally on the device. Backend deployment, CORS configuration, device installation testing, and signed release packaging remain open acceptance steps.


## Milestone 3 implementation note

An initial deterministic scoring engine is available at `src/nick_ai/hunter/scoring.py` and is exposed through `GET /api/hunter/analysis`. It evaluates only available normalized USD liquidity, five-minute USD volume, five-minute transaction count, and market capitalization. Missing fields are listed explicitly, data coverage and confidence are reported, and low/unknown liquidity forces a high-risk classification. This is a transparent triage heuristic, not a profitability prediction or investment recommendation. It does not yet include independent multi-role votes or evidence-preserving deliberation.


The first three review roles are currently deterministic rule-based perspectives, not separate autonomous AI models. Their pre-discussion votes and evidence are retained in each API response. The conservative disposition chooses REJECT over WAIT over WATCH whenever roles disagree; it is a review triage result, not a trading signal.


### Token detail experience
- [x] Expandable token detail view on the mobile dashboard.
- [x] Display available market metrics, coverage/confidence, positive factors, risk flags, and missing fields.
- [x] Display the implemented Hunter, Contrarian, and Challenger rule-based votes with their evidence.
- [x] Keep missing values explicit and preserve alert-only behavior.
- [ ] Validate the refreshed dashboard and Android APK through CI and device testing.



## Live market engine — data integrity gate

- [x] Remove the misleading baseline score when market-data coverage is zero.
- [x] Mark partial-coverage scores as provisional.
- [x] Make Hunter explicitly WAIT when no score can be generated.
- [x] Document the current PumpPortal paid trade-stream requirement and keep it disabled.
- [ ] Select and review a compliant market-metrics source that fits the zero-capital constraint.
- [ ] Add fixture tests for price, liquidity, five-minute volume, and transaction-count ingestion.
- [ ] Rebuild and device-test the Android APK against the deployed HTTPS backend.

The live trade-metrics source is intentionally not activated until its terms, cost, rate limits, and data provenance are reviewed.
