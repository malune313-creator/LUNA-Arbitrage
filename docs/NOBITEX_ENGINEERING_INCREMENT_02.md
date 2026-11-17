# Nobitex Engineering Increment 02 — Deterministic Route and Anti-Entropy

- Date: 2026-11-17
- Branch: test/nobitex-live-connectivity
- Scope: one read-only public Nobitex order-book feed.
- Validation status: deterministic suites and five controlled live fault scenarios have passed. Ten-minute publication-suppressed soak remains open; this increment is not production-ready.

## 1. Implemented changes

### ENG-07 — Immutable network route configuration
Added `tools/nobitex_network.py` with `NobitexNetworkRoute`:
- `direct`: REST ProxyHandler explicitly receives an empty mapping; Centrifuge receives `proxy=None`, bypassing ambient proxy settings.
- `fixed_proxy`: one validated HTTP/HTTPS proxy URL is passed to both urllib REST and Centrifuge WebSocket clients.
- No proxy pool, random rotation or silent fallback.
- Fixed proxy URL may be loaded once at process startup from `LUNA_NOBITEX_PROXY_URL`.
- Proxy URL is excluded/redacted from repr output.
- SOCKS URLs are deliberately rejected because the current REST urllib transport does not provide matching SOCKS support.

The adapter now uses the same immutable route instance for REST and WebSocket.

### ENG-08 — REST anti-entropy consistency checker
Added `tools/nobitex_anti_entropy.py` and integrated it into the runtime:
- Initial interval: 60 seconds, configurable for tests.
- REST transport errors are counted and retried on the next interval; they do not by themselves declare the WebSocket dead.
- Older REST snapshots are ignored and never roll back the local book.
- Equal timestamp + equal content is a consistency pass.
- Equal timestamp + different content revokes trust.
- Newer REST timestamp + same book content advances the verified timestamp and is persisted.
- Newer REST timestamp + different content revokes trust and forces a fresh connection epoch/bootstrap.
- The anti-entropy task is separate from the WebSocket reader and is cancelled/awaited on teardown.

### ENG-09 — Bounded adapter error signaling
- SDK error signaling queue is now bounded to one pending fatal error.
- Callback handlers use non-blocking first-error signaling rather than waiting on an unbounded error queue.
- The first unconsumed failure is retained; subsequent errors cannot grow memory without bound.
- This keeps the SDK callback path short and preserves fail-closed epoch teardown.

### ENG-10 — SDK version in CI
- All Nobitex workflows now install from `requirements-nobitex.txt`: `centrifuge-python==0.7.0`, `protobuf==7.36.2`, and `websockets==17.4`.
- These exact version pins passed on CPython 3.12; package hashes/platform-specific lock metadata and a clean package-install test remain open.

### ENG-11 — UTC and monotonic receive-time provenance
- Runtime now captures wall-clock UTC milliseconds and monotonic nanoseconds separately.
- Both values are propagated through runtime, bridge, feed pipeline and ingestion.
- The event payload stores `received_at_utc_ms` and `received_monotonic_ns`; the existing indexed SQLite `received_timestamp_ms` remains backward compatible.
- Monotonic time is for local elapsed-time analysis only and must not be compared across process restarts or hosts.

### ENG-12 — Strict distinction between bootstrap-buffer and live ordering
- Only WebSocket publications already buffered when Snapshot B completes may be discarded as older than the baseline.
- Publications arriving after the bootstrap-buffer boundary must be strictly newer than the current trusted book.
- An older publication arriving during LIVE_TRUSTED now revokes trust and forces a fresh epoch instead of being silently ignored.
- This closes a mismatch between the earlier modeling rule and bridge behavior.

### ENG-13 — Atomic bootstrap trust gate
- Snapshot B is persisted while the lifecycle remains SYNCING.
- Every publication already buffered at the Snapshot-B boundary is reconciled and persisted while the trust gate remains closed.
- The runtime performs a final synchronous reader-health check immediately before `finalize_bootstrap()`.
- Only after baseline, buffered events and reader-health check succeed does the lifecycle transition to LIVE_TRUSTED.
- A conflicting timestamp, persistence failure or stream termination during bootstrap leaves the feed DEGRADED; it is never briefly advertised as trusted.

