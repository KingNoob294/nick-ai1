# HUNTER AI — Roadmap and delivery status

## Delivered foundation

- [x] GitHub repository and isolated feature branch.
- [x] Two-team, eight-role registry and role contracts.
- [x] Central orchestrator, deterministic collaboration, governance audit ledger.
- [x] Read-only Pump.fun Create/CreateV2 observation through public Solana RPC.
- [x] Pump.fun/PumpSwap whale-activity observer with explicit data-quality handling.
- [x] Market-data enrichment and transparent scoring with missing-data reporting.
- [x] Alert-only dashboard, token detail, status and whale views.
- [x] Animated octopus dashboard assistant.
- [x] Capacitor Android wrapper and debug-APK GitHub Actions workflow definition.

## Role execution status

All eight roles have deterministic rule-based handlers. They are not independent autonomous AI workers running continuously. Financial Analyst provides risk evidence but does not vote. Development Planner proposes plans; Programmer proposes code tasks but does not edit or execute; Web Researcher reviews supplied source metadata without fetching page contents; GitHub Engineer reviews supplied GitHub metadata without independently fetching GitHub.

## Market-data and operational limitations

- The Pump.fun stream uses read-only public Solana RPC. Public endpoints may rate-limit or omit data; the connector is best-effort.
- Whale activity parsing is best-effort and may return partial or unavailable data when transaction metadata does not support confident attribution.
- USD market snapshots are separate from SOL-denominated transaction flows; no unsupported SOL-to-USD trade conversion is inferred.
- Event and whale stores are in-memory and are not durable across process restarts.
- Free hosting may sleep and cannot guarantee continuous 24/7 monitoring.
- The system is research/alert-only. Automated trading, wallet custody, private-key handling, transaction signing, order submission, and transfers are out of scope.

## Android delivery status

- [x] Web dashboard and PWA assets.
- [x] Capacitor wrapper configuration.
- [x] Debug APK workflow definition.
- [ ] Successful GitHub Actions APK build and artifact verification.
- [ ] Install and smoke-test on a physical Android device.
- [ ] Signed release APK/AAB and release-key management (separate future work; no signing secrets belong in the repository).

The existence of a workflow file is not proof that an APK has been built. The debug artifact is a test build, not a signed release. Background monitoring on the phone is not guaranteed.

## Release gates

1. [x] Role contracts and deterministic handler tests.
2. [x] Read-only permission boundaries and no-trading invariant.
3. [ ] Successful full CI run on the final reviewed commit.
4. [ ] Successful Android debug APK build and artifact verification.
5. [ ] Independent human review of the draft PR and its 64-file change set.
6. [ ] Explicit user decision before merge.
7. [ ] Separate explicit user decision before any deployment.

## Next work

- [ ] Validate public RPC rate limits, reconnect behavior, and transaction parsing with live but read-only observations.
- [ ] Add/verify fixture coverage for malformed and partial transaction metadata.
- [ ] Complete Android artifact and device testing.
- [ ] Complete human code review and reconcile any requested changes.

The Android debug APK build is included in pull-request CI. The current repository has no npm lockfile, so CI uses npm install rather than npm ci.\n\nNo merge or production deployment is authorized by passing CI or building an APK.
