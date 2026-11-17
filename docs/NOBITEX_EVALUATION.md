# Nobitex Connectivity — Evaluation Record

- Date: 2026-11-17
- Scope: one Nobitex public order-book feed (REST + WebSocket), one fixed network route, read-only.
- Inputs: System Mapping Audit and Research/Exploration records.
- Decision applies only to the current single-symbol feed; multi-symbol scaling is not approved by this evaluation.

## 1. Evaluation criteria and weights

Scores are 1 (poor) to 5 (strong). Weighted criteria:
- Correctness and trust preservation: 30%
- Quiet-market availability: 20%
- Recovery and fault behavior: 15%
- Network/API cost: 10%
- Implementation complexity: 10%
- Testability and observability: 10%
- Operational simplicity: 5%

## 2. Bootstrap option scoring

| Option | Correctness | Quiet market | Recovery | API cost | Complexity | Testability | Ops simplicity | Weighted score |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A: pre-snapshot, subscribe, wait for first publication | 2 | 1 | 2 | 5 | 4 | 4 | 3 | 2.45/5 |
| B: subscribe, wait for first publication, then snapshot | 3 | 1 | 3 | 5 | 3 | 3 | 3 | 2.80/5 |
| C: pre-snapshot, confirmed subscribe, post-subscription snapshot, bounded buffer | 5 | 5 | 5 | 4 | 3 | 5 | 4 | **4.70/5** |
| D: confirmed subscribe, one snapshot, bounded buffer | 4 | 5 | 4 | 5 | 4 | 4 | 4 | 4.30/5 |

**Decision:** Select C. The second REST snapshot adds one request per bootstrap but follows Nobitex's pre-subscription snapshot recommendation and closes the principal snapshot-to-subscribe race. At one symbol and a documented 300 requests/minute limit, this cost is acceptable. It must be rate-budgeted and measured.

## 3. Liveness evaluation

| Option | Decision | Reason |
|---|---|---|
| Publication inactivity timeout | REJECT | A quiet order book legitimately emits no publication; this falsely reconnects healthy sessions |
| Official SDK connection/subscription lifecycle and heartbeat | SELECT | SDK supports ping/pong, automatic reconnect/resubscribe and state callbacks |
| Periodic REST anti-entropy | SELECT as a state-integrity control, not liveness | Server-side history/positioning for Nobitex is unverified; a periodic snapshot can detect a silently missed latest full-book state |

Anti-entropy starting interval: **60 seconds for the single configured symbol**, subject to measurement. This is one request/minute, comfortably below the documented 300/minute order-book limit. A mismatch must revoke trust and trigger a fresh bootstrap; it must not silently overwrite the in-memory book.

A quiet market with a connected SDK and successful subscription remains connected. The anti-entropy snapshot checks state consistency, not socket liveness.

## 4. Timestamp and recovery decisions

- Use separate exchange `lastUpdate`, UTC receive time and monotonic receive time.
- Use SDK connection state/heartbeat for transport liveness.
- Use `lastUpdate` only for book ordering and reconciliation.
- Reject implausible future timestamps according to a defined clock-skew tolerance; negative age must not automatically pass.
- Do not map Centrifugo offset to canonical exchange sequence.
- Do not rely on Centrifugo history recovery until Nobitex's channel configuration and `recovered` behavior are proven.
- On every transport discontinuity, perform fresh REST snapshot + subscription bootstrap.

## 5. Queue and network-route decisions

### Queue
Select a single bounded adapter queue and single runtime consumer for the current one-symbol scope. Queue overflow is an integrity failure: revoke trust, abandon the epoch, and perform fresh bootstrap. Do not drop and continue. A fan-out dispatcher is deferred until multiple consumers are an actual requirement.

### Network route
The current code does not explicitly guarantee that REST and WebSocket use the same configured route:
- REST uses `urllib.request.urlopen`, which follows the HTTP(S) proxy environment.
- Centrifuge Python SDK reads `WSS_PROXY`/HTTP(S) proxy environment unless an explicit `proxy` option is supplied.

Select one immutable route configuration per runtime:
- direct route, explicitly bypassing ambient proxy variables; or
- one explicitly configured proxy URL used by both REST and WebSocket clients.

No random rotation, automatic proxy pool, or silent route fallback. TLS certificate verification remains enabled. A route change is an operator configuration change and should create a new connection epoch.

## 6. Additional architecture decisions

1. Runtime's publication timeout must not be used as a connection health timeout.
2. Subscription acknowledgement has a bounded setup timeout; REST requests have their own network timeout.
3. The stream reader must continue running while the post-subscription REST snapshot is fetched, with publications buffered in a bounded queue.
4. Queue overflow during bootstrap invalidates the attempt.
5. Snapshot/stream reconciliation uses full-book content and exchange timestamps; equal timestamp with different content is ambiguous and blocks trust.
6. Pin the tested `centrifuge-python==0.7.0` and its compatible dependency set in the reproducible package. The current workflows install an unpinned latest version.
7. Keep `ConnectionSupervisor` retry orchestration out of the first implementation unless its integration clearly reduces duplicate policy. The runtime currently has a separate bounded retry loop; unify the policy rather than run two independent retry owners.
8. No distinct Feed Hub is required for one consumer. Keep the architecture small, but define an adapter-to-runtime interface that can later support bounded fan-out without changing trust semantics.

## 7. Risks accepted / not accepted

Accepted for this phase:
- One extra REST snapshot per successful bootstrap/reconnect.
- A 60-second anti-entropy interval as an initial measurable setting.
- No use of Centrifugo history recovery.

Not accepted:
- Trusting a feed solely because the SDK reconnected.
- Treating quiet-market publication silence as a disconnected transport.
- Using a Centrifugo offset as exchange sequence.
- Allowing REST and WebSocket to silently use different routes.
- Silently dropping queue entries or accepting ambiguous snapshot reconciliation.
- Relying on unpinned SDK versions in release artifacts.

## 8. Evaluation outcome

**Selected design:** bootstrap C + SDK lifecycle/heartbeat + 60-second REST anti-entropy + separate timestamp dimensions + explicit fixed network route + one bounded queue + fresh snapshot after every discontinuity.

Evaluation is complete for the current one-symbol Nobitex public feed. The decisions now need to be translated into measurable requirements and formal interface/state contracts.

**Next active stage: Requirements & Specification.**