### ENG-14 — Receive timestamps captured at the reader boundary
- Each WebSocket publication is enqueued together with its own UTC and monotonic receive timestamps.
- Buffered publications retain their original receive times instead of being timestamped later when the bootstrap queue is drained.
- Live publications use the same receive-boundary timestamps when passed to the trust pipeline.

## 2. Files changed in this increment

- tools/nobitex_network.py
- tools/nobitex_adapter.py
- tools/nobitex_anti_entropy.py
- tools/nobitex_feed_bridge.py
- tools/nobitex_feed_runtime.py
- tests/test_nobitex_network.py
- tests/test_nobitex_adapter_lifecycle.py
- tests/test_nobitex_feed_bridge.py
- tests/test_nobitex_feed_runtime.py
- .github/workflows/core-market-data-tests.yml
- .github/workflows/nobitex-live-probe.yml

## 3. Validation gates

Pending current-branch GitHub Actions:
1. Network route unit tests: direct bypass, fixed proxy parity, env resolution, malformed URL rejection and credential redaction.
2. Bridge anti-entropy tests: stale REST, equal/same, newer/same, equal/different and newer/different.
3. Runtime integration test: REST anti-entropy mismatch revokes trust while the WebSocket has no publications.
4. Bounded SDK error queue regression tests.
5. Existing core, adapter, lifecycle and runtime regression suites.
6. Live public REST/WS probe using the pinned Centrifuge SDK.

A green unit workflow validates deterministic behavior only. A green live REST/WS probe validates current public endpoint compatibility only; it does not prove a long quiet-market soak or production reliability.

## 4. Known limitations

- UTC and monotonic receive-time provenance is implemented; validation is pending.
- Deprecated `max_age_ms` was removed; callers now use the future-skew policy.
- No immutable whole-runtime configuration schema exists yet.
- Exact direct/transitive dependency versions are pinned in `requirements-nobitex.txt`; hashes and a clean package installation test remain open.
- No successful 10-minute publication-suppressed live soak or E6 sustained soak has been completed.
- No durable incident sink, alerting or operator runbook is complete.

## 5. Current validation evidence

### Deterministic CI
- Workflow run: 44104230294
- Result: SUCCESS
- Test groups: 73 core market-data tests + 12 Bitpin regression tests + 18 Nobitex bridge tests + 8 Nobitex runtime tests + 5 Nobitex adapter tests + 7 lifecycle tests + 6 network-route tests.
- Total: **129 passed, 0 failed**.
- This run validates the route, anti-entropy, staged bootstrap trust gate, dual receive-clock propagation and deterministic recovery cases represented by the test suite.

### Controlled live runtime recovery
- Workflow run: 44104489015
- Commit: 8353d013ba9c863ad2d26dcff1c474d9c9a315d6
- Result: SUCCESS
- One controlled stream-boundary fault caused the runtime to discard the first epoch and reconnect.
- The second epoch reached LIVE_TRUSTED; two canonical events were persisted in the final successful epoch.
- This validates one controlled recovery scenario, not long-duration production stability.

All five controlled live fault scenarios have now passed. See `docs/NOBITEX_14_STAGE_STATUS.md` for run IDs, exact fault counters and limitations. These bounded probes do not establish a production availability SLO.

## 6. Validation defect found and corrected

The first live-recovery workflows after removal of the deprecated `max_age_ms` argument failed before opening a network connection. Their probe harnesses still passed the removed keyword to `StreamIntegrityMonitor`. This was a test-harness integration defect, not an exchange connectivity failure.

All six Nobitex live probe scripts were updated to use `max_future_skew_ms`. The affected workflows must be rerun on the current branch before the change is accepted.

## 7. Next work

After this increment's CI passes:
1. Add UTC + monotonic receive-time provenance end-to-end.
2. Remove deprecated max_age_ms and migrate callers.
3. Introduce immutable runtime configuration validation.
4. Create dependency lock and clean-install workflow.
5. Complete a validated 10-minute publication-suppressed soak and longer sustained recovery tests.
