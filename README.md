# LUNA — Nobitex Public Market-Data Connectivity

Deterministic, read-only market-data ingestion for **Nobitex only** in the active workstream.

## Approved active scope

- One venue: Nobitex.
- Public market data only.
- REST order-book snapshot + public Centrifugo WebSocket order-book channel.
- One configured network route shared by REST and WebSocket.
- Full-book validation, snapshot/stream reconciliation, bounded buffering, recovery and append-only event storage.
- No credentials, private channels, account operations, order placement/cancellation, deposits, withdrawals or trading execution.
- Bitpin and Ramzinex are outside the current work package and must not be extended in this phase.

The active scope supersedes older multi-exchange planning material in this repository. Historical multi-venue modules remain in the branch for reference but are not acceptance targets for the current workstream.

## Current engineering contract

1. Do not treat silence on the order-book channel as a transport failure. Nobitex publishes only when the book changes.
2. Use the official Centrifuge SDK heartbeat and connection/subscription lifecycle for transport liveness.
3. Obtain a REST snapshot before subscription, wait for confirmed subscription, then obtain a second REST snapshot while buffering publications.
4. Only reconciled, validated full-book data may enter LIVE_TRUSTED.
5. Keep Centrifugo offset as transport metadata; never assume it is an exchange sequence.
6. Queue overflow, ambiguous reconciliation, transport loss or integrity failure revokes trust and requires a new epoch and fresh snapshot.
7. Preserve monetary strings and use Decimal for numeric validation.
8. Do not claim production readiness from mocked tests or short live probes.

## Active design and status documents

- [System Mapping Audit](docs/NOBITEX_SYSTEM_MAPPING_AUDIT.md)
- [Official API Research](docs/NOBITEX_RESEARCH.md)
- [Exploration Record](docs/NOBITEX_EXPLORATION.md)
- [Evaluation Record](docs/NOBITEX_EVALUATION.md)
- [Requirements & Specification](docs/NOBITEX_REQUIREMENTS_SPEC.md)
- [Modeling Record](docs/NOBITEX_MODELING.md)
- [Architecture Design](docs/NOBITEX_ARCHITECTURE_DESIGN.md)
- [Engineering Increment 01](docs/NOBITEX_ENGINEERING_INCREMENT_01.md)
- [Engineering Increment 02](docs/NOBITEX_ENGINEERING_INCREMENT_02.md)
- [14-Stage Active Status](docs/NOBITEX_14_STAGE_STATUS.md)

## Current verified engineering evidence

- Core Market Data Unit Tests: 110 passed, 0 failed (GitHub Actions run 44101009984).
- Controlled live TCP recovery: three TCP tunnel cuts, four connection epochs, final LIVE_TRUSTED state; only final reconciled epoch persisted (run 44101180224).
- Additional controlled live probes exist for runtime stream-boundary recovery, transient proxy-side DNS failure, half-open forwarding stall, connection-establishment timeout and local proxy process loss.

These results validate only the exact scenarios and commits recorded in their workflow logs. A 10-minute quiet-market live soak, anti-entropy, explicit shared network-route configuration, reproducible packaging, long-duration stability and production observability remain open.

## Development

Work on:
`test/nobitex-live-connectivity`

Do not merge to `main` without explicit approval. Every change must include deterministic regression coverage and, where required by its acceptance criteria, retained live evidence.
